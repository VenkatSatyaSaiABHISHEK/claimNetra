import uuid
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from app.models.models import (
    Claim, ExpenseLineItem, Policy, AuditResult, DuplicateMatch, Receipt, TripProjectClient
)
from app.services.extraction import phash_similarity

TIER_1_CITIES = {"mumbai", "delhi", "delhi ncr", "new delhi", "bengaluru", "bangalore", "hyderabad", "chennai", "kolkata"}
TIER_2_CITIES = {"pune", "ahmedabad", "jaipur", "visakhapatnam", "vizag", "kochi", "lucknow", "chandigarh"}
KNOWN_TIER_3_CITIES = {"nagpur", "indore", "bhopal", "surat", "patna", "coimbatore", "madurai", "mysuru", "mysore"}

NON_REIMBURSABLE_CATEGORIES = {"Alcohol", "Tobacco", "Minibar", "Entertainment", "Fines", "Personal"}

def get_city_tier(city: Optional[str]) -> Optional[int]:
    if not city:
        return None
    c = city.strip().lower()
    if c in TIER_1_CITIES:
        return 1
    if c in TIER_2_CITIES:
        return 2
    if c in KNOWN_TIER_3_CITIES:
        return 3
    return None  # Unknown city -> flag for review

def load_policy_map(db: Session) -> Dict[str, Policy]:
    policies = db.query(Policy).all()
    return {p.rule_key: p for p in policies}

def _limit(pmap: Dict[str, Policy], key: str, default: float) -> float:
    p = pmap.get(key)
    if p and p.is_active and p.limit_value is not None:
        return float(p.limit_value)
    return default

def _is_active(pmap: Dict[str, Policy], key: str) -> bool:
    p = pmap.get(key)
    return bool(p.is_active) if p else True

def _check_amount_words_mismatch(total_amount: Optional[float], amount_in_words: Optional[str]) -> bool:
    if total_amount is None or not amount_in_words:
        return False
    # Simple heuristic: if digits appear in amount_in_words or obvious mismatch
    # For full deterministic check, we can check if words contain a different number
    words_lower = amount_in_words.lower()
    word_nums = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "hundred": 100, "thousand": 1000
    }
    # If user explicitly wrote a number in words that doesn't match, e.g. "Five Hundred" vs 5000
    if "five hundred" in words_lower and abs(total_amount - 500) > 1:
        return True
    if "one thousand" in words_lower and abs(total_amount - 1000) > 1:
        return True
    if "two thousand" in words_lower and abs(total_amount - 2000) > 1:
        return True
    if "five thousand" in words_lower and abs(total_amount - 5000) > 1:
        return True
    return False

def run_claim_audit(db: Session, claim_id: int) -> List[AuditResult]:
    claim = db.query(Claim).filter(Claim.id == claim_id).first()
    if not claim:
        raise ValueError(f"Claim {claim_id} not found")

    pmap = load_policy_map(db)
    audit_run_id = str(uuid.uuid4())[:12]
    policy_snapshot = {k: {"limit": v.limit_value, "active": v.is_active, "version": v.version} for k, v in pmap.items()}

    # Mark previous audit results for this claim as not latest (preserve history!)
    db.query(AuditResult).filter(AuditResult.claim_id == claim_id, AuditResult.is_latest == True).update({"is_latest": False})

    # Pre-fetch all line items for this employee to compute aggregations
    emp_claims = db.query(Claim).filter(Claim.employee_id == claim.employee_id).all()
    emp_claim_ids = [c.id for c in emp_claims]
    all_emp_items = db.query(ExpenseLineItem).filter(ExpenseLineItem.claim_id.in_(emp_claim_ids)).all()

    # Pre-fetch all other line items in DB for duplicate detection
    other_items = db.query(ExpenseLineItem).filter(ExpenseLineItem.claim_id != claim_id).all()
    other_receipts = db.query(Receipt).filter(Receipt.claim_id != claim_id, Receipt.phash.isnot(None)).all()

    # Check if hotel on a given date has breakfast_included
    hotel_breakfast_dates = {
        item.expense_date
        for item in all_emp_items
        if item.category == "Hotel" and item.breakfast_included and item.expense_date is not None
    }

    # Trip nights from reference if available
    ref_nights = None
    if claim.reference_id:
        ref = db.query(TripProjectClient).filter(TripProjectClient.id == claim.reference_id).first()
        if ref and ref.start_date and ref.end_date:
            ref_nights = (ref.end_date - ref.start_date).days

    results: List[AuditResult] = []
    total_claimed = 0.0
    total_allowed = 0.0
    needs_finance_head = False
    any_needs_info = False

    for item in claim.line_items:
        claimed_amt = float(item.total_amount or 0.0)
        total_claimed += claimed_amt
        secondary: List[str] = []

        # Check P1: Submission window
        if _is_active(pmap, "submission_window_days") and item.expense_date and claim.submission_date:
            days_diff = (claim.submission_date - item.expense_date).days
            win = _limit(pmap, "submission_window_days", 30.0)
            if days_diff > win:
                secondary.append(f"P1: Submitted {days_diff} days after expense date (limit {int(win)} days). Requires manager approval.")

        # Flag uncertain or failed multilingual translation for manual audit review
        if item.receipt and item.receipt.language_status in ("TRANSLATION_FAILED", "MANUAL_VERIFICATION_REQUIRED"):
            lang_label = item.receipt.detected_language or "Unknown"
            secondary.append(
                f"Translation ({lang_label}): {item.receipt.language_status.replace('_', ' ').title()} — manual verification of receipt text recommended."
            )

        # Check P12: Monthly employee spending > 25,000
        if item.expense_date and _is_active(pmap, "finance_head_threshold"):
            month_key = (item.expense_date.year, item.expense_date.month)
            monthly_spend = sum(
                float(x.total_amount or 0.0)
                for x in all_emp_items
                if x.expense_date and (x.expense_date.year, x.expense_date.month) == month_key
            )
            fh_limit = _limit(pmap, "finance_head_threshold", 25000.0)
            if monthly_spend > fh_limit:
                needs_finance_head = True
                secondary.append(f"P12: Monthly employee spending ₹{monthly_spend:,.2f} exceeds ₹{fh_limit:,.2f}. Finance Head approval required.")

        # ---------------------------------------------------------
        # PRECEDENCE 0: Non-reimbursable categories (even if hotel bill lacks GSTIN)
        # ---------------------------------------------------------
        if item.category in NON_REIMBURSABLE_CATEGORIES:
            ar = AuditResult(
                claim_id=claim.id,
                line_item_id=item.id,
                audit_run_id=audit_run_id,
                policy_version_snapshot=policy_snapshot,
                claimed_amount=claimed_amt,
                allowed_amount=0.0,
                difference=claimed_amt,
                primary_status="NOT REIMBURSABLE",
                policy_id="P9",
                explanation=f"P9: Category '{item.category}' is non-reimbursable under company policy.",
                required_action="Remove non-reimbursable item.",
                supporting_evidence=f"Category: {item.category}, Description: {item.description or 'N/A'}",
                secondary_findings=secondary,
                is_latest=True,
                audited_at=datetime.utcnow(),
            )
            db.add(ar)
            results.append(ar)
            continue

        # ---------------------------------------------------------
        # PRECEDENCE 1: NEEDS INFO
        # ---------------------------------------------------------
        missing_reasons = []
        if not item.expense_date:
            missing_reasons.append("Missing receipt/expense date")
        if item.total_amount is None or item.total_amount <= 0:
            missing_reasons.append("Missing or invalid total amount")
        if _is_active(pmap, "business_purpose_required") and (not claim.business_purpose or not claim.reference_id):
            missing_reasons.append("P11: Missing business purpose or trip/project/client reference")
        # Check amount verification: compare original receipt extracted amount vs submitted/modified claim amount
        orig_amt = item.original_amount
        if orig_amt is None and item.receipt and isinstance(item.receipt.raw_extraction, dict):
            raw_tot = item.receipt.raw_extraction.get("total_amount")
            if raw_tot is not None:
                try:
                    orig_amt = float(raw_tot)
                except (TypeError, ValueError):
                    orig_amt = None

        amount_mismatch_msg = None
        if orig_amt is not None and item.total_amount is not None and abs(float(orig_amt) - float(item.total_amount)) > 0.01:
            diff_amt = float(item.total_amount) - float(orig_amt)
            direction = "higher" if diff_amt > 0 else "lower"
            amount_mismatch_msg = (
                f"Amount mismatch: Original receipt amount is ₹{orig_amt:,.2f}, "
                f"but claimed amount is ₹{item.total_amount:,.2f} "
                f"(₹{abs(diff_amt):,.2f} {direction}). Flagged for auditor verification."
            )
            secondary.append(amount_mismatch_msg)

        if _check_amount_words_mismatch(item.total_amount, item.amount_in_words):
            missing_reasons.append("Amount in words differs from amount in figures")

        if amount_mismatch_msg:
            missing_reasons.append(amount_mismatch_msg)

        # P2: Receipt required above 200
        if _is_active(pmap, "receipt_required_above") and not item.has_receipt:
            req_above = _limit(pmap, "receipt_required_above", 200.0)
            if claimed_amt > req_above:
                missing_reasons.append(f"P2: Receipt mandatory for expenses above ₹{req_above:,.0f}")

        # P3: Hotel missing GSTIN or Employee Name, or unknown city tier
        if item.category == "Hotel":
            if not item.company_gstin_on_bill:
                missing_reasons.append("P3: Hotel invoice missing company GSTIN")
            if not item.employee_name_on_bill:
                missing_reasons.append("P3: Hotel invoice missing employee name")
            if get_city_tier(item.city) is None:
                missing_reasons.append(f"P3: City '{item.city or 'Unknown'}' tier is unknown; flag for review")

        if item.category == "Meals" and get_city_tier(item.city) is None:
            missing_reasons.append(f"P4: City '{item.city or 'Unknown'}' tier is unknown; flag for review")

        if item.category == "Client Meals" and (not item.attendee_names or not claim.business_purpose):
            missing_reasons.append("P5: Client meals require attendee names and business purpose")

        if missing_reasons:
            any_needs_info = True
            ar = AuditResult(
                claim_id=claim.id,
                line_item_id=item.id,
                audit_run_id=audit_run_id,
                policy_version_snapshot=policy_snapshot,
                claimed_amount=claimed_amt,
                allowed_amount=None,
                difference=None,
                primary_status="NEEDS INFO",
                policy_id="P11" if "P11" in missing_reasons[0] else ("P3" if "P3" in missing_reasons[0] else "P2"),
                explanation="; ".join(missing_reasons),
                required_action="Provide missing information or upload valid receipt.",
                supporting_evidence=f"Vendor: {item.vendor_name or 'N/A'}, Date: {item.expense_date or 'Missing'}",
                secondary_findings=secondary,
                is_latest=True,
                audited_at=datetime.utcnow(),
            )
            db.add(ar)
            results.append(ar)
            continue

        # ---------------------------------------------------------
        # PRECEDENCE 2: POSSIBLE DUPLICATE (P10)
        # ---------------------------------------------------------
        dup_reason = None
        if _is_active(pmap, "duplicate_detection"):
            # Check against other items
            for other in other_items:
                if item.invoice_number and other.invoice_number and item.invoice_number.strip().lower() == other.invoice_number.strip().lower():
                    dup_reason = f"Same invoice number '{item.invoice_number}' found in Claim #{other.claim_id}"
                elif (
                    item.vendor_name and other.vendor_name
                    and item.vendor_name.strip().lower() == other.vendor_name.strip().lower()
                    and item.expense_date == other.expense_date
                    and abs(float(item.total_amount or 0) - float(other.total_amount or 0)) < 0.01
                ):
                    dup_reason = f"Same vendor, date, and amount found in Claim #{other.claim_id}"

                if dup_reason:
                    existing_dm = db.query(DuplicateMatch).filter(
                        DuplicateMatch.line_item_id == item.id,
                        DuplicateMatch.matched_line_item_id == other.id,
                    ).first()
                    if not existing_dm:
                        db.add(DuplicateMatch(
                            claim_id=claim.id,
                            line_item_id=item.id,
                            matched_claim_id=other.claim_id,
                            matched_line_item_id=other.id,
                            match_reason=dup_reason,
                            image_similarity=None,
                            status="PENDING",
                        ))
                    elif existing_dm.status == "DISMISSED":
                        dup_reason = None
                    break

            # Check image perceptual hash similarity
            if not dup_reason and item.receipt and item.receipt.phash:
                for orec in other_receipts:
                    sim = phash_similarity(item.receipt.phash, orec.phash)
                    if sim >= 90.0:
                        dup_reason = f"Receipt image {sim}% similar to receipt in Claim #{orec.claim_id}"
                        break

        if dup_reason:
            ar = AuditResult(
                claim_id=claim.id,
                line_item_id=item.id,
                audit_run_id=audit_run_id,
                policy_version_snapshot=policy_snapshot,
                claimed_amount=claimed_amt,
                allowed_amount=0.0,
                difference=claimed_amt,
                primary_status="POSSIBLE DUPLICATE",
                policy_id="P10",
                explanation=dup_reason,
                required_action="Reviewer must confirm or dismiss duplicate flag in Duplicate Intelligence.",
                supporting_evidence=f"Invoice: {item.invoice_number or 'N/A'}, Vendor: {item.vendor_name}",
                secondary_findings=secondary,
                is_latest=True,
                audited_at=datetime.utcnow(),
            )
            db.add(ar)
            results.append(ar)
            continue

        # ---------------------------------------------------------
        # PRECEDENCE 3: NOT REIMBURSABLE (P9, P4 breakfast, P8 laundry <=3 nights, P7 class)
        # ---------------------------------------------------------
        not_reimb_reason = None
        not_reimb_policy = "P9"
        if item.category in NON_REIMBURSABLE_CATEGORIES:
            not_reimb_reason = f"P9: Category '{item.category}' is non-reimbursable under company policy."
        elif item.category == "Meals" and item.description and "breakfast" in item.description.lower() and item.expense_date in hotel_breakfast_dates:
            not_reimb_reason = "P4: Breakfast is already included in hotel booking for this date."
            not_reimb_policy = "P4"
        elif item.category == "Laundry":
            nights = item.trip_nights if item.trip_nights is not None else ref_nights
            min_nights = _limit(pmap, "laundry_min_nights", 3.0)
            if nights is not None and nights <= min_nights:
                not_reimb_reason = f"P8: Laundry is only allowed for trips longer than {int(min_nights)} nights (trip is {nights} nights)."
                not_reimb_policy = "P8"
        elif item.category == "Intercity Travel" and item.travel_class and item.travel_class.lower() in {"business", "first", "1st ac"}:
            not_reimb_reason = f"P7: Travel class '{item.travel_class}' is not permitted (Economy air / up to 2nd AC train only)."
            not_reimb_policy = "P7"

        if not_reimb_reason:
            ar = AuditResult(
                claim_id=claim.id,
                line_item_id=item.id,
                audit_run_id=audit_run_id,
                policy_version_snapshot=policy_snapshot,
                claimed_amount=claimed_amt,
                allowed_amount=0.0,
                difference=claimed_amt,
                primary_status="NOT REIMBURSABLE",
                policy_id=not_reimb_policy,
                explanation=not_reimb_reason,
                required_action="Remove non-reimbursable item.",
                supporting_evidence=f"Category: {item.category}, Description: {item.description or 'N/A'}",
                secondary_findings=secondary,
                is_latest=True,
                audited_at=datetime.utcnow(),
            )
            db.add(ar)
            results.append(ar)
            continue

        # ---------------------------------------------------------
        # PRECEDENCE 4: OVER LIMIT & PRECEDENCE 5: WITHIN POLICY
        # ---------------------------------------------------------
        allowed_amt = claimed_amt
        over_reason = None
        policy_id = "P1"

        if item.category == "Hotel":
            tier = get_city_tier(item.city)
            nightly_limit = _limit(pmap, f"hotel_tier_{tier}", {1: 5500.0, 2: 4000.0, 3: 2500.0}[tier])
            nights = max(int(item.nights or 1), 1)
            room_excl_gst = float(item.amount_excl_gst if item.amount_excl_gst is not None else (item.subtotal if item.subtotal is not None else claimed_amt))
            max_allowed = nightly_limit * nights
            policy_id = "P3"
            if room_excl_gst > max_allowed:
                allowed_amt = max_allowed
                over_reason = f"Hotel room charge (₹{room_excl_gst:,.2f} excl. GST) exceeds Tier {tier} limit of ₹{nightly_limit:,.2f}/night × {nights} night(s)."
            else:
                allowed_amt = claimed_amt

        elif item.category == "Meals":
            tier = get_city_tier(item.city)
            daily_limit = _limit(pmap, f"meals_tier_{tier}", {1: 1000.0, 2: 800.0, 3: 600.0}[tier])
            daily_total = sum(
                float(x.total_amount or 0.0)
                for x in all_emp_items
                if x.category == "Meals" and x.expense_date == item.expense_date
            )
            policy_id = "P4"
            if daily_total > daily_limit:
                allowed_amt = max(0.0, daily_limit - (daily_total - claimed_amt))
                over_reason = f"Aggregated daily meals on {item.expense_date} total ₹{daily_total:,.2f}, exceeding Tier {tier} daily limit of ₹{daily_limit:,.2f}."

        elif item.category == "Client Meals":
            per_person = _limit(pmap, "client_meals_per_person", 1500.0)
            count = max(int(item.attendee_count or 1), 1)
            max_allowed = per_person * count
            policy_id = "P5"
            if claimed_amt > max_allowed and not item.written_approval_ref:
                allowed_amt = max_allowed
                over_reason = f"Client meal ₹{claimed_amt:,.2f} exceeds ₹{per_person:,.2f}/person × {count} attendee(s) without written manager approval."

        elif item.category == "Local Travel":
            daily_limit = _limit(pmap, "local_travel_daily", 1500.0)
            daily_total = sum(
                float(x.total_amount or 0.0)
                for x in all_emp_items
                if x.category == "Local Travel" and x.expense_date == item.expense_date
            )
            policy_id = "P6"
            if daily_total > daily_limit:
                allowed_amt = max(0.0, daily_limit - (daily_total - claimed_amt))
                over_reason = f"Aggregated local travel on {item.expense_date} totals ₹{daily_total:,.2f}, exceeding ₹{daily_limit:,.2f}/day limit."

        elif item.category == "Intercity Travel":
            flight_thresh = _limit(pmap, "flight_preapproval_above", 10000.0)
            policy_id = "P7"
            if claimed_amt > flight_thresh and not item.flight_preapproval_ref:
                allowed_amt = flight_thresh
                over_reason = f"Flight/intercity travel ₹{claimed_amt:,.2f} exceeds ₹{flight_thresh:,.2f} without prior approval reference."

        elif item.category == "Laundry":
            laundry_limit = _limit(pmap, "laundry_daily_limit", 400.0)
            policy_id = "P8"
            if claimed_amt > laundry_limit:
                allowed_amt = laundry_limit
                over_reason = f"Laundry ₹{claimed_amt:,.2f} exceeds ₹{laundry_limit:,.2f}/day limit."

        # Check P2 monthly no-receipt cap
        if not item.has_receipt and _is_active(pmap, "monthly_no_receipt_cap"):
            cap = _limit(pmap, "monthly_no_receipt_cap", 1000.0)
            m_key = (item.expense_date.year, item.expense_date.month)
            no_rec_total = sum(
                float(x.total_amount or 0.0)
                for x in all_emp_items
                if not x.has_receipt and x.expense_date and (x.expense_date.year, x.expense_date.month) == m_key
            )
            if no_rec_total > cap:
                policy_id = "P2"
                allowed_amt = max(0.0, cap - (no_rec_total - claimed_amt))
                over_reason = f"Monthly no-receipt claims total ₹{no_rec_total:,.2f}, exceeding ₹{cap:,.2f} monthly cap."

        # Evaluate dynamic custom policies added from UI
        for p in pmap.values():
            if not p.is_active or not p.rule_type:
                continue
            if p.target_category and p.target_category != "ALL" and item.category != p.target_category:
                continue
            if p.rule_type == "block_category":
                policy_id = p.policy_code
                allowed_amt = 0.0
                over_reason = f"{p.policy_code}: Category '{item.category}' is blocked by custom policy '{p.title}'."
            elif p.rule_type == "limit_per_item" and p.limit_value is not None and claimed_amt > p.limit_value:
                policy_id = p.policy_code
                allowed_amt = min(allowed_amt, p.limit_value)
                over_reason = f"{p.policy_code}: Item ₹{claimed_amt:,.2f} exceeds custom limit ₹{p.limit_value:,.2f} ({p.title})."
            elif p.rule_type == "limit_per_day" and p.limit_value is not None and item.expense_date:
                day_sum = sum(
                    float(x.total_amount or 0.0)
                    for x in all_emp_items
                    if x.expense_date == item.expense_date and (not p.target_category or p.target_category == "ALL" or x.category == p.target_category)
                )
                if day_sum > p.limit_value:
                    policy_id = p.policy_code
                    allowed_amt = max(0.0, p.limit_value - (day_sum - claimed_amt))
                    over_reason = f"{p.policy_code}: Daily total ₹{day_sum:,.2f} exceeds custom limit ₹{p.limit_value:,.2f}/day ({p.title})."
            elif p.rule_type == "required_field" and p.target_field:
                val = getattr(item, p.target_field, None) or getattr(claim, p.target_field, None)
                if not val:
                    policy_id = p.policy_code
                    allowed_amt = 0.0
                    over_reason = f"{p.policy_code}: Required field '{p.target_field}' is missing ({p.title})."
            elif p.rule_type == "max_age_days" and p.limit_value is not None and item.expense_date and claim.submission_date:
                age = (claim.submission_date - item.expense_date).days
                if age > p.limit_value:
                    policy_id = p.policy_code
                    allowed_amt = 0.0
                    over_reason = f"{p.policy_code}: Expense age {age} days exceeds max {int(p.limit_value)} days ({p.title})."

        total_allowed += allowed_amt
        diff = round(claimed_amt - allowed_amt, 2)

        if over_reason:
            ar = AuditResult(
                claim_id=claim.id,
                line_item_id=item.id,
                audit_run_id=audit_run_id,
                policy_version_snapshot=policy_snapshot,
                claimed_amount=claimed_amt,
                allowed_amount=allowed_amt,
                difference=diff,
                primary_status="OVER LIMIT",
                policy_id=policy_id,
                explanation=over_reason,
                required_action="Manager review required for over-limit amount.",
                supporting_evidence=f"Claimed ₹{claimed_amt:,.2f}, Allowed ₹{allowed_amt:,.2f}",
                secondary_findings=secondary,
                is_latest=True,
                audited_at=datetime.utcnow(),
            )
        else:
            ar = AuditResult(
                claim_id=claim.id,
                line_item_id=item.id,
                audit_run_id=audit_run_id,
                policy_version_snapshot=policy_snapshot,
                claimed_amount=claimed_amt,
                allowed_amount=allowed_amt,
                difference=0.0,
                primary_status="WITHIN POLICY",
                policy_id=policy_id,
                explanation="Expense complies with company policy.",
                required_action="Ready for manager approval.",
                supporting_evidence=f"Claimed ₹{claimed_amt:,.2f}, Allowed ₹{allowed_amt:,.2f}",
                secondary_findings=secondary,
                is_latest=True,
                audited_at=datetime.utcnow(),
            )
        db.add(ar)
        results.append(ar)

    claim.total_claimed = round(total_claimed, 2)
    claim.total_allowed = round(total_allowed, 2)
    if claim.status in ("DRAFT", "AUDITED", "NEEDS_INFO"):
        if any_needs_info:
            claim.status = "NEEDS_INFO"
        elif needs_finance_head:
            claim.status = "PENDING_FINANCE_HEAD"
        else:
            claim.status = "PENDING_MANAGER"

    db.commit()
    return results
