from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Date, Text, ForeignKey, JSON
)
from sqlalchemy.orm import relationship
from app.core.database import Base

class Employee(Base):
    __tablename__ = "employees"

    id = Column(String(16), primary_key=True, index=True)  # e.g. E001
    name = Column(String(120), nullable=False)
    email = Column(String(120), unique=True, nullable=False)
    department = Column(String(80), nullable=False)
    designation = Column(String(80), nullable=False)
    city = Column(String(80), nullable=False)
    phone = Column(String(32), nullable=True)
    manager_id = Column(String(16), ForeignKey("employees.id"), nullable=True)
    role = Column(String(20), nullable=False, default="employee")  # employee | auditor
    account_status = Column(String(20), nullable=False, default="APPROVED")  # PENDING | APPROVED | REJECTED | DEACTIVATED
    password_hash = Column(String(255), nullable=True)
    registered_at = Column(DateTime, default=datetime.utcnow)
    reviewed_by = Column(String(120), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    review_note = Column(Text, nullable=True)
    last_login_at = Column(DateTime, nullable=True)
    profile_picture = Column(Text, nullable=True)
    token_version = Column(Integer, default=1, nullable=False)
    notify_email = Column(Boolean, default=True, nullable=False)
    notify_claim_submission = Column(Boolean, default=True, nullable=False)
    notify_claim_approval = Column(Boolean, default=True, nullable=False)
    notify_claim_rejection = Column(Boolean, default=True, nullable=False)
    notify_account_activity = Column(Boolean, default=True, nullable=False)
    notify_admin_announcements = Column(Boolean, default=True, nullable=False)

    claims = relationship("Claim", back_populates="employee")


class CompanySetting(Base):
    __tablename__ = "company_settings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_name = Column(String(200), nullable=False, default="Meridian Services Pvt Ltd")
    company_gstin = Column(String(32), nullable=True, default="36AAAAA0000A1Z5")
    company_contact_email = Column(String(120), nullable=True, default="finance@meridian.example.com")
    company_head_office = Column(String(120), nullable=True, default="Hyderabad")
    company_logo = Column(Text, nullable=True)
    default_registration_approval = Column(String(20), nullable=False, default="PENDING")  # PENDING | APPROVED
    currency = Column(String(16), nullable=False, default="INR")
    updated_by = Column(String(120), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class EmployeeActionLog(Base):
    __tablename__ = "employee_action_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    employee_id = Column(String(16), ForeignKey("employees.id"), nullable=False, index=True)
    action = Column(String(40), nullable=False)  # REGISTERED | APPROVED | REJECTED | UPDATED | ACTIVATED | DEACTIVATED | ROLE_CHANGED
    actor_name = Column(String(120), nullable=False)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class TripProjectClient(Base):
    __tablename__ = "trips_projects_clients"

    id = Column(String(32), primary_key=True, index=True)  # e.g. TR-101, PR-201, CL-301
    ref_type = Column(String(32), nullable=False)  # Trip | Project | Client
    description = Column(String(255), nullable=False)
    location = Column(String(100), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    employee_id = Column(String(16), ForeignKey("employees.id"), nullable=True)

class Policy(Base):
    __tablename__ = "policies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    policy_code = Column(String(16), nullable=False, index=True)  # P1..P12
    rule_key = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(String(120), nullable=False)
    description = Column(Text, nullable=False)
    limit_value = Column(Float, nullable=True)
    unit = Column(String(32), nullable=True)  # days, INR, INR/night, INR/day, INR/person, nights
    rule_type = Column(String(32), nullable=True)  # block_category | limit_per_item | limit_per_day | required_field | max_age_days
    target_category = Column(String(64), nullable=True)
    target_field = Column(String(64), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    version = Column(Integer, default=1, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class PolicyVersion(Base):
    __tablename__ = "policy_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    policy_id = Column(Integer, ForeignKey("policies.id"), nullable=False)
    rule_key = Column(String(64), nullable=False)
    version = Column(Integer, nullable=False)
    limit_value = Column(Float, nullable=True)
    is_active = Column(Boolean, nullable=False)
    changed_by = Column(String(80), default="Finance Head")
    change_note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Claim(Base):
    __tablename__ = "claims"

    id = Column(Integer, primary_key=True, autoincrement=True)
    claim_number = Column(String(32), unique=True, nullable=False, index=True)
    employee_id = Column(String(16), ForeignKey("employees.id"), nullable=False)
    reference_id = Column(String(32), ForeignKey("trips_projects_clients.id"), nullable=True)
    business_purpose = Column(Text, nullable=True)
    employee_notes = Column(Text, nullable=True)
    submission_date = Column(Date, default=date.today, nullable=False)
    status = Column(String(40), default="DRAFT", nullable=False)
    # DRAFT | AUDITED | PENDING_MANAGER | PENDING_FINANCE_HEAD | NEEDS_INFO | APPROVED | REJECTED
    total_claimed = Column(Float, default=0.0, nullable=False)
    total_allowed = Column(Float, default=0.0, nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    employee = relationship("Employee", back_populates="claims")
    reference = relationship("TripProjectClient")
    receipts = relationship("Receipt", back_populates="claim", cascade="all, delete-orphan")
    line_items = relationship("ExpenseLineItem", back_populates="claim", cascade="all, delete-orphan")
    audit_results = relationship("AuditResult", back_populates="claim", cascade="all, delete-orphan")
    approvals = relationship("ApprovalHistory", back_populates="claim", cascade="all, delete-orphan")
    comments = relationship("ReviewerComment", back_populates="claim", cascade="all, delete-orphan")

class Receipt(Base):
    __tablename__ = "receipts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    claim_id = Column(Integer, ForeignKey("claims.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    stored_path = Column(String(500), nullable=False)
    file_type = Column(String(32), nullable=False)  # jpg, jpeg, png, pdf
    file_size = Column(Integer, nullable=False)
    phash = Column(String(64), nullable=True, index=True)
    extraction_status = Column(String(32), default="PENDING")  # PENDING | COMPLETED | FAILED | MANUAL
    extraction_method = Column(String(32), nullable=True)  # GEMINI | FALLBACK | MANUAL
    detected_language = Column(String(120), nullable=True)
    language_status = Column(String(40), default="PENDING")  # LANGUAGE_DETECTED | TRANSLATION_COMPLETED | TRANSLATION_FAILED | MANUAL_VERIFICATION_REQUIRED
    original_text = Column(Text, nullable=True)
    translated_text = Column(Text, nullable=True)
    raw_extraction = Column(JSON, nullable=True)
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    claim = relationship("Claim", back_populates="receipts")
    extracted_fields = relationship("ExtractedField", back_populates="receipt", cascade="all, delete-orphan")
    line_items = relationship("ExpenseLineItem", back_populates="receipt", cascade="all, delete-orphan")

class ExtractedField(Base):
    __tablename__ = "extracted_fields"

    id = Column(Integer, primary_key=True, autoincrement=True)
    receipt_id = Column(Integer, ForeignKey("receipts.id"), nullable=False)
    field_name = Column(String(64), nullable=False)
    field_value = Column(Text, nullable=True)
    confidence = Column(Float, default=0.0)
    is_edited = Column(Boolean, default=False)

    receipt = relationship("Receipt", back_populates="extracted_fields")

class ExpenseLineItem(Base):
    __tablename__ = "expense_line_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    claim_id = Column(Integer, ForeignKey("claims.id"), nullable=False)
    receipt_id = Column(Integer, ForeignKey("receipts.id"), nullable=True)
    vendor_name = Column(String(200), nullable=True)
    invoice_number = Column(String(100), nullable=True, index=True)
    expense_date = Column(Date, nullable=True)
    category = Column(String(64), nullable=False)
    # Hotel | Meals | Client Meals | Local Travel | Intercity Travel | Laundry | Alcohol | Tobacco | Minibar | Entertainment | Fines | Personal | Other
    city = Column(String(80), nullable=True)
    description = Column(Text, nullable=True)
    quantity = Column(Float, default=1.0)
    unit_price = Column(Float, default=0.0)
    subtotal = Column(Float, nullable=True)
    gst_amount = Column(Float, nullable=True)
    amount_excl_gst = Column(Float, nullable=True)
    total_amount = Column(Float, nullable=True)
    original_amount = Column(Float, nullable=True)  # Preserved verbatim from original receipt/initial entry
    amount_in_words = Column(String(255), nullable=True)
    currency = Column(String(16), default="INR")
    employee_name_on_bill = Column(String(120), nullable=True)
    company_gstin_on_bill = Column(String(32), nullable=True)
    has_receipt = Column(Boolean, default=True)
    breakfast_included = Column(Boolean, default=False)
    attendee_names = Column(Text, nullable=True)
    attendee_count = Column(Integer, default=1)
    written_approval_ref = Column(String(100), nullable=True)
    flight_preapproval_ref = Column(String(100), nullable=True)
    travel_class = Column(String(40), nullable=True)  # Economy | Business | 2nd AC | 1st AC | etc.
    nights = Column(Integer, default=1)
    trip_nights = Column(Integer, nullable=True)
    confidence_json = Column(JSON, nullable=True)

    claim = relationship("Claim", back_populates="line_items")
    receipt = relationship("Receipt", back_populates="line_items")

class AuditResult(Base):
    __tablename__ = "audit_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    claim_id = Column(Integer, ForeignKey("claims.id"), nullable=False)
    line_item_id = Column(Integer, ForeignKey("expense_line_items.id"), nullable=False)
    audit_run_id = Column(String(64), nullable=False, index=True)
    policy_version_snapshot = Column(JSON, nullable=True)
    claimed_amount = Column(Float, default=0.0)
    allowed_amount = Column(Float, nullable=True)
    difference = Column(Float, nullable=True)
    primary_status = Column(String(32), nullable=False)
    # WITHIN POLICY | OVER LIMIT | NEEDS INFO | POSSIBLE DUPLICATE | NOT REIMBURSABLE
    policy_id = Column(String(16), nullable=False)
    explanation = Column(Text, nullable=False)
    required_action = Column(Text, nullable=True)
    supporting_evidence = Column(Text, nullable=True)
    secondary_findings = Column(JSON, nullable=True)
    is_latest = Column(Boolean, default=True, index=True)
    audited_at = Column(DateTime, default=datetime.utcnow)

    claim = relationship("Claim", back_populates="audit_results")
    line_item = relationship("ExpenseLineItem")

class DuplicateMatch(Base):
    __tablename__ = "duplicate_matches"

    id = Column(Integer, primary_key=True, autoincrement=True)
    claim_id = Column(Integer, ForeignKey("claims.id"), nullable=False)
    line_item_id = Column(Integer, ForeignKey("expense_line_items.id"), nullable=False)
    matched_claim_id = Column(Integer, ForeignKey("claims.id"), nullable=False)
    matched_line_item_id = Column(Integer, ForeignKey("expense_line_items.id"), nullable=False)
    match_reason = Column(String(255), nullable=False)
    image_similarity = Column(Float, nullable=True)  # 0.0 to 100.0
    status = Column(String(32), default="PENDING")  # PENDING | CONFIRMED | DISMISSED
    reviewer_note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class ApprovalHistory(Base):
    __tablename__ = "approval_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    claim_id = Column(Integer, ForeignKey("claims.id"), nullable=False)
    actor_role = Column(String(40), nullable=False)  # Employee | Manager | Finance Head
    actor_name = Column(String(120), nullable=False)
    action = Column(String(40), nullable=False)  # SUBMITTED | APPROVED | REJECTED | REQUESTED_INFO
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    claim = relationship("Claim", back_populates="approvals")

class ReviewerComment(Base):
    __tablename__ = "reviewer_comments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    claim_id = Column(Integer, ForeignKey("claims.id"), nullable=False)
    author_role = Column(String(40), nullable=False)
    author_name = Column(String(120), nullable=False)
    comment = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    claim = relationship("Claim", back_populates="comments")


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(16), nullable=True, index=True)
    user_name = Column(String(120), nullable=True)
    user_role = Column(String(40), nullable=True)
    action_type = Column(String(64), nullable=False, index=True)
    description = Column(Text, nullable=False)
    claim_id = Column(Integer, ForeignKey("claims.id"), nullable=True, index=True)
    status = Column(String(24), default="SUCCESS")  # SUCCESS | FLAGGED | DENIED
    details_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)


class ClaimChangeHistory(Base):
    __tablename__ = "claim_change_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    claim_id = Column(Integer, ForeignKey("claims.id"), nullable=False, index=True)
    line_item_id = Column(Integer, ForeignKey("expense_line_items.id"), nullable=True, index=True)
    field_name = Column(String(64), nullable=False)
    previous_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    changed_by_id = Column(String(16), nullable=False)
    changed_by_name = Column(String(120), nullable=False)
    changed_by_role = Column(String(40), nullable=False)
    is_amount_mismatch = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
