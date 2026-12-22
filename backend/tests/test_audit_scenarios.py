import pytest
from datetime import date, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.database import Base
from app.models.models import Claim, ExpenseLineItem
from app.services.seed import seed_database
from app.services.audit_engine import run_claim_audit

@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    seed_database(session)
    yield session
    session.close()

def _make_claim(db, emp_id="E001", ref_id="TR-101", purpose="Client workshop", sub_date=date(2026, 12, 20)):
    c = Claim(
        claim_number=f"TEST-{db.query(Claim).count()+1}",
        employee_id=emp_id,
        reference_id=ref_id,
        business_purpose=purpose,
        submission_date=sub_date,
    )
    db.add(c)
    db.flush()
    return c

def test_valid_hotel_within_limit(db):
    c = _make_claim(db)
    db.add(ExpenseLineItem(
        claim_id=c.id, vendor_name="Taj", invoice_number="H1", expense_date=date(2026, 12, 15),
        category="Hotel", city="Hyderabad", amount_excl_gst=5000, total_amount=5600,
        employee_name_on_bill="Aarav Mehta", company_gstin_on_bill="36AAAAA0000A1Z5", nights=1
    ))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "WITHIN POLICY"

def test_hotel_over_limit(db):
    c = _make_claim(db)
    db.add(ExpenseLineItem(
        claim_id=c.id, vendor_name="ITC", invoice_number="H2", expense_date=date(2026, 12, 15),
        category="Hotel", city="Hyderabad", amount_excl_gst=6500, total_amount=7280,
        employee_name_on_bill="Aarav Mehta", company_gstin_on_bill="36AAAAA0000A1Z5", nights=1
    ))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "OVER LIMIT"
    assert res[0].policy_id == "P3"

def test_aggregated_daily_meals_exceed_limit(db):
    c = _make_claim(db, emp_id="E004")
    db.add_all([
        ExpenseLineItem(claim_id=c.id, vendor_name="M1", invoice_number="M101", expense_date=date(2026, 12, 15), category="Meals", city="Bengaluru", total_amount=600),
        ExpenseLineItem(claim_id=c.id, vendor_name="M2", invoice_number="M102", expense_date=date(2026, 12, 15), category="Meals", city="Bengaluru", total_amount=600),
    ])
    db.commit()
    res = run_claim_audit(db, c.id)
    assert any(r.primary_status == "OVER LIMIT" and r.policy_id == "P4" for r in res)

def test_missing_date_and_amount_needs_info(db):
    c = _make_claim(db)
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="Cafe", category="Meals", city="Hyderabad", expense_date=None, total_amount=None))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "NEEDS INFO"
    assert res[0].allowed_amount is None

def test_alcohol_not_reimbursable(db):
    c = _make_claim(db)
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="Bar", invoice_number="B1", expense_date=date(2026, 12, 15), category="Alcohol", total_amount=1200))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "NOT REIMBURSABLE"
    assert res[0].policy_id == "P9"

def test_breakfast_included_in_hotel_not_reimbursable(db):
    c = _make_claim(db, emp_id="E005")
    db.add_all([
        ExpenseLineItem(claim_id=c.id, vendor_name="Hotel", invoice_number="HB1", expense_date=date(2026, 12, 16), category="Hotel", city="Pune", amount_excl_gst=3500, total_amount=3920, employee_name_on_bill="Vikram Singh", company_gstin_on_bill="36AAAAA0000A1Z5", breakfast_included=True),
        ExpenseLineItem(claim_id=c.id, vendor_name="Cafe", invoice_number="BF1", expense_date=date(2026, 12, 16), category="Meals", city="Pune", description="Breakfast", total_amount=300),
    ])
    db.commit()
    res = run_claim_audit(db, c.id)
    assert any(r.primary_status == "NOT REIMBURSABLE" and r.policy_id == "P4" for r in res)

def test_duplicate_invoice_flagged(db):
    c1 = _make_claim(db, emp_id="E006")
    db.add(ExpenseLineItem(claim_id=c1.id, vendor_name="Uber", invoice_number="DUP-999", expense_date=date(2026, 12, 15), category="Local Travel", total_amount=450))
    c2 = _make_claim(db, emp_id="E007")
    db.add(ExpenseLineItem(claim_id=c2.id, vendor_name="Uber", invoice_number="DUP-999", expense_date=date(2026, 12, 15), category="Local Travel", total_amount=450))
    db.commit()
    res = run_claim_audit(db, c2.id)
    assert res[0].primary_status == "POSSIBLE DUPLICATE"
    assert res[0].policy_id == "P10"

def test_flight_above_10000_without_preapproval(db):
    c = _make_claim(db, emp_id="E008")
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="IndiGo", invoice_number="FL-1", expense_date=date(2026, 12, 15), category="Intercity Travel", travel_class="Economy", total_amount=12500))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "OVER LIMIT"
    assert res[0].policy_id == "P7"

def test_laundry_3_nights_or_fewer_not_reimbursable(db):
    c = _make_claim(db, emp_id="E009")
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="Wash", invoice_number="L-1", expense_date=date(2026, 12, 15), category="Laundry", trip_nights=2, total_amount=300))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "NOT REIMBURSABLE"
    assert res[0].policy_id == "P8"

def test_no_receipt_above_200_needs_info(db):
    c = _make_claim(db, emp_id="E010")
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="Auto", expense_date=date(2026, 12, 15), category="Local Travel", has_receipt=False, total_amount=350))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "NEEDS INFO"
    assert res[0].policy_id == "P2"


def test_same_vendor_date_amount_across_claims(db):
    c1 = _make_claim(db, emp_id="E011")
    db.add(ExpenseLineItem(claim_id=c1.id, vendor_name="Ola Cabs", expense_date=date(2026, 12, 15), category="Local Travel", total_amount=520))
    c2 = _make_claim(db, emp_id="E012")
    db.add(ExpenseLineItem(claim_id=c2.id, vendor_name="Ola Cabs", expense_date=date(2026, 12, 15), category="Local Travel", total_amount=520))
    db.commit()
    res = run_claim_audit(db, c2.id)
    assert res[0].primary_status == "POSSIBLE DUPLICATE"

def test_late_claim_secondary_finding(db):
    c = _make_claim(db, emp_id="E013", sub_date=date(2026, 12, 20))
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="Metro", invoice_number="MET-1", expense_date=date(2026, 11, 1), category="Local Travel", total_amount=150))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "WITHIN POLICY"
    assert any("P1:" in s for s in res[0].secondary_findings)

def test_monthly_no_receipt_cap(db):
    c = _make_claim(db, emp_id="E014")
    for i in range(6):
        db.add(ExpenseLineItem(claim_id=c.id, vendor_name=f"Auto {i}", expense_date=date(2026, 12, 15), category="Local Travel", has_receipt=False, total_amount=190))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert any(r.primary_status == "OVER LIMIT" and r.policy_id == "P2" for r in res)

def test_client_meal_over_1500_without_approval(db):
    c = _make_claim(db, emp_id="E015")
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="Taj", invoice_number="CM-1", expense_date=date(2026, 12, 15), category="Client Meals", attendee_names="Client A", attendee_count=1, total_amount=2200))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "OVER LIMIT" and res[0].policy_id == "P5"

def test_missing_business_purpose_needs_info(db):
    c = _make_claim(db, emp_id="E016", purpose="")
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="Uber", invoice_number="U-1", expense_date=date(2026, 12, 15), category="Local Travel", total_amount=300))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "NEEDS INFO" and res[0].policy_id == "P11"

def test_hotel_without_gstin_or_name_needs_info(db):
    c = _make_claim(db, emp_id="E017")
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="Hotel", invoice_number="HG-1", expense_date=date(2026, 12, 15), category="Hotel", city="Hyderabad", amount_excl_gst=4000, total_amount=4480))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "NEEDS INFO" and res[0].policy_id == "P3"

def test_month_above_25000_requires_finance_head(db):
    c = _make_claim(db, emp_id="E018")
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="Flight", invoice_number="FH-1", expense_date=date(2026, 12, 15), category="Intercity Travel", travel_class="Economy", flight_preapproval_ref="PRE-1", total_amount=26000))
    db.commit()
    run_claim_audit(db, c.id)
    db.refresh(c)
    assert c.status == "PENDING_FINANCE_HEAD"

def test_amount_in_words_mismatch_needs_info(db):
    c = _make_claim(db, emp_id="E019")
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="Shop", invoice_number="W-1", expense_date=date(2026, 12, 15), category="Local Travel", total_amount=5000, amount_in_words="Five Hundred Rupees"))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "NEEDS INFO"

def test_alcohol_on_hotel_bill_lacking_gstin_is_not_reimbursable(db):
    c = _make_claim(db, emp_id="E020")
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="Hotel Bar", invoice_number="AB-1", expense_date=date(2026, 12, 15), category="Alcohol", city="Hyderabad", total_amount=1500))
    db.commit()
    res = run_claim_audit(db, c.id)
    assert res[0].primary_status == "NOT REIMBURSABLE" and res[0].policy_id == "P9"

def test_dynamic_custom_policy_rule_changes_audit(db):
    from app.models.models import Policy
    c = _make_claim(db, emp_id="E021")
    db.add(ExpenseLineItem(claim_id=c.id, vendor_name="Uber", invoice_number="DY-1", expense_date=date(2026, 12, 15), category="Local Travel", total_amount=800))
    db.commit()
    res1 = run_claim_audit(db, c.id)
    assert res1[0].primary_status == "WITHIN POLICY"

    db.add(Policy(policy_code="P13", rule_key="custom_local_cap", title="Strict Local Cap", description="Max 500 per item", limit_value=500.0, unit="INR", rule_type="limit_per_item", target_category="Local Travel", is_active=True))
    db.commit()
    res2 = run_claim_audit(db, c.id)
    assert res2[0].primary_status == "OVER LIMIT" and res2[0].policy_id == "P13"
