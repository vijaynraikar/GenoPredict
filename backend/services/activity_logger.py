"""Reliable, Database-Backed Persistent Activity Logging Service for GenomeAI LIS.

Features:
- Thread-safe, transaction-aware logging of critical operational and clinical events.
- Automatic metadata sanitization: strips credentials, tokens, secrets, raw sequences, and VCF content.
- Deduplication of retry attempts and idempotency tracking.
- Role-based authorization filtering (Admin/Manager sees lab tenancy, users see own actions).
- Append-only audit integrity.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import logging
from typing import Any, Dict, List, Optional, Tuple
import uuid

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from backend.database.connection import SessionLocal
from backend.database.models import ActivityLog, Laboratory, User

logger = logging.getLogger("genomeai.activity_logger")

# Sensitive keys to scrub from metadata
SENSITIVE_KEYS = {
    "password",
    "password_hash",
    "old_password",
    "new_password",
    "access_token",
    "token",
    "secret",
    "api_key",
    "authorization",
    "dna_sequence",
    "sequence",
    "vcf_content",
    "raw_vcf",
    "raw_data",
    "jwt",
    "bearer",
    "cookie",
    "credential",
    "credentials",
    "genotype",
    "genotypes",
    "raw_sequence",
}

# Standard Action Types
class ActionType:
    LOGIN_SUCCESS = "LOGIN_SUCCESS"
    LOGIN_FAILED = "LOGIN_FAILED"
    LOGOUT = "LOGOUT"
    USER_LOGIN = "LOGIN_SUCCESS"       # Backward compatibility alias
    USER_LOGOUT = "LOGOUT"             # Backward compatibility alias
    USER_REGISTER = "USER_REGISTER"
    USER_CREATED = "USER_CREATED"
    PATIENT_CREATED = "PATIENT_CREATED"
    PATIENT_UPDATED = "PATIENT_UPDATED"
    PATIENT_LOOKUP = "PATIENT_LOOKUP"
    PATIENT_RECORD_ACCESSED = "PATIENT_RECORD_ACCESSED"
    VCF_UPLOAD_STARTED = "VCF_UPLOAD_STARTED"
    VCF_UPLOAD_SUCCESS = "VCF_UPLOAD_SUCCESS"
    VCF_UPLOAD_FAILED = "VCF_UPLOAD_FAILED"
    FILE_VALIDATION_SUCCESS = "FILE_VALIDATION_SUCCESS"
    FILE_VALIDATION_FAILED = "FILE_VALIDATION_FAILED"
    ANALYSIS_STARTED = "ANALYSIS_STARTED"
    ANALYSIS_COMPLETED = "ANALYSIS_COMPLETED"
    ANALYSIS_FAILED = "ANALYSIS_FAILED"
    REPORT_GENERATED = "REPORT_GENERATED"
    REPORT_DOWNLOADED = "REPORT_DOWNLOADED"
    REPORT_ACCESSED = "REPORT_ACCESSED"
    CASE_OPENED = "CASE_OPENED"
    CASE_REVIEWED = "CASE_REVIEWED"
    VCF_FILE_DOWNLOADED = "VCF_FILE_DOWNLOADED"


def sanitize_metadata(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Recursively removes sensitive keys, secrets, raw DNA, and tokens from metadata."""
    if not data or not isinstance(data, dict):
        return {}

    cleaned: Dict[str, Any] = {}
    for k, v in data.items():
        key_lower = str(k).lower().strip()
        if any(s in key_lower for s in SENSITIVE_KEYS):
            continue

        if isinstance(v, dict):
            cleaned[k] = sanitize_metadata(v)
        elif isinstance(v, list):
            cleaned_list = []
            for item in v:
                if isinstance(item, dict):
                    cleaned_list.append(sanitize_metadata(item))
                elif isinstance(item, (str, int, float, bool)) or item is None:
                    # Truncate very long string values (e.g. if a base64 string leaked)
                    if isinstance(item, str) and len(item) > 500:
                        cleaned_list.append(item[:200] + "... [truncated]")
                    else:
                        cleaned_list.append(item)
            cleaned[k] = cleaned_list
        elif isinstance(v, str):
            if len(v) > 500:
                cleaned[k] = v[:200] + "... [truncated]"
            else:
                cleaned[k] = v
        elif isinstance(v, (int, float, bool)) or v is None:
            cleaned[k] = v
        else:
            cleaned[k] = str(v)

    return cleaned


def generate_activity_id() -> str:
    """Generates a collision-resistant unique activity ID."""
    ts_str = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    rand_suffix = uuid.uuid4().hex[:8].upper()
    return f"ACT-{ts_str}-{rand_suffix}"


def log_activity(
    action_type: str,
    status: str = "SUCCESS",
    user_id: Optional[int] = None,
    lab_id: Optional[int] = None,
    actor_email: Optional[str] = None,
    actor_name: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    patient_id: Optional[str] = None,
    case_id: Optional[str] = None,
    error_category: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    is_synthetic: bool = False,
    source_type: str = "operational",
    db: Optional[Session] = None,
) -> Optional[ActivityLog]:
    """Persists an event into activity_logs table reliably and safely.

    Parameters:
    - action_type: Event type constant (ActionType.*)
    - status: 'SUCCESS' or 'FAILURE' or 'STARTED'
    - user_id: Authenticated actor's user ID (from verified server-side JWT session)
    - lab_id: Authenticated actor's laboratory tenancy ID
    - actor_email: Actor's email address
    - actor_name: Actor's full name
    - entity_type: Category of target entity (e.g., 'PATIENT', 'VCF_CASE', 'REPORT', 'FILE')
    - entity_id: Identifier of target entity
    - patient_id: Target patient ID when relevant
    - case_id: Target case ID when relevant
    - error_category: Safe categorized error type for failures (e.g. 'VALIDATION_FAILED')
    - metadata: Structured event details (automatically sanitized of secrets)
    - idempotency_key: Key used to prevent duplicate entries on retry within 60 seconds
    - is_synthetic: Whether event is synthetic or test fixture data
    - source_type: Provenance category ('operational', 'test_fixture', 'system')
    - db: Optional active SQLAlchemy session.
    """
    cleaned_meta = sanitize_metadata(metadata)
    if idempotency_key:
        cleaned_meta["idempotency_key"] = idempotency_key

    close_session = False
    session = db

    # For failures or when no session provided, use dedicated session to ensure log is saved
    if session is None or status != "SUCCESS":
        session = SessionLocal()
        close_session = True

    try:
        now_utc = datetime.now(timezone.utc)

        # Retry deduplication check (if idempotency_key is provided or rapid duplicate within 2 seconds)
        if idempotency_key:
            cutoff = now_utc - timedelta(seconds=60)
            existing = (
                session.query(ActivityLog)
                .filter(
                    ActivityLog.action_type == action_type,
                    ActivityLog.created_at >= cutoff,
                )
                .all()
            )
            for entry in existing:
                if entry.metadata_json and f'"idempotency_key": "{idempotency_key}"' in entry.metadata_json:
                    logger.debug(f"Idempotent activity hit: returning existing log {entry.activity_id}")
                    return entry

        # Deduplicate rapid duplicate login / logout events (< 2 seconds) for the same user and action
        if action_type in (ActionType.LOGIN_SUCCESS, ActionType.LOGOUT, "USER_LOGIN", "USER_LOGOUT") and user_id:
            dedup_cutoff = now_utc - timedelta(seconds=2)
            existing_rapid = (
                session.query(ActivityLog)
                .filter(
                    ActivityLog.action_type.in_([action_type, "LOGIN_SUCCESS" if action_type == "USER_LOGIN" else action_type]),
                    ActivityLog.user_id == user_id,
                    ActivityLog.created_at >= dedup_cutoff,
                )
                .first()
            )
            if existing_rapid:
                logger.debug(f"Deduplicated rapid duplicate {action_type} for user_id={user_id}")
                return existing_rapid

        # Authoritative identity derivation: always derive actor from verified DB User record when user_id is provided
        if user_id:
            u_rec = session.query(User).filter(User.user_id == user_id).first()
            if u_rec:
                actor_email = u_rec.email
                actor_name = u_rec.full_name
                lab_id = u_rec.lab_id

        # Explicitly identify automated system processes without inventing human identity
        if not user_id and not actor_email and not actor_name:
            actor_name = "System Process"
            actor_email = "system@genomeai.internal"
            source_type = "system"

        # Explicitly tag seeded demo accounts and test fixture accounts as synthetic/test fixture
        KNOWN_DEMO_TEST_EMAILS = {
            "admin@genomeai.lab",
            "tech@genomeai.lab",
            "manager@genomeai.lab",
            "researcher.test@genomeai.lab",
            "inactive.test@genomeai.lab",
            "admin.act1@genomeai.lab",
            "tech.act1@genomeai.lab",
            "staff@isolated.lab",
            "director@metrodiag.org",
        }
        email_clean = (actor_email or "").strip().lower()
        if (
            email_clean in KNOWN_DEMO_TEST_EMAILS
            or email_clean.endswith(".test")
            or email_clean.endswith(".test@genomeai.lab")
            or email_clean.startswith("tech_17")
            or email_clean.startswith("admin_17")
            or "nonexistent_user" in email_clean
            or is_synthetic
        ):
            is_synthetic = True
            if source_type == "operational":
                source_type = "test_fixture"

        # Ensure login/logout events do NOT put numeric user ID or fake targets into target fields
        if action_type in (ActionType.LOGIN_SUCCESS, ActionType.LOGIN_FAILED, ActionType.LOGOUT, "USER_LOGIN", "USER_LOGOUT"):
            entity_type = None
            entity_id = None
            patient_id = None
            case_id = None

        meta_str = json.dumps(cleaned_meta) if cleaned_meta else None

        log_entry = ActivityLog(
            activity_id=generate_activity_id(),
            lab_id=lab_id,
            user_id=user_id,
            actor_email=actor_email,
            actor_name=actor_name,
            action_type=action_type,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            patient_id=str(patient_id) if patient_id is not None else None,
            case_id=str(case_id) if case_id is not None else None,
            status=status.upper(),
            error_category=error_category,
            metadata_json=meta_str,
            ip_address=ip_address,
            is_synthetic=is_synthetic,
            source_type=source_type,
            created_at=now_utc,
        )

        session.add(log_entry)

        session.commit()
        session.refresh(log_entry)
        return log_entry

    except Exception as exc:
        logger.error(f"Failed to record activity log ({action_type}): {exc}", exc_info=False)
        if close_session:
            session.rollback()
        return None
    finally:
        if close_session and session:
            session.close()


def query_activities(
    lab_id: Optional[int],
    caller_role: str,
    caller_user_id: int,
    search: Optional[str] = None,
    action_type: Optional[str] = None,
    status: Optional[str] = None,
    patient_id: Optional[str] = None,
    case_id: Optional[str] = None,
    user_id_filter: Optional[int] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    include_synthetic: bool = False,
    source_type: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
    db: Optional[Session] = None,
) -> Tuple[List[Dict[str, Any]], int]:
    """Retrieves paginated, authorized activity logs with comprehensive filtering.

    Role-based Authorization:
    - Administrator & Laboratory Manager: Can see all activity logs for their lab tenancy.
    - Other roles: Restricted to their own activity records.
    - Multi-tenant isolation: Never returns logs from another laboratory tenancy.
    """
    close_session = False
    session = db
    if session is None:
        session = SessionLocal()
        close_session = True

    try:
        query = session.query(ActivityLog)

        # Tenancy isolation
        if lab_id:
            query = query.filter(ActivityLog.lab_id == lab_id)

        # Role-based restriction
        is_admin_or_manager = caller_role in ("Administrator", "Laboratory Manager")
        if not is_admin_or_manager:
            query = query.filter(ActivityLog.user_id == caller_user_id)
        elif user_id_filter:
            # Admin filtering by a specific user in their lab
            query = query.filter(ActivityLog.user_id == user_id_filter)

        # Synthetic / Test-fixture provenance isolation
        if source_type and source_type.lower() != "all":
            query = query.filter(ActivityLog.source_type == source_type)
        elif not include_synthetic:
            query = query.filter(ActivityLog.is_synthetic == False)

        # Action type filter
        if action_type:
            if action_type == "LOGIN_EVENTS":
                query = query.filter(
                    or_(
                        ActivityLog.action_type.in_(["LOGIN_SUCCESS", "LOGIN_FAILED"]),
                        and_(ActivityLog.action_type == "USER_LOGIN", ActivityLog.status.in_(["SUCCESS", "FAILURE"])),
                    )
                )
            elif action_type in ("LOGIN_SUCCESS", "USER_LOGIN"):
                query = query.filter(
                    or_(
                        ActivityLog.action_type == "LOGIN_SUCCESS",
                        and_(ActivityLog.action_type == "USER_LOGIN", ActivityLog.status == "SUCCESS"),
                    )
                )
            elif action_type == "LOGIN_FAILED":
                query = query.filter(
                    or_(
                        ActivityLog.action_type == "LOGIN_FAILED",
                        and_(ActivityLog.action_type == "USER_LOGIN", ActivityLog.status == "FAILURE"),
                    )
                )
            elif action_type in ("LOGOUT", "USER_LOGOUT"):
                query = query.filter(
                    ActivityLog.action_type.in_(["LOGOUT", "USER_LOGOUT"])
                )
            else:
                query = query.filter(ActivityLog.action_type == action_type)

        # Status filter
        if status and status.upper() != "ALL":
            query = query.filter(ActivityLog.status == status.upper())

        # Patient ID filter
        if patient_id:
            query = query.filter(ActivityLog.patient_id == patient_id)

        # Case ID filter
        if case_id:
            query = query.filter(ActivityLog.case_id == case_id)

        # Date range filters
        if start_date:
            query = query.filter(ActivityLog.created_at >= start_date)
        if end_date:
            query = query.filter(ActivityLog.created_at <= end_date)

        # Text search across actor, action, patient, case, and entity
        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    ActivityLog.actor_name.ilike(term),
                    ActivityLog.actor_email.ilike(term),
                    ActivityLog.action_type.ilike(term),
                    ActivityLog.patient_id.ilike(term),
                    ActivityLog.case_id.ilike(term),
                    ActivityLog.entity_id.ilike(term),
                )
            )

        total = query.count()

        # Pagination & Ordering (strictly append-only, ordered newest first)
        limit = max(1, min(limit, 100))
        offset = max(0, (page - 1) * limit)
        logs = query.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc()).offset(offset).limit(limit).all()

        results = []
        for l in logs:
            meta = {}
            if l.metadata_json:
                try:
                    meta = json.loads(l.metadata_json)
                except Exception:
                    meta = {"raw": l.metadata_json}

            actor_name = l.actor_name
            actor_email = l.actor_email
            if not actor_name and l.user:
                actor_name = l.user.full_name
            if not actor_email and l.user:
                actor_email = l.user.email
            if not actor_name:
                actor_name = "System Process" if not l.user_id else f"User #{l.user_id}"

            # Ensure auth action types do not expose a user ID as target entity_id
            safe_entity_id = l.entity_id
            if l.action_type in ("LOGIN_SUCCESS", "LOGIN_FAILED", "LOGOUT", "USER_LOGIN", "USER_LOGOUT") or l.entity_type == "AUTH":
                safe_entity_id = None

            results.append({
                "activity_id": l.activity_id,
                "action_type": l.action_type,
                "status": l.status,
                "actor_name": actor_name,
                "actor_email": actor_email,
                "user_id": l.user_id,
                "lab_id": l.lab_id,
                "entity_type": None if safe_entity_id is None and l.entity_type == "AUTH" else l.entity_type,
                "entity_id": safe_entity_id,
                "patient_id": l.patient_id,
                "case_id": l.case_id,
                "error_category": l.error_category,
                "is_synthetic": getattr(l, "is_synthetic", False),
                "source_type": getattr(l, "source_type", "operational"),
                "metadata": meta,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            })

        return results, total

    finally:
        if close_session and session:
            session.close()


def get_activity_filters(
    lab_id: Optional[int],
    caller_role: str,
    caller_user_id: int,
    db: Optional[Session] = None,
) -> Dict[str, Any]:
    """Retrieves supported action types, statuses, and available lab users for filtering."""
    close_session = False
    session = db
    if session is None:
        session = SessionLocal()
        close_session = True

    try:
        action_types = [
            ActionType.LOGIN_SUCCESS,
            ActionType.LOGIN_FAILED,
            ActionType.LOGOUT,
            ActionType.USER_REGISTER,
            ActionType.PATIENT_CREATED,
            ActionType.PATIENT_UPDATED,
            ActionType.PATIENT_LOOKUP,
            ActionType.PATIENT_RECORD_ACCESSED,
            ActionType.VCF_UPLOAD_STARTED,
            ActionType.VCF_UPLOAD_SUCCESS,
            ActionType.VCF_UPLOAD_FAILED,
            ActionType.FILE_VALIDATION_SUCCESS,
            ActionType.FILE_VALIDATION_FAILED,
            ActionType.ANALYSIS_STARTED,
            ActionType.ANALYSIS_COMPLETED,
            ActionType.ANALYSIS_FAILED,
            ActionType.REPORT_GENERATED,
            ActionType.REPORT_DOWNLOADED,
            ActionType.CASE_OPENED,
            ActionType.CASE_REVIEWED,
            ActionType.VCF_FILE_DOWNLOADED,
        ]

        users_list = []
        is_admin_or_manager = caller_role in ("Administrator", "Laboratory Manager")
        if is_admin_or_manager and lab_id:
            lab_users = session.query(User).filter(User.lab_id == lab_id).all()
            for u in lab_users:
                users_list.append({
                    "user_id": u.user_id,
                    "full_name": u.full_name,
                    "email": u.email,
                    "role": u.role,
                })

        return {
            "action_types": action_types,
            "statuses": ["SUCCESS", "FAILURE", "STARTED"],
            "users": users_list,
            "can_filter_users": is_admin_or_manager,
        }
    finally:
        if close_session and session:
            session.close()

