from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.database import Base
from app.models.models import Claim, Receipt, ExpenseLineItem
from app.services.seed import seed_database
from app.services.extraction import detect_scripts_from_text
from app.services.audit_engine import run_claim_audit


def test_script_detection_all_supported_languages():
    assert detect_scripts_from_text("होटल बिल कुल राशि ₹5200") == "Hindi/Marathi"
    assert detect_scripts_from_text("హోటల్ బిల్లు మొత్తం ₹1250") == "Telugu"
    assert detect_scripts_from_text("உணவு ரசீது மொத்தம் ₹800") == "Tamil"
    assert detect_scripts_from_text("ಹೋಟೆಲ್ ಬಿಲ್ ಮೊತ್ತ ₹900") == "Kannada"
    assert detect_scripts_from_text("ഭക്ഷണ ബിൽ ആകെ ₹450") == "Malayalam"
    assert detect_scripts_from_text("হোটেল বিল মোট ₹2200") == "Bengali"
    assert detect_scripts_from_text("હોટલ બિલ કુલ રકમ ₹1500") == "Gujarati"
    assert detect_scripts_from_text("ਹੋਟਲ ਬਿੱਲ ਕੁੱਲ ਰਕਮ ₹1100") == "Punjabi"
    assert detect_scripts_from_text("ہوٹل بل کل رقم 1500") == "Urdu"
    assert detect_scripts_from_text("Hotel Deccan Hyderabad Total INR 5200") == "English"

    mixed = detect_scripts_from_text("Hotel Bil: होटल भोजन Total INR 850")
    assert "Hindi/Marathi" in mixed and "English" in mixed and "Mixed" in mixed


def test_audit_flags_uncertain_translation_for_manual_review():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    seed_database(db)

    claim = Claim(
        claim_number="TEST-LANG-1",
        employee_id="E001",
        reference_id="TR-101",
        business_purpose="Client meal in Hyderabad",
        submission_date=date(2026, 12, 20),
    )
    db.add(claim)
    db.flush()

    rec = Receipt(
        claim_id=claim.id,
        filename="telugu_bill.jpg",
        stored_path="/tmp/telugu_bill.jpg",
        file_type="jpg",
        file_size=1234,
        detected_language="Telugu",
        language_status="MANUAL_VERIFICATION_REQUIRED",
        original_text="హోటల్ బిల్లు ₹600",
        translated_text=None,
    )
    db.add(rec)
    db.flush()

    db.add(ExpenseLineItem(
        claim_id=claim.id,
        receipt_id=rec.id,
        vendor_name="Telugu Cafe",
        invoice_number="TL-101",
        expense_date=date(2026, 12, 18),
        category="Meals",
        city="Hyderabad",
        total_amount=600.0,
    ))
    db.commit()

    results = run_claim_audit(db, claim.id)
    assert len(results) == 1
    assert any("Translation (Telugu)" in s for s in (results[0].secondary_findings or []))
    db.close()
