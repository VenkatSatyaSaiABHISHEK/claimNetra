import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Employee

SECRET_KEY = os.getenv("JWT_SECRET_KEY", "claimnetra-dev-secret-change-in-prod")
TOKEN_EXPIRE_SECONDS = 60 * 60 * 12  # 12 hours
security = HTTPBearer(auto_error=False)

PBKDF2_ITERATIONS = 100_000


def derive_role_from_designation(designation: str) -> str:
    """Server-side authoritative role mapping."""
    return "auditor" if designation in ("Manager", "Finance Head") else "employee"


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: Optional[str]) -> bool:
    if not stored_hash or not password:
        return False
    try:
        parts = stored_hash.split("$")
        if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
            return False
        iterations = int(parts[1])
        salt = parts[2]
        expected_hex = parts[3]
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("utf-8")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(employee: Employee) -> str:
    role = employee.role if employee.role in ("employee", "auditor") else derive_role_from_designation(employee.designation)
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url_encode(json.dumps({
        "sub": employee.id,
        "email": employee.email,
        "name": employee.name,
        "role": role,
        "department": employee.department,
        "designation": employee.designation,
        "tv": int(employee.token_version or 1),
        "exp": int(time.time()) + TOKEN_EXPIRE_SECONDS,
    }).encode())
    sig = hmac.new(SECRET_KEY.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Invalid token format")
        header, payload, sig = parts
        expected_sig = _b64url_encode(
            hmac.new(SECRET_KEY.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(sig, expected_sig):
            raise ValueError("Invalid signature")
        data = json.loads(_b64url_decode(payload))
        if data.get("exp", 0) < int(time.time()):
            raise ValueError("Token expired")
        return data
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")


def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
) -> dict:
    if not creds or not creds.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    payload = decode_access_token(creds.credentials)
    emp = db.query(Employee).filter(Employee.id == payload.get("sub")).first()
    if not emp:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    # Support "Logout from all sessions" by matching token_version
    current_tv = int(emp.token_version or 1)
    token_tv = payload.get("tv")
    if token_tv is not None and int(token_tv) != current_tv:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has been revoked. Please sign in again.")
    acct_status = (emp.account_status or "APPROVED").upper()
    if acct_status != "APPROVED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account is {acct_status.lower()} and cannot access the system.",
        )
    # Always trust the DB role, never a tampered or stale token role
    db_role = emp.role if emp.role in ("employee", "auditor") else derive_role_from_designation(emp.designation)
    return {
        "sub": emp.id,
        "email": emp.email,
        "name": emp.name,
        "role": db_role,
        "department": emp.department,
        "designation": emp.designation,
        "city": emp.city,
        "account_status": acct_status,
    }


def require_auditor(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") != "auditor":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Auditor privileges required")
    return user
