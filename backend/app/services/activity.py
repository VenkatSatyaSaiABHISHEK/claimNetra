from datetime import datetime, timezone
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from app.models.models import ActivityLog


def utc_now_naive() -> datetime:
    """Server-generated UTC timestamp (naive for SQLite compatibility)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def log_activity(
    db: Session,
    action_type: str,
    description: str,
    user: Optional[Dict[str, Any]] = None,
    user_id: Optional[str] = None,
    user_name: Optional[str] = None,
    user_role: Optional[str] = None,
    claim_id: Optional[int] = None,
    status: str = "SUCCESS",
    details: Optional[Dict[str, Any]] = None,
) -> ActivityLog:
    """Append-only server-timestamped activity log record."""
    uid = user_id if user_id is not None else (user.get("sub") if user else None)
    uname = user_name if user_name is not None else (user.get("name") if user else None)
    urole = user_role if user_role is not None else (user.get("role") if user else None)

    entry = ActivityLog(
        user_id=uid,
        user_name=uname,
        user_role=urole,
        action_type=action_type,
        description=description,
        claim_id=claim_id,
        status=status,
        details_json=details,
        created_at=utc_now_naive(),
    )
    db.add(entry)
    return entry
