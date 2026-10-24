"""Dedicated API Router for Persistent Activity Logs & Audit History.

Endpoints:
- GET /api/activity-logs: Searchable, filterable activity history with RBAC.
- POST /api/activity-logs/record: Allows authenticated clients to record client-side actions (e.g. report download).
"""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.api.routes import _get_current_user_from_header
from backend.database.connection import get_db
from backend.services.activity_logger import ActionType, get_activity_filters, log_activity, query_activities

logger = logging.getLogger("genomeai.activity_routes")

router = APIRouter(prefix="/activity-logs", tags=["Activity & Audit Logging"])


def _resolve_caller(authorization: Optional[str], db: Session) -> Dict[str, Any]:
    """Validates authorization header and returns user & lab context."""
    user_info = _get_current_user_from_header(authorization, db=db)
    return {
        "user_id": user_info.get("user_id"),
        "lab_id": user_info.get("lab_id"),
        "email": user_info.get("email"),
        "full_name": user_info.get("full_name"),
        "role": user_info.get("role"),
    }


class RecordClientActivityRequest(BaseModel):
    action_type: str = Field(..., max_length=100, description="Action type constant")
    entity_type: Optional[str] = Field(None, max_length=50)
    entity_id: Optional[str] = Field(None, max_length=100)
    patient_id: Optional[str] = Field(None, max_length=50)
    case_id: Optional[str] = Field(None, max_length=50)
    status: str = Field("SUCCESS", max_length=30)
    error_category: Optional[str] = Field(None, max_length=100)
    metadata: Optional[Dict[str, Any]] = None
    idempotency_key: Optional[str] = Field(None, max_length=100)


@router.get("", summary="Search and filter persistent activity logs")
def get_activity_logs(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(20, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search term for actor, action, patient, case"),
    action_type: Optional[str] = Query(None, description="Filter by specific action type"),
    login_only: bool = Query(False, description="Show only successful and failed login events"),
    status: Optional[str] = Query(None, description="Filter by status: SUCCESS, FAILURE, STARTED"),
    patient_id: Optional[str] = Query(None, description="Filter by target patient ID"),
    case_id: Optional[str] = Query(None, description="Filter by target case ID"),
    user_id: Optional[int] = Query(None, description="Filter by actor user ID (Admin only)"),
    start_date: Optional[str] = Query(None, description="ISO start date filter"),
    end_date: Optional[str] = Query(None, description="ISO end date filter"),
    include_synthetic: bool = Query(False, description="Whether to include synthetic demo or test fixture records"),
    source_type: Optional[str] = Query(None, description="Filter by provenance source: operational, test_fixture, system, all"),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Retrieves paginated, authorized activity logs.

    Role-based Authorization:
    - Administrators & Laboratory Managers can inspect all activities for their lab tenancy.
    - Other laboratory personnel can only see their own activities.
    - Tenancy isolation is strictly enforced; cross-lab logs are never returned.
    """
    caller = _resolve_caller(authorization, db)
    lab_id = caller["lab_id"]
    caller_role = caller.get("role", "Student")
    caller_user_id = caller.get("user_id", 0)

    # Parse optional date bounds safely
    parsed_start = None
    if start_date:
        try:
            parsed_start = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
        except Exception:
            pass

    parsed_end = None
    if end_date:
        try:
            parsed_end = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
        except Exception:
            pass

    logs, total = query_activities(
        lab_id=lab_id,
        caller_role=caller_role,
        caller_user_id=caller_user_id,
        search=search,
        action_type="LOGIN_EVENTS" if login_only else action_type,
        status=status,
        patient_id=patient_id,
        case_id=case_id,
        user_id_filter=user_id,
        start_date=parsed_start,
        end_date=parsed_end,
        include_synthetic=include_synthetic,
        source_type=source_type,
        page=page,
        limit=limit,
        db=db,
    )

    return {
        "success": True,
        "total": total,
        "page": page,
        "limit": limit,
        "logs": logs,
        "caller": {
            "user_id": caller_user_id,
            "role": caller_role,
            "can_view_all_lab_logs": caller_role in ("Administrator", "Laboratory Manager"),
        },
    }


@router.get("/filters", summary="Retrieve available filter options for activity logs")
def get_filters(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Returns available action types, statuses, and laboratory users for audit filtering."""
    caller = _resolve_caller(authorization, db)
    return {
        "success": True,
        "filters": get_activity_filters(
            lab_id=caller["lab_id"],
            caller_role=caller.get("role", "Student"),
            caller_user_id=caller.get("user_id", 0),
            db=db,
        ),
    }


@router.post("/record", summary="Record a validated client-side event (e.g., report download)", status_code=status.HTTP_201_CREATED)
def record_activity(
    req: RecordClientActivityRequest,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Securely records an authenticated event.

    Actor identity is derived exclusively from server-side JWT authentication,
    preventing clients from impersonating other users.
    """
    caller = _resolve_caller(authorization, db)
    lab_id = caller["lab_id"]
    user_id = caller["user_id"]

    entry = log_activity(
        action_type=req.action_type,
        status=req.status,
        user_id=user_id,
        lab_id=lab_id,
        actor_email=caller.get("email"),
        actor_name=caller.get("full_name"),
        entity_type=req.entity_type,
        entity_id=req.entity_id,
        patient_id=req.patient_id,
        case_id=req.case_id,
        error_category=req.error_category,
        metadata=req.metadata,
        idempotency_key=req.idempotency_key,
        db=db,
    )

    if not entry:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to record activity log in database.",
        )

    db.commit()

    return {
        "success": True,
        "activity_id": entry.activity_id,
        "action_type": entry.action_type,
        "status": entry.status,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }
