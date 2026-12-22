import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, status
from fastapi.responses import Response, FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.auth import (
    create_access_token,
    get_current_user,
    require_auditor,
    verify_password,
    hash_password,
    derive_role_from_designation,
)
from app.core.config import settings
from app.core.database import get_db
from app.models.models import (
    Employee, EmployeeActionLog, CompanySetting, TripProjectClient, Policy, PolicyVersion,
    Claim, Receipt, ExtractedField, ExpenseLineItem,
    AuditResult, DuplicateMatch, ApprovalHistory, ReviewerComment,
    ActivityLog, ClaimChangeHistory,
)
from app.services.activity import log_activity, utc_now_naive
from app.services.extraction import compute_phash, extract_receipt_data
from app.services.audit_engine import run_claim_audit
from app.services.reports import generate_claims_csv, generate_claims_pdf

router = APIRouter(prefix="/api")

# ---------------- Pydantic Request Schemas ----------------

class LoginRequest(BaseModel):
    email: str
    password: str

class RegisterRequest(BaseModel):
    full_name: str
    employee_id: str
    email: str
    phone: str
    department: str
    designation: str
    city: Optional[str] = "Hyderabad"
    password: str
    confirm_password: str

class EmployeeReviewRequest(BaseModel):
    action: str  # APPROVE | REJECT
    note: Optional[str] = None

class EmployeeUpdateRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    department: Optional[str] = None
    designation: Optional[str] = None
    city: Optional[str] = None
    role: Optional[str] = None  # employee | auditor
    note: Optional[str] = None

class EmployeeStatusRequest(BaseModel):
    account_status: str  # APPROVED | DEACTIVATED
    note: Optional[str] = None

class AdminEmployeeCreate(BaseModel):
    full_name: str
    employee_id: str
    email: str
    phone: str
    department: str
    designation: str
    city: Optional[str] = "Hyderabad"
    role: Optional[str] = "employee"  # employee | auditor (admin only)
    password: str
    confirm_password: str

class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    department: Optional[str] = None
    designation: Optional[str] = None
    city: Optional[str] = None
    profile_picture: Optional[str] = None

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str
    confirm_new_password: str

class NotificationPreferencesRequest(BaseModel):
    notify_email: bool = True
    notify_claim_submission: bool = True
    notify_claim_approval: bool = True
    notify_claim_rejection: bool = True
    notify_account_activity: bool = True
    notify_admin_announcements: bool = True

class CompanySettingsRequest(BaseModel):
    company_name: str
    company_gstin: Optional[str] = None
    company_contact_email: Optional[str] = None
    company_head_office: Optional[str] = None
    company_logo: Optional[str] = None
    default_registration_approval: str = "PENDING"
    currency: str = "INR"

class ClaimCreate(BaseModel):
    employee_id: Optional[str] = None
    reference_id: Optional[str] = None
    business_purpose: Optional[str] = None
    employee_notes: Optional[str] = None
    submission_date: Optional[date] = None

class LineItemCreateOrUpdate(BaseModel):
    vendor_name: Optional[str] = None
    invoice_number: Optional[str] = None
    expense_date: Optional[date] = None
    category: str = "Other"
    city: Optional[str] = None
    description: Optional[str] = None
    quantity: float = 1.0
    unit_price: float = 0.0
    subtotal: Optional[float] = None
    gst_amount: Optional[float] = None
    amount_excl_gst: Optional[float] = None
    total_amount: Optional[float] = None
    amount_in_words: Optional[str] = None
    currency: str = "INR"
    employee_name_on_bill: Optional[str] = None
    company_gstin_on_bill: Optional[str] = None
    has_receipt: bool = True
    breakfast_included: bool = False
    attendee_names: Optional[str] = None
    attendee_count: int = 1
    written_approval_ref: Optional[str] = None
    flight_preapproval_ref: Optional[str] = None
    travel_class: Optional[str] = None
    nights: int = 1
    trip_nights: Optional[int] = None

class PolicyCreate(BaseModel):
    policy_code: str
    rule_key: str
    title: str
    description: str
    limit_value: Optional[float] = None
    unit: Optional[str] = None
    rule_type: Optional[str] = None
    target_category: Optional[str] = None
    target_field: Optional[str] = None

class PolicyUpdate(BaseModel):
    limit_value: Optional[float] = None
    is_active: Optional[bool] = None
    description: Optional[str] = None
    change_note: Optional[str] = "Updated via Policy Management"
    changed_by: Optional[str] = None

class DecisionRequest(BaseModel):
    action: str  # APPROVED | REJECTED | REQUESTED_INFO
    actor_role: Optional[str] = None
    actor_name: Optional[str] = None
    comment: Optional[str] = None

class DuplicateResolveRequest(BaseModel):
    action: str  # CONFIRMED | DISMISSED
    reviewer_note: Optional[str] = None

class PlaygroundRerunRequest(BaseModel):
    claim_id: int
    policy_id: int
    new_limit_value: float
    change_note: Optional[str] = "Policy Playground simulation"


# ---------------- Helpers ----------------

def _assert_claim_access(claim: Claim, user: dict):
    if user.get("role") != "auditor" and claim.employee_id != user.get("sub"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own claims")


def _compute_claim_risk(audits: List[AuditResult], pending_dups: int) -> dict:
    """Deterministic explainable AI risk score (0-100) based on real DB audit findings."""
    score = 0
    reasons: List[str] = []
    status_weights = {
        "POSSIBLE DUPLICATE": 45,
        "NOT REIMBURSABLE": 35,
        "OVER LIMIT": 25,
        "NEEDS INFO": 20,
    }
    for a in audits:
        w = status_weights.get(a.primary_status, 0)
        if w > 0:
            score += w
            reasons.append(f"{a.primary_status} ({a.policy_id}): {a.explanation}")
        if a.secondary_findings:
            for sf in a.secondary_findings:
                score += 10
                reasons.append(sf)
    if pending_dups > 0 and not any("DUPLICATE" in r for r in reasons):
        score += 35
        reasons.append(f"{pending_dups} pending duplicate match(es) detected")

    score = min(100, score)
    level = "HIGH" if score >= 60 else ("MEDIUM" if score >= 25 else "LOW")
    return {"risk_score": score, "risk_level": level, "risk_reasons": reasons}


def _safe_user_dict(emp: Employee) -> dict:
    role = emp.role if emp.role in ("employee", "auditor") else derive_role_from_designation(emp.designation)
    return {
        "id": emp.id,
        "name": emp.name,
        "email": emp.email,
        "phone": emp.phone or "",
        "department": emp.department,
        "designation": emp.designation,
        "city": emp.city,
        "manager_id": emp.manager_id,
        "role": role,
        "account_status": (emp.account_status or "APPROVED").upper(),
        "registered_at": str(emp.registered_at) if emp.registered_at else None,
        "last_login_at": str(emp.last_login_at) if emp.last_login_at else None,
        "profile_picture": emp.profile_picture,
        "reviewed_by": emp.reviewed_by,
        "reviewed_at": str(emp.reviewed_at) if emp.reviewed_at else None,
        "review_note": emp.review_note,
    }


# ---------------- Public Auth & Health Endpoints ----------------

@router.get("/health")
def health_check():
    return {"status": "ok", "company": settings.COMPANY_NAME, "currency": settings.CURRENCY}


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register_employee(payload: RegisterRequest, db: Session = Depends(get_db)):
    from sqlalchemy import func
    full_name = payload.full_name.strip()
    emp_id = payload.employee_id.strip().upper()
    email = payload.email.strip().lower()
    phone = payload.phone.strip()
    department = payload.department.strip()
    designation = payload.designation.strip()
    city = (payload.city or "Hyderabad").strip()

    if not all([full_name, emp_id, email, phone, department, designation, payload.password]):
        raise HTTPException(status_code=400, detail="All required fields must be provided.")
    if "@" not in email or "." not in email:
        raise HTTPException(status_code=400, detail="Please enter a valid company email address.")
    if len(payload.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters long.")
    if payload.password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Password and Confirm Password do not match.")

    existing_id = db.query(Employee).filter(func.upper(Employee.id) == emp_id).first()
    if existing_id:
        raise HTTPException(status_code=409, detail=f"Employee ID '{emp_id}' is already registered.")
    existing_email = db.query(Employee).filter(func.lower(Employee.email) == email).first()
    if existing_email:
        raise HTTPException(status_code=409, detail=f"Email '{email}' is already registered.")

    # Public registrations ALWAYS receive 'employee' role and 'PENDING' status
    emp = Employee(
        id=emp_id,
        name=full_name,
        email=email,
        phone=phone,
        department=department,
        designation=designation,
        city=city,
        role="employee",
        account_status="PENDING",
        password_hash=hash_password(payload.password),
        registered_at=datetime.utcnow(),
    )
    db.add(emp)
    db.flush()
    db.add(EmployeeActionLog(
        employee_id=emp.id,
        action="REGISTERED",
        actor_name=full_name,
        details="Self-registered via onboarding form; awaiting admin approval.",
    ))
    log_activity(
        db,
        action_type="REGISTER",
        description=f"New employee registered: {full_name} ({emp.id}) — status PENDING.",
        user_id=emp.id,
        user_name=full_name,
        user_role="employee",
        status="SUCCESS",
        details={"email": email, "department": department, "designation": designation},
    )
    db.commit()
    db.refresh(emp)
    return {
        "message": "Registration submitted successfully. Your account is pending admin approval.",
        "employee": _safe_user_dict(emp),
    }


@router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    from sqlalchemy import func
    email = payload.email.strip().lower()
    emp = db.query(Employee).filter(func.lower(Employee.email) == email).first()
    if not emp:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not emp.password_hash or not verify_password(payload.password, emp.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    acct_status = (emp.account_status or "APPROVED").upper()
    if acct_status == "PENDING":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is waiting for admin approval. Please contact your administrator.",
        )
    if acct_status == "REJECTED":
        reason = f" Reason: {emp.review_note}" if emp.review_note else ""
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your registration request was rejected.{reason}",
        )
    if acct_status == "DEACTIVATED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Please contact your administrator.",
        )

    emp.last_login_at = utc_now_naive()
    log_activity(
        db,
        action_type="LOGIN",
        description=f"{emp.name} ({emp.id}) signed in.",
        user_id=emp.id,
        user_name=emp.name,
        user_role=emp.role or derive_role_from_designation(emp.designation),
        status="SUCCESS",
    )
    db.commit()
    db.refresh(emp)

    token = create_access_token(emp)
    user_info = _safe_user_dict(emp)
    redirect_to = "/auditor/dashboard" if user_info["role"] == "auditor" else "/employee/dashboard"
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user_info,
        "redirect_to": redirect_to,
    }


@router.post("/auth/logout")
def logout(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    log_activity(
        db,
        action_type="LOGOUT",
        description=f"{user['name']} ({user['sub']}) signed out.",
        user=user,
        status="SUCCESS",
    )
    db.commit()
    return {"message": "Logged out successfully."}


@router.get("/auth/me")
def get_me(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    emp = db.query(Employee).filter(Employee.id == user["sub"]).first()
    if not emp:
        raise HTTPException(status_code=404, detail="User not found")
    return _safe_user_dict(emp)


@router.put("/auth/me")
def update_my_profile(
    payload: ProfileUpdateRequest,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from sqlalchemy import func
    emp = db.query(Employee).filter(Employee.id == user["sub"]).first()
    if not emp:
        raise HTTPException(status_code=404, detail="User not found")

    if payload.email is not None:
        new_email = payload.email.strip().lower()
        if "@" not in new_email or "." not in new_email:
            raise HTTPException(status_code=400, detail="Please enter a valid company email address.")
        if new_email != emp.email.lower():
            dup = db.query(Employee).filter(func.lower(Employee.email) == new_email, Employee.id != emp.id).first()
            if dup:
                raise HTTPException(status_code=409, detail=f"Email '{new_email}' is already registered.")
            emp.email = new_email

    if payload.phone is not None:
        phone = payload.phone.strip()
        if phone and len(phone) < 7:
            raise HTTPException(status_code=400, detail="Please enter a valid phone number.")
        emp.phone = phone

    for field in ("name", "department", "designation", "city"):
        val = getattr(payload, field)
        if val is not None and val.strip():
            setattr(emp, field, val.strip())

    if payload.profile_picture is not None:
        if len(payload.profile_picture) > 1_500_000:
            raise HTTPException(status_code=400, detail="Profile picture is too large (max ~1MB).")
        emp.profile_picture = payload.profile_picture or None

    db.add(EmployeeActionLog(
        employee_id=emp.id,
        action="PROFILE_UPDATED",
        actor_name=emp.name,
        details="User updated their own profile details.",
    ))
    db.commit()
    db.refresh(emp)
    return _safe_user_dict(emp)


@router.post("/auth/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == user["sub"]).first()
    if not emp:
        raise HTTPException(status_code=404, detail="User not found")
    if not verify_password(payload.current_password, emp.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if len(payload.new_password) < 6:
        raise HTTPException(status_code=400, detail="New password must be at least 6 characters long.")
    if payload.new_password != payload.confirm_new_password:
        raise HTTPException(status_code=400, detail="New password and confirmation do not match.")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="New password must be different from the current password.")

    emp.password_hash = hash_password(payload.new_password)
    emp.token_version = int(emp.token_version or 1) + 1
    db.add(EmployeeActionLog(
        employee_id=emp.id,
        action="PASSWORD_CHANGED",
        actor_name=emp.name,
        details="User changed their password. Previous sessions revoked.",
    ))
    db.commit()
    db.refresh(emp)
    new_token = create_access_token(emp)
    return {"message": "Password changed successfully.", "access_token": new_token}


@router.post("/auth/logout-all")
def logout_all_sessions(
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == user["sub"]).first()
    if not emp:
        raise HTTPException(status_code=404, detail="User not found")
    emp.token_version = int(emp.token_version or 1) + 1
    db.add(EmployeeActionLog(
        employee_id=emp.id,
        action="LOGOUT_ALL",
        actor_name=emp.name,
        details="Signed out of all active sessions.",
    ))
    db.commit()
    return {"message": "Signed out from all active sessions."}


@router.get("/settings/notifications")
def get_notification_settings(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    emp = db.query(Employee).filter(Employee.id == user["sub"]).first()
    if not emp:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "notify_email": bool(emp.notify_email),
        "notify_claim_submission": bool(emp.notify_claim_submission),
        "notify_claim_approval": bool(emp.notify_claim_approval),
        "notify_claim_rejection": bool(emp.notify_claim_rejection),
        "notify_account_activity": bool(emp.notify_account_activity),
        "notify_admin_announcements": bool(emp.notify_admin_announcements),
    }


@router.put("/settings/notifications")
def update_notification_settings(
    payload: NotificationPreferencesRequest,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == user["sub"]).first()
    if not emp:
        raise HTTPException(status_code=404, detail="User not found")
    emp.notify_email = payload.notify_email
    emp.notify_claim_submission = payload.notify_claim_submission
    emp.notify_claim_approval = payload.notify_claim_approval
    emp.notify_claim_rejection = payload.notify_claim_rejection
    emp.notify_account_activity = payload.notify_account_activity
    emp.notify_admin_announcements = payload.notify_admin_announcements
    db.commit()
    return {
        "message": "Notification preferences saved.",
        **payload.model_dump(),
    }


def _get_or_create_company_settings(db: Session) -> CompanySetting:
    cs = db.query(CompanySetting).first()
    if not cs:
        cs = CompanySetting(
            company_name=settings.COMPANY_NAME,
            company_gstin=settings.COMPANY_GSTIN,
            company_contact_email="finance@meridian.example.com",
            company_head_office=settings.COMPANY_HEAD_OFFICE,
            default_registration_approval="PENDING",
            currency=settings.CURRENCY,
        )
        db.add(cs)
        db.commit()
        db.refresh(cs)
    return cs


@router.get("/settings/company")
def get_company_settings(auditor: dict = Depends(require_auditor), db: Session = Depends(get_db)):
    cs = _get_or_create_company_settings(db)
    return {
        "company_name": cs.company_name,
        "company_gstin": cs.company_gstin,
        "company_contact_email": cs.company_contact_email,
        "company_head_office": cs.company_head_office,
        "company_logo": cs.company_logo,
        "default_registration_approval": cs.default_registration_approval,
        "currency": cs.currency,
        "updated_by": cs.updated_by,
        "updated_at": str(cs.updated_at) if cs.updated_at else None,
    }


@router.put("/settings/company")
def update_company_settings(
    payload: CompanySettingsRequest,
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    if not payload.company_name.strip():
        raise HTTPException(status_code=400, detail="Company name is required.")
    if payload.company_contact_email and ("@" not in payload.company_contact_email or "." not in payload.company_contact_email):
        raise HTTPException(status_code=400, detail="Please enter a valid company contact email.")
    policy = payload.default_registration_approval.strip().upper()
    if policy not in ("PENDING", "APPROVED"):
        raise HTTPException(status_code=400, detail="Default registration approval policy must be PENDING or APPROVED.")
    if payload.company_logo and len(payload.company_logo) > 1_500_000:
        raise HTTPException(status_code=400, detail="Company logo is too large (max ~1MB).")

    cs = _get_or_create_company_settings(db)
    cs.company_name = payload.company_name.strip()
    cs.company_gstin = (payload.company_gstin or "").strip() or None
    cs.company_contact_email = (payload.company_contact_email or "").strip() or None
    cs.company_head_office = (payload.company_head_office or "").strip() or None
    cs.company_logo = payload.company_logo or None
    cs.default_registration_approval = policy
    cs.currency = (payload.currency or "INR").strip().upper()
    cs.updated_by = auditor["name"]
    cs.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(cs)
    return {
        "message": "Company settings saved successfully.",
        "company_name": cs.company_name,
        "company_gstin": cs.company_gstin,
        "company_contact_email": cs.company_contact_email,
        "company_head_office": cs.company_head_office,
        "company_logo": cs.company_logo,
        "default_registration_approval": cs.default_registration_approval,
        "currency": cs.currency,
        "updated_by": cs.updated_by,
        "updated_at": str(cs.updated_at) if cs.updated_at else None,
    }


# ---------------- Shared Authenticated Lookups ----------------

@router.get("/references")
def list_references(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(TripProjectClient).order_by(TripProjectClient.id).all()


@router.get("/policies")
def list_policies(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Policy).order_by(Policy.policy_code, Policy.id).all()


# ---------------- Employee Dashboard Summary ----------------

@router.get("/employee/summary")
def employee_summary(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    claims = db.query(Claim).filter(Claim.employee_id == user["sub"]).order_by(Claim.id.desc()).all()
    claim_ids = [c.id for c in claims]
    latest_audits = (
        db.query(AuditResult)
        .filter(AuditResult.claim_id.in_(claim_ids), AuditResult.is_latest == True)
        .all()
        if claim_ids else []
    )
    audits_by_claim = {}
    for a in latest_audits:
        audits_by_claim.setdefault(a.claim_id, []).append(a)

    pending_claims = sum(1 for c in claims if c.status in ("PENDING_MANAGER", "PENDING_FINANCE_HEAD", "DRAFT", "AUDITED"))
    approved_claims = sum(1 for c in claims if c.status == "APPROVED")
    rejected_claims = sum(1 for c in claims if c.status == "REJECTED")
    flagged_claims = sum(1 for c in claims if c.status == "NEEDS_INFO")

    total_claimed = round(sum(c.total_claimed for c in claims), 2)
    total_approved = round(sum(c.total_allowed for c in claims if c.status == "APPROVED"), 2)

    recent = []
    for c in claims[:10]:
        c_audits = audits_by_claim.get(c.id, [])
        risk = _compute_claim_risk(c_audits, 0)
        recent.append({
            "id": c.id,
            "claim_number": c.claim_number,
            "reference_id": c.reference_id,
            "business_purpose": c.business_purpose,
            "submission_date": str(c.submission_date),
            "status": c.status,
            "total_claimed": c.total_claimed,
            "total_allowed": c.total_allowed,
            "receipt_count": len(c.receipts),
            "audit_count": len(c_audits),
            "risk_score": risk["risk_score"],
            "risk_level": risk["risk_level"],
        })

    return {
        "total_claims": len(claims),
        "pending_claims": pending_claims,
        "approved_claims": approved_claims,
        "rejected_claims": rejected_claims,
        "flagged_claims": flagged_claims,
        "total_claimed": total_claimed,
        "total_approved": total_approved,
        "recent_claims": recent,
    }


# ---------------- Auditor-Only Endpoints ----------------

@router.post("/employees", status_code=status.HTTP_201_CREATED)
def admin_create_employee(
    payload: AdminEmployeeCreate,
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    from sqlalchemy import func
    full_name = payload.full_name.strip()
    emp_id = payload.employee_id.strip().upper()
    email = payload.email.strip().lower()
    phone = payload.phone.strip()
    department = payload.department.strip()
    designation = payload.designation.strip()
    city = (payload.city or "Hyderabad").strip()
    role = (payload.role or "employee").strip().lower()

    if not all([full_name, emp_id, email, phone, department, designation, payload.password]):
        raise HTTPException(status_code=400, detail="All required fields must be provided.")
    if "@" not in email or "." not in email:
        raise HTTPException(status_code=400, detail="Please enter a valid company email address.")
    if role not in ("employee", "auditor"):
        raise HTTPException(status_code=400, detail="Role must be 'employee' or 'auditor'.")
    if len(payload.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters long.")
    if payload.password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Password and Confirm Password do not match.")

    if db.query(Employee).filter(func.upper(Employee.id) == emp_id).first():
        raise HTTPException(status_code=409, detail=f"Employee ID '{emp_id}' is already registered.")
    if db.query(Employee).filter(func.lower(Employee.email) == email).first():
        raise HTTPException(status_code=409, detail=f"Email '{email}' is already registered.")

    # Follows the existing account approval & activation workflow (starts PENDING)
    emp = Employee(
        id=emp_id,
        name=full_name,
        email=email,
        phone=phone,
        department=department,
        designation=designation,
        city=city,
        role=role,
        account_status="PENDING",
        password_hash=hash_password(payload.password),
        registered_at=datetime.utcnow(),
    )
    db.add(emp)
    db.flush()
    db.add(EmployeeActionLog(
        employee_id=emp.id,
        action="ADMIN_CREATED",
        actor_name=auditor["name"],
        details=f"Account created by {auditor['name']} with role '{role}'; awaiting approval.",
    ))
    db.commit()
    db.refresh(emp)
    return {
        "message": f"Employee {emp.name} ({emp.id}) created with PENDING status. Approve in Employee Management to activate login.",
        "employee": _safe_user_dict(emp),
    }


@router.get("/employees")
def list_employees(
    search: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    account_status: Optional[str] = Query(None, alias="status"),
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    emps = db.query(Employee).order_by(Employee.account_status.desc(), Employee.id).all()
    out = []
    for e in emps:
        d = _safe_user_dict(e)
        if department and d["department"].lower() != department.lower():
            continue
        if account_status and d["account_status"].upper() != account_status.upper():
            continue
        if search:
            q = search.strip().lower()
            if q not in d["name"].lower() and q not in d["id"].lower() and q not in d["email"].lower():
                continue
        out.append(d)
    return out


@router.get("/employees/{employee_id}/logs")
def get_employee_logs(
    employee_id: str,
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(EmployeeActionLog)
        .filter(EmployeeActionLog.employee_id == employee_id)
        .order_by(EmployeeActionLog.created_at.desc())
        .all()
    )
    return [
        {
            "id": l.id,
            "action": l.action,
            "actor_name": l.actor_name,
            "details": l.details,
            "created_at": str(l.created_at),
        }
        for l in logs
    ]


@router.post("/employees/{employee_id}/review")
def review_employee_registration(
    employee_id: str,
    payload: EmployeeReviewRequest,
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    if emp.id == auditor["sub"]:
        raise HTTPException(status_code=400, detail="You cannot review your own account.")

    act = payload.action.strip().upper()
    if act == "APPROVE":
        emp.account_status = "APPROVED"
        log_action = "APPROVED"
    elif act == "REJECT":
        emp.account_status = "REJECTED"
        log_action = "REJECTED"
    else:
        raise HTTPException(status_code=400, detail="Action must be APPROVE or REJECT.")

    emp.reviewed_by = auditor["name"]
    emp.reviewed_at = datetime.utcnow()
    emp.review_note = payload.note
    db.add(EmployeeActionLog(
        employee_id=emp.id,
        action=log_action,
        actor_name=auditor["name"],
        details=payload.note or f"Registration {log_action.lower()} by {auditor['name']}.",
    ))
    db.commit()
    db.refresh(emp)
    return _safe_user_dict(emp)


@router.put("/employees/{employee_id}")
def update_employee(
    employee_id: str,
    payload: EmployeeUpdateRequest,
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    from sqlalchemy import func
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    changes = []
    if payload.email and payload.email.strip().lower() != emp.email.lower():
        new_email = payload.email.strip().lower()
        dup = db.query(Employee).filter(func.lower(Employee.email) == new_email, Employee.id != emp.id).first()
        if dup:
            raise HTTPException(status_code=409, detail=f"Email '{new_email}' is already used by another employee.")
        emp.email = new_email
        changes.append(f"email -> {new_email}")

    for field in ("name", "phone", "department", "designation", "city"):
        val = getattr(payload, field)
        if val is not None and val.strip():
            setattr(emp, field, val.strip())
            changes.append(field)

    if payload.role is not None:
        new_role = payload.role.strip().lower()
        if new_role not in ("employee", "auditor"):
            raise HTTPException(status_code=400, detail="Role must be 'employee' or 'auditor'.")
        if emp.id == auditor["sub"] and new_role != emp.role:
            raise HTTPException(status_code=400, detail="You cannot change your own role.")
        if new_role != emp.role:
            emp.role = new_role
            changes.append(f"role -> {new_role}")

    db.add(EmployeeActionLog(
        employee_id=emp.id,
        action="UPDATED",
        actor_name=auditor["name"],
        details=payload.note or f"Updated fields: {', '.join(changes) if changes else 'details'}",
    ))
    db.commit()
    db.refresh(emp)
    return _safe_user_dict(emp)


@router.post("/employees/{employee_id}/status")
def set_employee_status(
    employee_id: str,
    payload: EmployeeStatusRequest,
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    if emp.id == auditor["sub"]:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account.")

    new_status = payload.account_status.strip().upper()
    if new_status not in ("APPROVED", "DEACTIVATED"):
        raise HTTPException(status_code=400, detail="Status must be APPROVED or DEACTIVATED.")

    emp.account_status = new_status
    emp.reviewed_by = auditor["name"]
    emp.reviewed_at = datetime.utcnow()
    if payload.note:
        emp.review_note = payload.note

    action_label = "ACTIVATED" if new_status == "APPROVED" else "DEACTIVATED"
    db.add(EmployeeActionLog(
        employee_id=emp.id,
        action=action_label,
        actor_name=auditor["name"],
        details=payload.note or f"Account {action_label.lower()} by {auditor['name']}.",
    ))
    db.commit()
    db.refresh(emp)
    return _safe_user_dict(emp)


@router.get("/dashboard")
def get_dashboard(auditor: dict = Depends(require_auditor), db: Session = Depends(get_db)):
    claims = db.query(Claim).all()
    employees = {e.id: e for e in db.query(Employee).all()}
    latest_audits = db.query(AuditResult).filter(AuditResult.is_latest == True).all()
    dup_matches = db.query(DuplicateMatch).filter(DuplicateMatch.status == "PENDING").all()

    audits_by_claim = {}
    for a in latest_audits:
        audits_by_claim.setdefault(a.claim_id, []).append(a)
    dups_by_claim = {}
    for d in dup_matches:
        dups_by_claim[d.claim_id] = dups_by_claim.get(d.claim_id, 0) + 1

    total_claims = len(claims)
    pending_claims = sum(1 for c in claims if c.status in ("PENDING_MANAGER", "PENDING_FINANCE_HEAD", "DRAFT", "AUDITED"))
    approved_claims = sum(1 for c in claims if c.status == "APPROVED")
    rejected_claims = sum(1 for c in claims if c.status == "REJECTED")
    flagged_claims = sum(1 for c in claims if c.status == "NEEDS_INFO")

    total_claimed = round(sum(c.total_claimed for c in claims), 2)
    total_approved = round(sum(c.total_allowed for c in claims if c.status == "APPROVED"), 2)

    monthly_map = {}
    for c in claims:
        m = c.submission_date.strftime("%Y-%m") if c.submission_date else "Unknown"
        if m not in monthly_map:
            monthly_map[m] = {"month": m, "claimed": 0.0, "allowed": 0.0}
        monthly_map[m]["claimed"] += c.total_claimed
        monthly_map[m]["allowed"] += c.total_allowed

    dept_map = {}
    for c in claims:
        dept = employees[c.employee_id].department if c.employee_id in employees else "Other"
        dept_map[dept] = dept_map.get(dept, 0.0) + c.total_claimed

    viol_map = {}
    for a in latest_audits:
        viol_map[a.primary_status] = viol_map.get(a.primary_status, 0) + 1

    recent = sorted(claims, key=lambda x: x.created_at or datetime.min, reverse=True)[:10]
    recent_activity = []
    high_risk_count = 0
    for c in claims:
        r = _compute_claim_risk(audits_by_claim.get(c.id, []), dups_by_claim.get(c.id, 0))
        if r["risk_level"] == "HIGH":
            high_risk_count += 1

    for c in recent:
        risk = _compute_claim_risk(audits_by_claim.get(c.id, []), dups_by_claim.get(c.id, 0))
        recent_activity.append({
            "id": c.id,
            "claim_number": c.claim_number,
            "employee_name": employees[c.employee_id].name if c.employee_id in employees else c.employee_id,
            "status": c.status,
            "total_claimed": c.total_claimed,
            "submission_date": str(c.submission_date),
            "risk_score": risk["risk_score"],
            "risk_level": risk["risk_level"],
        })

    return {
        "total_claims": total_claims,
        "pending_claims": pending_claims,
        "approved_claims": approved_claims,
        "rejected_claims": rejected_claims,
        "flagged_claims": flagged_claims,
        "high_risk_claims": high_risk_count,
        "pending_duplicates": len(dup_matches),
        "total_claimed": total_claimed,
        "total_approved": total_approved,
        "monthly_trends": list(monthly_map.values()),
        "department_distribution": [{"department": k, "amount": round(v, 2)} for k, v in dept_map.items()],
        "policy_violations": [{"status": k, "count": v} for k, v in viol_map.items()],
        "recent_activity": recent_activity,
    }


# ---------------- Claims (Role-Scoped) ----------------

@router.get("/claims")
def list_claims(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Claim)
    if user["role"] != "auditor":
        q = q.filter(Claim.employee_id == user["sub"])
    claims = q.order_by(Claim.id.desc()).all()

    emp_map = {e.id: e for e in db.query(Employee).all()}
    claim_ids = [c.id for c in claims]
    latest_audits = (
        db.query(AuditResult)
        .filter(AuditResult.claim_id.in_(claim_ids), AuditResult.is_latest == True)
        .all()
        if claim_ids else []
    )
    audits_by_claim = {}
    for a in latest_audits:
        audits_by_claim.setdefault(a.claim_id, []).append(a)
    pending_dups = (
        db.query(DuplicateMatch)
        .filter(DuplicateMatch.claim_id.in_(claim_ids), DuplicateMatch.status == "PENDING")
        .all()
        if claim_ids else []
    )
    dups_by_claim = {}
    for d in pending_dups:
        dups_by_claim[d.claim_id] = dups_by_claim.get(d.claim_id, 0) + 1

    out = []
    for c in claims:
        emp = emp_map.get(c.employee_id)
        risk = _compute_claim_risk(audits_by_claim.get(c.id, []), dups_by_claim.get(c.id, 0))
        out.append({
            "id": c.id,
            "claim_number": c.claim_number,
            "employee_id": c.employee_id,
            "employee_name": emp.name if emp else c.employee_id,
            "department": emp.department if emp else "",
            "reference_id": c.reference_id,
            "business_purpose": c.business_purpose,
            "submission_date": str(c.submission_date),
            "status": c.status,
            "total_claimed": c.total_claimed,
            "total_allowed": c.total_allowed,
            "is_demo": c.is_demo,
            "receipt_count": len(c.receipts),
            "line_item_count": len(c.line_items),
            "risk_score": risk["risk_score"],
            "risk_level": risk["risk_level"],
            "risk_reasons": risk["risk_reasons"],
        })
    return out


@router.post("/claims")
def create_claim(payload: ClaimCreate, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    # Employees can ONLY submit claims for themselves
    target_emp_id = user["sub"] if user["role"] != "auditor" else (payload.employee_id or user["sub"])
    emp = db.query(Employee).filter(Employee.id == target_emp_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    count = db.query(Claim).count() + 1
    claim_num = f"CLM-2026-{count:04d}-{str(uuid.uuid4())[:4].upper()}"
    claim = Claim(
        claim_number=claim_num,
        employee_id=target_emp_id,
        reference_id=payload.reference_id,
        business_purpose=payload.business_purpose,
        employee_notes=payload.employee_notes,
        submission_date=payload.submission_date or date.today(),
        status="DRAFT",
        is_demo=False,
    )
    db.add(claim)
    db.flush()
    db.add(ApprovalHistory(
        claim_id=claim.id,
        actor_role="Employee" if user["role"] != "auditor" else user["designation"],
        actor_name=user["name"],
        action="SUBMITTED",
        comment="Claim created.",
    ))
    log_activity(
        db,
        action_type="CLAIM_SUBMITTED",
        description=f"Claim {claim.claim_number} created for {target_emp_id}.",
        user=user,
        claim_id=claim.id,
        status="SUCCESS",
        details={"reference_id": claim.reference_id, "business_purpose": claim.business_purpose},
    )
    db.commit()
    db.refresh(claim)
    return claim


@router.get("/claims/{claim_id}")
def get_claim_detail(claim_id: int, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    claim = db.query(Claim).filter(Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    _assert_claim_access(claim, user)

    emp = db.query(Employee).filter(Employee.id == claim.employee_id).first()
    latest_audits = db.query(AuditResult).filter(AuditResult.claim_id == claim_id, AuditResult.is_latest == True).all()
    pending_dups = db.query(DuplicateMatch).filter(DuplicateMatch.claim_id == claim_id, DuplicateMatch.status == "PENDING").count()
    risk = _compute_claim_risk(latest_audits, pending_dups)

    return {
        "claim": {
            "id": claim.id,
            "claim_number": claim.claim_number,
            "employee_id": claim.employee_id,
            "employee_name": emp.name if emp else claim.employee_id,
            "department": emp.department if emp else "",
            "reference_id": claim.reference_id,
            "business_purpose": claim.business_purpose,
            "employee_notes": claim.employee_notes,
            "submission_date": str(claim.submission_date),
            "status": claim.status,
            "total_claimed": claim.total_claimed,
            "total_allowed": claim.total_allowed,
            "is_demo": claim.is_demo,
            "risk_score": risk["risk_score"],
            "risk_level": risk["risk_level"],
            "risk_reasons": risk["risk_reasons"],
        },
        "receipts": [
            {
                "id": r.id,
                "filename": r.filename,
                "file_type": r.file_type,
                "extraction_status": r.extraction_status,
                "extraction_method": r.extraction_method,
                "detected_language": r.detected_language,
                "language_status": r.language_status,
                "original_text": r.original_text,
                "translated_text": r.translated_text,
                "phash": r.phash,
                "raw_extraction": r.raw_extraction,
                "url": f"/api/receipts/{r.id}/file",
            }
            for r in claim.receipts
        ],
        "line_items": claim.line_items,
        "audit_results": latest_audits,
        "approvals": claim.approvals,
        "comments": claim.comments,
    }


@router.post("/claims/{claim_id}/line-items")
def add_line_item(claim_id: int, payload: LineItemCreateOrUpdate, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    claim = db.query(Claim).filter(Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    _assert_claim_access(claim, user)

    data = payload.model_dump()
    if data.get("total_amount") is not None:
        data["original_amount"] = data["total_amount"]
    item = ExpenseLineItem(claim_id=claim_id, **data)
    db.add(item)
    db.flush()
    log_activity(
        db,
        action_type="LINE_ITEM_ADDED",
        description=f"Added {item.category} item (₹{item.total_amount or 0:,.2f}) to claim {claim.claim_number}.",
        user=user,
        claim_id=claim_id,
        status="SUCCESS",
        details={"line_item_id": item.id, "original_amount": item.original_amount, "category": item.category},
    )
    db.commit()
    db.refresh(item)
    return item


@router.put("/line-items/{item_id}")
def update_line_item(item_id: int, payload: LineItemCreateOrUpdate, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    item = db.query(ExpenseLineItem).filter(ExpenseLineItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Line item not found")
    claim = db.query(Claim).filter(Claim.id == item.claim_id).first()
    if claim and user.get("role") != "auditor" and claim.employee_id != user.get("sub"):
        log_activity(
            db,
            action_type="UNAUTHORIZED_MODIFICATION",
            description=f"Blocked unauthorized edit attempt on claim {claim.claim_number} (line item #{item.id}).",
            user=user,
            claim_id=claim.id,
            status="DENIED",
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own claims")

    # Preserve original_amount verbatim if not yet set
    if item.original_amount is None and item.total_amount is not None:
        item.original_amount = item.total_amount

    changes = []
    amount_mismatch = False
    updates = payload.model_dump()
    for k, new_val in updates.items():
        if k == "original_amount":
            continue
        old_val = getattr(item, k, None)
        if str(old_val) != str(new_val) and not (old_val is None and new_val == ""):
            is_mismatch = False
            if k == "total_amount" and item.original_amount is not None and new_val is not None:
                if abs(float(new_val) - float(item.original_amount)) > 0.01:
                    is_mismatch = True
                    amount_mismatch = True
            db.add(ClaimChangeHistory(
                claim_id=item.claim_id,
                line_item_id=item.id,
                field_name=k,
                previous_value=str(old_val) if old_val is not None else None,
                new_value=str(new_val) if new_val is not None else None,
                changed_by_id=user["sub"],
                changed_by_name=user["name"],
                changed_by_role=user["role"],
                is_amount_mismatch=is_mismatch,
                created_at=utc_now_naive(),
            ))
            changes.append({"field": k, "old": str(old_val), "new": str(new_val)})
            setattr(item, k, new_val)

    # Recalculate claim total_claimed
    if claim:
        all_items = db.query(ExpenseLineItem).filter(ExpenseLineItem.claim_id == claim.id).all()
        claim.total_claimed = round(sum(float(i.total_amount or 0.0) for i in all_items), 2)

    if changes:
        desc = (
            f"Modified {len(changes)} field(s) on claim {claim.claim_number if claim else item.claim_id}."
            + (f" AMOUNT MISMATCH vs original ₹{item.original_amount:,.2f}!" if amount_mismatch and item.original_amount is not None else "")
        )
        log_activity(
            db,
            action_type="CLAIM_MODIFIED",
            description=desc,
            user=user,
            claim_id=item.claim_id,
            status="FLAGGED" if amount_mismatch else "SUCCESS",
            details={
                "line_item_id": item.id,
                "original_amount": item.original_amount,
                "new_amount": item.total_amount,
                "changes": changes,
            },
        )
    db.commit()
    db.refresh(item)
    return item


@router.post("/claims/{claim_id}/receipts")
async def upload_receipt(
    claim_id: int,
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    claim = db.query(Claim).filter(Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    _assert_claim_access(claim, user)

    ext = Path(file.filename or "").suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'. Allowed: JPG, JPEG, PNG, PDF.")

    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit.")

    safe_name = f"{claim_id}_{uuid.uuid4().hex[:8]}{ext}"
    dest_path = settings.UPLOAD_DIR / safe_name
    dest_path.write_bytes(content)

    phash = compute_phash(dest_path)
    extracted, method = extract_receipt_data(dest_path)

    receipt = Receipt(
        claim_id=claim_id,
        filename=file.filename or safe_name,
        stored_path=str(dest_path),
        file_type=ext.lstrip("."),
        file_size=len(content),
        phash=phash,
        extraction_status="COMPLETED" if method == "GEMINI" else "MANUAL",
        extraction_method=method,
        detected_language=extracted.detected_language,
        language_status=extracted.translation_status,
        original_text=extracted.original_text,
        translated_text=extracted.translated_text,
        raw_extraction=extracted.model_dump(),
    )
    db.add(receipt)
    db.flush()

    exp_date = None
    if extracted.receipt_date:
        try:
            exp_date = date.fromisoformat(extracted.receipt_date)
        except Exception:
            exp_date = None

    excl_gst = extracted.amount_excl_gst
    if excl_gst is None and extracted.total_amount is not None and extracted.gst_amount is not None:
        excl_gst = round(extracted.total_amount - extracted.gst_amount, 2)

    line_item = ExpenseLineItem(
        claim_id=claim_id,
        receipt_id=receipt.id,
        vendor_name=extracted.vendor_name,
        invoice_number=extracted.invoice_number,
        expense_date=exp_date,
        category=extracted.category or "Other",
        city=extracted.city,
        description=extracted.business_purpose or (extracted.line_items[0].description if extracted.line_items else "Uploaded receipt"),
        quantity=1.0,
        unit_price=extracted.total_amount or 0.0,
        subtotal=extracted.subtotal,
        gst_amount=extracted.gst_amount,
        amount_excl_gst=excl_gst,
        total_amount=extracted.total_amount,
        original_amount=extracted.total_amount,
        amount_in_words=extracted.amount_in_words,
        currency=extracted.currency or "INR",
        employee_name_on_bill=extracted.employee_name,
        company_gstin_on_bill=extracted.company_gstin,
        has_receipt=True,
        breakfast_included=extracted.breakfast_included,
        nights=extracted.nights or 1,
        attendee_names=extracted.attendees,
        travel_class=extracted.travel_class,
        written_approval_ref=extracted.approval_ref,
        flight_preapproval_ref=extracted.approval_ref,
        confidence_json=extracted.field_confidence,
    )
    db.add(line_item)
    log_activity(
        db,
        action_type="BILL_UPLOADED",
        description=f"Uploaded receipt '{receipt.filename}' ({method}, lang: {extracted.detected_language or 'Unknown'}) to claim {claim.claim_number}.",
        user=user,
        claim_id=claim_id,
        status="SUCCESS",
        details={
            "receipt_id": receipt.id,
            "filename": receipt.filename,
            "extraction_method": method,
            "original_amount": extracted.total_amount,
            "detected_language": extracted.detected_language,
        },
    )
    db.commit()
    db.refresh(receipt)
    return {"receipt_id": receipt.id, "extraction_method": method, "extracted": extracted.model_dump(), "line_item_id": line_item.id}


@router.get("/receipts/{receipt_id}/file")
def get_receipt_file(receipt_id: int, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    rec = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not rec or not Path(rec.stored_path).exists():
        raise HTTPException(status_code=404, detail="Receipt file not found")
    claim = db.query(Claim).filter(Claim.id == rec.claim_id).first()
    if claim:
        _assert_claim_access(claim, user)
    return FileResponse(rec.stored_path, filename=rec.filename)


@router.post("/receipts/{receipt_id}/re-extract")
def re_extract_receipt(receipt_id: int, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    rec = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Receipt not found")
    claim = db.query(Claim).filter(Claim.id == rec.claim_id).first()
    if claim:
        _assert_claim_access(claim, user)

    extracted, method = extract_receipt_data(Path(rec.stored_path))
    rec.raw_extraction = extracted.model_dump()
    rec.extraction_method = method
    rec.extraction_status = "COMPLETED" if method == "GEMINI" else "MANUAL"
    rec.detected_language = extracted.detected_language
    rec.language_status = extracted.translation_status
    rec.original_text = extracted.original_text
    rec.translated_text = extracted.translated_text

    exp_date = None
    if extracted.receipt_date:
        try:
            exp_date = date.fromisoformat(extracted.receipt_date)
        except Exception:
            exp_date = None

    excl_gst = extracted.amount_excl_gst
    if excl_gst is None and extracted.total_amount is not None and extracted.gst_amount is not None:
        excl_gst = round(extracted.total_amount - extracted.gst_amount, 2)

    item = db.query(ExpenseLineItem).filter(ExpenseLineItem.receipt_id == rec.id).first()
    if item:
        item.vendor_name = extracted.vendor_name
        item.invoice_number = extracted.invoice_number
        item.expense_date = exp_date
        item.category = extracted.category or "Other"
        item.city = extracted.city
        item.subtotal = extracted.subtotal
        item.gst_amount = extracted.gst_amount
        item.amount_excl_gst = excl_gst
        item.total_amount = extracted.total_amount
        item.amount_in_words = extracted.amount_in_words
        item.currency = extracted.currency or "INR"
        item.employee_name_on_bill = extracted.employee_name
        item.company_gstin_on_bill = extracted.company_gstin
        item.breakfast_included = extracted.breakfast_included
        item.nights = extracted.nights or 1
        item.attendee_names = extracted.attendees
        item.travel_class = extracted.travel_class
        item.written_approval_ref = extracted.approval_ref
        item.flight_preapproval_ref = extracted.approval_ref
        item.confidence_json = extracted.field_confidence

    db.commit()
    return {"receipt_id": rec.id, "extraction_method": method, "extracted": extracted.model_dump()}


@router.post("/claims/{claim_id}/audit")
def audit_claim(claim_id: int, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    claim = db.query(Claim).filter(Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    _assert_claim_access(claim, user)

    results = run_claim_audit(db, claim_id)
    serialized = [
        {
            "id": r.id,
            "claim_id": r.claim_id,
            "line_item_id": r.line_item_id,
            "primary_status": r.primary_status,
            "policy_id": r.policy_id,
            "claimed_amount": r.claimed_amount,
            "allowed_amount": r.allowed_amount,
            "difference": r.difference,
            "explanation": r.explanation,
            "required_action": r.required_action,
            "supporting_evidence": r.supporting_evidence,
            "secondary_findings": r.secondary_findings,
            "audited_at": str(r.audited_at),
        }
        for r in results
    ]
    return {"claim_id": claim_id, "results_count": len(serialized), "results": serialized}


# ---------------- Auditor-Only Audit, Duplicate, Approval, Policy & Reports ----------------

@router.get("/audit-results")
def list_audit_results(
    status_filter: Optional[str] = Query(None, alias="status"),
    category: Optional[str] = Query(None),
    employee_id: Optional[str] = Query(None),
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    results = db.query(AuditResult).filter(AuditResult.is_latest == True).order_by(AuditResult.id.desc()).all()
    claims_map = {c.id: c for c in db.query(Claim).all()}
    emp_map = {e.id: e for e in db.query(Employee).all()}
    items_map = {i.id: i for i in db.query(ExpenseLineItem).all()}

    out = []
    for r in results:
        cl = claims_map.get(r.claim_id)
        it = items_map.get(r.line_item_id)
        emp = emp_map.get(cl.employee_id) if cl else None
        if status_filter and r.primary_status != status_filter:
            continue
        if category and it and it.category != category:
            continue
        if employee_id and cl and cl.employee_id != employee_id:
            continue
        risk = _compute_claim_risk([r], 0)
        out.append({
            "id": r.id,
            "claim_id": r.claim_id,
            "claim_number": cl.claim_number if cl else "",
            "employee_id": cl.employee_id if cl else "",
            "employee_name": emp.name if emp else "",
            "department": emp.department if emp else "",
            "category": it.category if it else "",
            "vendor_name": it.vendor_name if it else "",
            "expense_date": str(it.expense_date) if it and it.expense_date else "",
            "claimed_amount": r.claimed_amount,
            "allowed_amount": r.allowed_amount,
            "difference": r.difference,
            "primary_status": r.primary_status,
            "policy_id": r.policy_id,
            "explanation": r.explanation,
            "required_action": r.required_action,
            "supporting_evidence": r.supporting_evidence,
            "secondary_findings": r.secondary_findings,
            "risk_score": risk["risk_score"],
            "risk_level": risk["risk_level"],
            "audited_at": str(r.audited_at),
        })
    return out


@router.get("/duplicates")
def list_duplicates(auditor: dict = Depends(require_auditor), db: Session = Depends(get_db)):
    matches = db.query(DuplicateMatch).order_by(DuplicateMatch.id.desc()).all()
    claims_map = {c.id: c for c in db.query(Claim).all()}
    items_map = {i.id: i for i in db.query(ExpenseLineItem).all()}
    emp_map = {e.id: e for e in db.query(Employee).all()}
    out = []
    for m in matches:
        c1 = claims_map.get(m.claim_id)
        c2 = claims_map.get(m.matched_claim_id)
        i1 = items_map.get(m.line_item_id)
        i2 = items_map.get(m.matched_line_item_id)
        out.append({
            "id": m.id,
            "status": m.status,
            "match_reason": m.match_reason,
            "image_similarity": m.image_similarity,
            "reviewer_note": m.reviewer_note,
            "current": {
                "claim_id": m.claim_id,
                "claim_number": c1.claim_number if c1 else "",
                "employee_name": emp_map[c1.employee_id].name if c1 and c1.employee_id in emp_map else "",
                "vendor_name": i1.vendor_name if i1 else "",
                "invoice_number": i1.invoice_number if i1 else "",
                "expense_date": str(i1.expense_date) if i1 and i1.expense_date else "",
                "amount": i1.total_amount if i1 else 0,
            },
            "matched": {
                "claim_id": m.matched_claim_id,
                "claim_number": c2.claim_number if c2 else "",
                "employee_name": emp_map[c2.employee_id].name if c2 and c2.employee_id in emp_map else "",
                "vendor_name": i2.vendor_name if i2 else "",
                "invoice_number": i2.invoice_number if i2 else "",
                "expense_date": str(i2.expense_date) if i2 and i2.expense_date else "",
                "amount": i2.total_amount if i2 else 0,
            },
        })
    return out


@router.post("/duplicates/{match_id}/resolve")
def resolve_duplicate(
    match_id: int,
    payload: DuplicateResolveRequest,
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    m = db.query(DuplicateMatch).filter(DuplicateMatch.id == match_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Duplicate match not found")
    m.status = payload.action
    m.reviewer_note = payload.reviewer_note
    log_activity(
        db,
        action_type="DUPLICATE_RESOLVED",
        description=f"Duplicate match #{m.id} marked as {payload.action}.",
        user=auditor,
        claim_id=m.claim_id,
        status="SUCCESS",
        details={"match_id": m.id, "resolution": payload.action, "note": payload.reviewer_note},
    )
    db.commit()
    return m


@router.post("/claims/{claim_id}/decision")
def make_decision(
    claim_id: int,
    payload: DecisionRequest,
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    claim = db.query(Claim).filter(Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    if payload.action == "APPROVED":
        claim.status = "APPROVED"
    elif payload.action == "REJECTED":
        claim.status = "REJECTED"
    elif payload.action == "REQUESTED_INFO":
        claim.status = "NEEDS_INFO"
    else:
        raise HTTPException(status_code=400, detail="Invalid action")

    actor_role = auditor["designation"]
    actor_name = auditor["name"]

    db.add(ApprovalHistory(
        claim_id=claim_id,
        actor_role=actor_role,
        actor_name=actor_name,
        action=payload.action,
        comment=payload.comment,
    ))
    if payload.comment:
        db.add(ReviewerComment(
            claim_id=claim_id,
            author_role=actor_role,
            author_name=actor_name,
            comment=payload.comment,
        ))
    log_activity(
        db,
        action_type=f"CLAIM_{payload.action}",
        description=f"Claim {claim.claim_number} marked {payload.action} by {actor_name}.",
        user=auditor,
        claim_id=claim_id,
        status="SUCCESS",
        details={"decision": payload.action, "comment": payload.comment},
    )
    db.commit()
    return {"claim_id": claim_id, "status": claim.status}


@router.post("/policies")
def create_policy(payload: PolicyCreate, auditor: dict = Depends(require_auditor), db: Session = Depends(get_db)):
    p = Policy(**payload.model_dump(), is_active=True, version=1)
    db.add(p)
    db.flush()
    db.add(PolicyVersion(
        policy_id=p.id,
        rule_key=p.rule_key,
        version=1,
        limit_value=p.limit_value,
        is_active=True,
        changed_by=auditor["name"],
        change_note="Created new policy",
    ))
    log_activity(
        db,
        action_type="ADMIN_POLICY_CREATED",
        description=f"Policy {p.policy_code} ({p.title}) created by {auditor['name']}.",
        user=auditor,
        status="SUCCESS",
        details={"policy_code": p.policy_code, "limit_value": p.limit_value},
    )
    db.commit()
    db.refresh(p)
    return p


@router.put("/policies/{policy_id}")
def update_policy(
    policy_id: int,
    payload: PolicyUpdate,
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    p = db.query(Policy).filter(Policy.id == policy_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Policy not found")
    if payload.limit_value is not None:
        p.limit_value = payload.limit_value
    if payload.is_active is not None:
        p.is_active = payload.is_active
    if payload.description is not None:
        p.description = payload.description
    p.version += 1
    db.add(PolicyVersion(
        policy_id=p.id,
        rule_key=p.rule_key,
        version=p.version,
        limit_value=p.limit_value,
        is_active=p.is_active,
        changed_by=auditor["name"],
        change_note=payload.change_note,
    ))
    db.commit()
    db.refresh(p)
    return p


@router.get("/policies/{policy_id}/history")
def policy_history(policy_id: int, auditor: dict = Depends(require_auditor), db: Session = Depends(get_db)):
    return db.query(PolicyVersion).filter(PolicyVersion.policy_id == policy_id).order_by(PolicyVersion.version.desc()).all()


@router.post("/playground/rerun")
def playground_rerun(
    payload: PlaygroundRerunRequest,
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    prev_results = db.query(AuditResult).filter(
        AuditResult.claim_id == payload.claim_id,
        AuditResult.is_latest == True,
    ).all()
    prev_map = {
        r.line_item_id: {
            "primary_status": r.primary_status,
            "allowed_amount": r.allowed_amount,
            "explanation": r.explanation,
        }
        for r in prev_results
    }

    p = db.query(Policy).filter(Policy.id == payload.policy_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Policy not found")
    old_limit = p.limit_value
    p.limit_value = payload.new_limit_value
    p.version += 1
    db.add(PolicyVersion(
        policy_id=p.id,
        rule_key=p.rule_key,
        version=p.version,
        limit_value=p.limit_value,
        is_active=p.is_active,
        changed_by=f"{auditor['name']} (Playground)",
        change_note=payload.change_note,
    ))
    db.commit()

    new_results = run_claim_audit(db, payload.claim_id)
    comparisons = []
    for nr in new_results:
        prev = prev_map.get(nr.line_item_id, {})
        comparisons.append({
            "line_item_id": nr.line_item_id,
            "claimed_amount": nr.claimed_amount,
            "previous_status": prev.get("primary_status", "N/A"),
            "new_status": nr.primary_status,
            "previous_allowed": prev.get("allowed_amount"),
            "new_allowed": nr.allowed_amount,
            "changed": prev.get("primary_status") != nr.primary_status or prev.get("allowed_amount") != nr.allowed_amount,
            "explanation": nr.explanation,
        })

    return {
        "policy_title": p.title,
        "old_limit": old_limit,
        "new_limit": p.limit_value,
        "policy_version": p.version,
        "comparisons": comparisons,
    }


@router.get("/reports/csv")
def export_csv(
    report_type: str = Query("monthly"),
    auditor: dict = Depends(require_auditor),
    db: Session = Depends(get_db),
):
    data = generate_claims_csv(db, report_type=report_type)
    return Response(
        content=data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=claimnetra_{report_type}_report.csv"},
    )


@router.get("/activity-logs")
def list_activity_logs(
    employee_id: Optional[str] = Query(None),
    claim_id: Optional[int] = Query(None),
    action_type: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    limit: int = Query(200, ge=1, le=500),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Append-only activity logs. Employees see ONLY their own records; auditors/admins see company-wide."""
    q = db.query(ActivityLog)
    if user.get("role") != "auditor":
        q = q.filter(ActivityLog.user_id == user["sub"])
    elif employee_id:
        q = q.filter(ActivityLog.user_id == employee_id.strip().upper())

    if claim_id is not None:
        q = q.filter(ActivityLog.claim_id == claim_id)
    if action_type:
        q = q.filter(ActivityLog.action_type == action_type.strip().upper())
    if date_from:
        q = q.filter(ActivityLog.created_at >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        q = q.filter(ActivityLog.created_at <= datetime.combine(date_to, datetime.max.time()))

    rows = q.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "user_name": r.user_name,
            "user_role": r.user_role,
            "action_type": r.action_type,
            "description": r.description,
            "claim_id": r.claim_id,
            "status": r.status,
            "details": r.details_json,
            "created_at": str(r.created_at),
        }
        for r in rows
    ]


@router.get("/claims/{claim_id}/history")
def get_claim_change_history(
    claim_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return preserved original amounts, current amounts, receipt URLs, and full change history."""
    claim = db.query(Claim).filter(Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    _assert_claim_access(claim, user)

    changes = (
        db.query(ClaimChangeHistory)
        .filter(ClaimChangeHistory.claim_id == claim_id)
        .order_by(ClaimChangeHistory.created_at.desc(), ClaimChangeHistory.id.desc())
        .all()
    )
    items_summary = []
    for it in claim.line_items:
        orig = it.original_amount
        if orig is None and it.receipt and isinstance(it.receipt.raw_extraction, dict):
            raw_tot = it.receipt.raw_extraction.get("total_amount")
            if raw_tot is not None:
                try:
                    orig = float(raw_tot)
                except (TypeError, ValueError):
                    orig = None
        curr = it.total_amount
        mismatch = (orig is not None and curr is not None and abs(float(orig) - float(curr)) > 0.01)
        items_summary.append({
            "line_item_id": it.id,
            "vendor_name": it.vendor_name,
            "category": it.category,
            "original_amount": orig,
            "current_amount": curr,
            "difference": round(float(curr) - float(orig), 2) if (orig is not None and curr is not None) else None,
            "is_amount_mismatch": mismatch,
            "receipt_url": f"/api/receipts/{it.receipt_id}/file" if it.receipt_id else None,
        })

    return {
        "claim_id": claim.id,
        "claim_number": claim.claim_number,
        "items": items_summary,
        "changes": [
            {
                "id": ch.id,
                "line_item_id": ch.line_item_id,
                "field_name": ch.field_name,
                "previous_value": ch.previous_value,
                "new_value": ch.new_value,
                "changed_by_id": ch.changed_by_id,
                "changed_by_name": ch.changed_by_name,
                "changed_by_role": ch.changed_by_role,
                "is_amount_mismatch": ch.is_amount_mismatch,
                "created_at": str(ch.created_at),
            }
            for ch in changes
        ],
    }


@router.get("/reports/pdf")
def export_pdf(auditor: dict = Depends(require_auditor), db: Session = Depends(get_db)):
    data = generate_claims_pdf(db)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=claimnetra_monthly_report.pdf"},
    )
