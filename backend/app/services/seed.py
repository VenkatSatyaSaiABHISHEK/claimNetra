from datetime import date, timedelta
from sqlalchemy.orm import Session
from app.models.models import (
    Employee, TripProjectClient, Policy, PolicyVersion,
    Claim, ExpenseLineItem, ApprovalHistory
)
from app.core.auth import derive_role_from_designation, hash_password

DEFAULT_DEMO_PASSWORD = "password123"

EMPLOYEES_DATA = [
    ("E001", "Aarav Mehta", "Sales", "Consultant", "Bengaluru", "E029"),
    ("E002", "Sneha Reddy", "Delivery", "Consultant", "Hyderabad", "E029"),
    ("E003", "Rohit Kumar", "Support", "Consultant", "Hyderabad", "E029"),
    ("E004", "Divya Nair", "Consulting", "Consultant", "Bengaluru", "E029"),
    ("E005", "Vikram Singh", "Sales", "Consultant", "Pune", "E029"),
    ("E006", "Pooja Sharma", "Delivery", "Consultant", "Hyderabad", "E029"),
    ("E007", "Sandeep Rao", "Support", "Consultant", "Bengaluru", "E029"),
    ("E008", "Ayesha Siddiqui", "Consulting", "Consultant", "Pune", "E029"),
    ("E009", "Kiran Goud", "Sales", "Consultant", "Hyderabad", "E029"),
    ("E010", "Meera Iyer", "Delivery", "Consultant", "Bengaluru", "E029"),
    ("E011", "Nikhil Joshi", "Support", "Consultant", "Pune", "E029"),
    ("E012", "Lavanya P", "Consulting", "Consultant", "Hyderabad", "E029"),
    ("E013", "Arvind Menon", "Sales", "Consultant", "Bengaluru", "E029"),
    ("E014", "Swathi K", "Delivery", "Consultant", "Pune", "E029"),
    ("E015", "Imran Ali", "Support", "Consultant", "Hyderabad", "E030"),
    ("E016", "Deepa Pillai", "Consulting", "Consultant", "Bengaluru", "E030"),
    ("E017", "Manoj Yadav", "Sales", "Consultant", "Pune", "E030"),
    ("E018", "Harika V", "Delivery", "Consultant", "Hyderabad", "E030"),
    ("E019", "Suresh Babu", "Support", "Consultant", "Bengaluru", "E030"),
    ("E020", "Ritika Bose", "Consulting", "Consultant", "Pune", "E030"),
    ("E021", "Gaurav Saxena", "Sales", "Consultant", "Hyderabad", "E030"),
    ("E022", "Anusha M", "Delivery", "Consultant", "Bengaluru", "E030"),
    ("E023", "Prakash Hegde", "Support", "Consultant", "Pune", "E030"),
    ("E024", "Farhan Qureshi", "Consulting", "Consultant", "Hyderabad", "E030"),
    ("E025", "Bhavana S", "Sales", "Consultant", "Bengaluru", "E030"),
    ("E026", "Ajay Patil", "Delivery", "Consultant", "Pune", "E030"),
    ("E027", "Neelima Ch", "Support", "Consultant", "Hyderabad", "E030"),
    ("E028", "Rahul Verghese", "Consulting", "Finance Head", "Bengaluru", "E030"),
    ("E029", "Shalini Gupta", "Sales", "Manager", "Pune", "E028"),
    ("E030", "Venkatesh N", "Delivery", "Manager", "Hyderabad", "E028"),
]

REFERENCES_DATA = [
    ("TR-101", "Trip", "Client workshop", "Hyderabad", date(2026, 12, 7), date(2026, 12, 9), "E001"),
    ("TR-102", "Trip", "Go-live support", "Pune", date(2026, 12, 10), date(2026, 12, 11), "E002"),
    ("TR-103", "Trip", "Site audit", "Nagpur", date(2026, 12, 14), date(2026, 12, 15), "E003"),
    ("PR-201", "Project", "Retail analytics", "Hyderabad", date(2026, 10, 1), date(2027, 3, 31), "E004"),
    ("CL-301", "Client", "Kaveri Infrastructure", "Chennai", date(2026, 12, 1), date(2026, 12, 31), "E005"),
]

POLICIES_DATA = [
    ("P1", "submission_window_days", "Claim Submission Window", "Claims must be submitted within 30 days of expense date; late claims require manager approval.", 30.0, "days"),
    ("P2", "receipt_required_above", "Receipt Required Threshold", "Receipt is mandatory for expenses above ₹200.", 200.0, "INR"),
    ("P2", "monthly_no_receipt_cap", "Monthly No-Receipt Cap", "Total no-receipt claims cannot exceed ₹1,000 per employee per month.", 1000.0, "INR"),
    ("P3", "hotel_tier_1", "Hotel Tier 1 Limit", "Maximum hotel room charge excluding GST for Tier 1 cities.", 5500.0, "INR/night"),
    ("P3", "hotel_tier_2", "Hotel Tier 2 Limit", "Maximum hotel room charge excluding GST for Tier 2 cities.", 4000.0, "INR/night"),
    ("P3", "hotel_tier_3", "Hotel Tier 3 Limit", "Maximum hotel room charge excluding GST for Tier 3 cities.", 2500.0, "INR/night"),
    ("P4", "meals_tier_1", "Meals Tier 1 Daily Limit", "Daily meal limit for Tier 1 cities (aggregated per employee per day).", 1000.0, "INR/day"),
    ("P4", "meals_tier_2", "Meals Tier 2 Daily Limit", "Daily meal limit for Tier 2 cities (aggregated per employee per day).", 800.0, "INR/day"),
    ("P4", "meals_tier_3", "Meals Tier 3 Daily Limit", "Daily meal limit for Tier 3 cities (aggregated per employee per day).", 600.0, "INR/day"),
    ("P5", "client_meals_per_person", "Client Meals Limit", "Actual expenses allowed up to ₹1,500 per person; above requires written manager approval.", 1500.0, "INR/person"),
    ("P6", "local_travel_daily", "Local Travel Daily Limit", "Cab, auto, metro, and ride-hailing expenses allowed up to ₹1,500 per employee per day.", 1500.0, "INR/day"),
    ("P7", "flight_preapproval_above", "Flight Pre-approval Threshold", "Flights above ₹10,000 require a prior approval reference.", 10000.0, "INR"),
    ("P8", "laundry_min_nights", "Laundry Eligibility Nights", "Laundry is allowed only for trips longer than 3 nights.", 3.0, "nights"),
    ("P8", "laundry_daily_limit", "Laundry Daily Limit", "Maximum laundry reimbursement is ₹400 per day.", 400.0, "INR/day"),
    ("P9", "non_reimbursable", "Non-Reimbursable Expenses", "Alcohol, tobacco, minibar, in-room entertainment, fines, and personal purchases are not reimbursable.", 0.0, "INR"),
    ("P10", "duplicate_detection", "Duplicate Claims", "Same bill number OR same vendor, date, and amount, or similar receipt image flagged as possible duplicate.", 1.0, "flag"),
    ("P11", "business_purpose_required", "Business Purpose & Reference", "Every claim must have a valid trip/project/client reference and business purpose.", 1.0, "required"),
    ("P12", "finance_head_threshold", "Finance Head Approval Threshold", "Claims exceeding ₹25,000 per employee per month additionally require Finance Head approval.", 25000.0, "INR/month"),
]

def seed_database(db: Session):
    if db.query(Employee).count() == 0:
        default_hash = hash_password(DEFAULT_DEMO_PASSWORD)
        for idx, (emp_id, name, dept, desig, city, mgr_id) in enumerate(EMPLOYEES_DATA, start=1):
            db.add(Employee(
                id=emp_id,
                name=name,
                email=f"emp{idx:03d}@example.com",
                department=dept,
                designation=desig,
                city=city,
                manager_id=mgr_id,
                role=derive_role_from_designation(desig),
                account_status="APPROVED",
                password_hash=default_hash,
            ))
        db.commit()
    else:
        # Backfill role, account_status & password_hash for pre-existing employee rows without losing data
        updated = False
        default_hash = None
        for emp in db.query(Employee).all():
            expected_role = derive_role_from_designation(emp.designation)
            if not emp.role:
                emp.role = expected_role
                updated = True
            if not emp.account_status:
                emp.account_status = "APPROVED"
                updated = True
            if not emp.password_hash:
                if default_hash is None:
                    default_hash = hash_password(DEFAULT_DEMO_PASSWORD)
                emp.password_hash = default_hash
                updated = True
        if updated:
            db.commit()

    if db.query(TripProjectClient).count() == 0:
        for ref_id, ref_type, desc, loc, start_d, end_d, emp_id in REFERENCES_DATA:
            db.add(TripProjectClient(
                id=ref_id,
                ref_type=ref_type,
                description=desc,
                location=loc,
                start_date=start_d,
                end_date=end_d,
                employee_id=emp_id,
            ))
        db.commit()

    if db.query(Policy).count() == 0:
        for code, key, title, desc, limit_val, unit in POLICIES_DATA:
            p = Policy(
                policy_code=code,
                rule_key=key,
                title=title,
                description=desc,
                limit_value=limit_val,
                unit=unit,
                is_active=True,
                version=1,
            )
            db.add(p)
            db.flush()
            db.add(PolicyVersion(
                policy_id=p.id,
                rule_key=key,
                version=1,
                limit_value=limit_val,
                is_active=True,
                changed_by="System",
                change_note="Initial Meridian Services Pvt Ltd policy baseline",
            ))
        db.commit()

    # Seed demo claims only if no claims exist
    if db.query(Claim).count() == 0:
        today = date(2026, 12, 22)
        c1 = Claim(
            claim_number="CLM-2026-0001",
            employee_id="E001",
            reference_id="TR-101",
            business_purpose="Client workshop in Hyderabad",
            employee_notes="Hotel and meals during workshop",
            submission_date=today - timedelta(days=5),
            status="PENDING_MANAGER",
            total_claimed=7400.0,
            total_allowed=6400.0,
            is_demo=True,
        )
        db.add(c1)
        db.flush()
        db.add_all([
            ExpenseLineItem(
                claim_id=c1.id,
                vendor_name="Taj Deccan Hyderabad",
                invoice_number="INV-TD-8821",
                expense_date=date(2026, 12, 8),
                category="Hotel",
                city="Hyderabad",
                description="1 night room charge",
                quantity=1,
                unit_price=6500.0,
                subtotal=6500.0,
                gst_amount=780.0,
                amount_excl_gst=6500.0,
                total_amount=7280.0,
                currency="INR",
                employee_name_on_bill="Aarav Mehta",
                company_gstin_on_bill="36AAAAA0000A1Z5",
                has_receipt=True,
                nights=1,
            ),
            ExpenseLineItem(
                claim_id=c1.id,
                vendor_name="Paradise Biryani",
                invoice_number="PB-4410",
                expense_date=date(2026, 12, 8),
                category="Meals",
                city="Hyderabad",
                description="Dinner",
                quantity=1,
                unit_price=900.0,
                total_amount=900.0,
                currency="INR",
                has_receipt=True,
            ),
        ])
        db.add(ApprovalHistory(
            claim_id=c1.id,
            actor_role="Employee",
            actor_name="Aarav Mehta",
            action="SUBMITTED",
            comment="Submitted demo claim for client workshop.",
        ))

        c2 = Claim(
            claim_number="CLM-2026-0002",
            employee_id="E002",
            reference_id="TR-102",
            business_purpose="Go-live support in Pune",
            employee_notes="Approved travel and stay",
            submission_date=today - timedelta(days=3),
            status="APPROVED",
            total_claimed=4200.0,
            total_allowed=4200.0,
            is_demo=True,
        )
        db.add(c2)
        db.flush()
        db.add(ExpenseLineItem(
            claim_id=c2.id,
            vendor_name="Lemon Tree Pune",
            invoice_number="LT-9920",
            expense_date=date(2026, 12, 10),
            category="Hotel",
            city="Pune",
            description="1 night stay",
            quantity=1,
            unit_price=3600.0,
            subtotal=3600.0,
            gst_amount=432.0,
            amount_excl_gst=3600.0,
            total_amount=4032.0,
            currency="INR",
            employee_name_on_bill="Sneha Reddy",
            company_gstin_on_bill="36AAAAA0000A1Z5",
            has_receipt=True,
            nights=1,
        ))
        db.add(ApprovalHistory(
            claim_id=c2.id,
            actor_role="Manager",
            actor_name="Shalini Gupta",
            action="APPROVED",
            comment="Within Pune Tier 2 limit.",
        ))
        db.commit()
