"""Dedicated API Router for Mock Patient Database Operations.

Endpoints:
- GET /api/patients: Paginated, authorized list and search for patient records.
- GET /api/patients/{patient_id}: Retrieve full clinical profile, demographics, and timeline.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.api.routes import _get_current_user_from_header
from backend.database.connection import get_db
from backend.database.crud import (
    create_patient_record,
    generate_next_patient_id,
    get_patient_by_id,
    list_patients,
)
from backend.database.models import Patient
from backend.services.activity_logger import ActionType, log_activity

logger = logging.getLogger("genomeai.patient_routes")

router = APIRouter(prefix="/patients", tags=["Patient Database"])


def _resolve_caller(
    authorization: Optional[str] = None,
    genomeai_session: Optional[str] = None,
    db: Session = None,
) -> Dict[str, Any]:
    """Validates authorization header or session cookie and returns user & lab context."""
    user_info = _get_current_user_from_header(authorization=authorization, genomeai_session=genomeai_session, db=db)
    return {
        "user_id": user_info.get("user_id"),
        "lab_id": user_info.get("lab_id"),
        "email": user_info.get("email"),
        "full_name": user_info.get("full_name"),
        "role": user_info.get("role"),
    }


@router.get("/next-id", summary="Preview next available standardized Patient ID")
def get_next_patient_id_preview(
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Returns the next sequential Patient ID in format PAT-YYYY-NNNN for UI preview."""
    caller = _resolve_caller(authorization=authorization, genomeai_session=genomeai_session, db=db)
    next_id = generate_next_patient_id(db)
    return {
        "success": True,
        "next_patient_id": next_id,
        "format": "PAT-YYYY-NNNN",
    }


@router.get("", summary="List and search patient records")
def get_patients(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(20, ge=1, le=500, description="Items per page"),
    search: Optional[str] = Query(None, description="Search term for ID, name, indication"),
    indication: Optional[str] = Query(None, description="Filter by clinical indication"),
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Retrieves paginated patient records isolated to the caller's laboratory tenancy."""
    caller = _resolve_caller(authorization=authorization, genomeai_session=genomeai_session, db=db)
    lab_id = caller["lab_id"]

    patients, total = list_patients(
        lab_id=lab_id,
        page=page,
        limit=limit,
        search=search,
        indication=indication,
        db=db,
    )

    items = []
    for p in patients:
        items.append({
            "patient_id": p.patient_id,
            "full_name": p.full_name,
            "age": p.age,
            "dob": p.dob,
            "gender": p.gender,
            "clinical_indication": p.clinical_indication,
            "sample_id": p.sample_id,
            "accession_number": p.accession_number,
            "default_vcf_name": p.default_vcf_name,
            "is_demo": getattr(p, "is_demo", False),
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "case_count": len(p.cases) if p.cases else 0,
        })

    return {
        "success": True,
        "total": total,
        "page": page,
        "limit": limit,
        "patients": items,
    }

class CreatePatientRequest(BaseModel):
    patient_id: Optional[str] = Field(None, max_length=50, description="Optional. If omitted, generated automatically by backend as PAT-YYYY-NNNN")
    full_name: str = Field(..., min_length=2, max_length=200)
    dob: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = "Other"
    clinical_indication: Optional[str] = None
    symptoms: Optional[List[str]] = None
    family_history: Optional[Dict[str, Any]] = None
    sample_id: Optional[str] = None
    accession_number: Optional[str] = None
    default_vcf_name: Optional[str] = None


class UpdatePatientRequest(BaseModel):
    full_name: Optional[str] = None
    dob: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    clinical_indication: Optional[str] = None
    symptoms: Optional[List[str]] = None
    family_history: Optional[Dict[str, Any]] = None
    sample_id: Optional[str] = None
    accession_number: Optional[str] = None
    default_vcf_name: Optional[str] = None


@router.put("/{patient_id}", summary="Update an existing patient record")
@router.patch("/{patient_id}", summary="Update an existing patient record")
def update_patient(
    patient_id: str,
    req: UpdatePatientRequest,
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Updates demographic and clinical indication fields for an existing patient under caller's tenancy."""
    caller = _resolve_caller(authorization=authorization, genomeai_session=genomeai_session, db=db)
    if caller.get("role") == "Researcher":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"message": "Permission denied. Researchers have read-only clinical access."},
        )
    lab_id = caller["lab_id"]

    patient = get_patient_by_id(patient_id=patient_id, lab_id=lab_id, db=db)
    if not patient:
        log_activity(
            action_type=ActionType.PATIENT_UPDATED,
            status="FAILURE",
            user_id=caller.get("user_id"),
            lab_id=lab_id,
            actor_email=caller.get("email"),
            actor_name=caller.get("full_name"),
            entity_type="PATIENT",
            entity_id=patient_id,
            patient_id=patient_id,
            error_category="PATIENT_NOT_FOUND",
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient '{patient_id}' not found or inaccessible under your laboratory tenancy.",
        )

    updated_fields = []
    if req.full_name is not None:
        patient.full_name = req.full_name
        updated_fields.append("full_name")
    if req.dob is not None:
        patient.dob = req.dob
        updated_fields.append("dob")
    if req.age is not None:
        patient.age = req.age
        updated_fields.append("age")
    if req.gender is not None:
        patient.gender = req.gender
        updated_fields.append("gender")
    if req.clinical_indication is not None:
        patient.clinical_indication = req.clinical_indication
        updated_fields.append("clinical_indication")
    if req.symptoms is not None:
        patient.symptoms_json = json.dumps(req.symptoms)
        updated_fields.append("symptoms")
    if req.family_history is not None:
        patient.family_history_json = json.dumps(req.family_history)
        updated_fields.append("family_history")
    if req.sample_id is not None:
        patient.sample_id = req.sample_id
        updated_fields.append("sample_id")
    if req.accession_number is not None:
        patient.accession_number = req.accession_number
        updated_fields.append("accession_number")
    if req.default_vcf_name is not None:
        patient.default_vcf_name = req.default_vcf_name
        updated_fields.append("default_vcf_name")

    patient.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(patient)

    log_activity(
        action_type=ActionType.PATIENT_UPDATED,
        status="SUCCESS",
        user_id=caller.get("user_id"),
        lab_id=lab_id,
        actor_email=caller.get("email"),
        actor_name=caller.get("full_name"),
        entity_type="PATIENT",
        entity_id=patient.patient_id,
        patient_id=patient.patient_id,
        metadata={"updated_fields": updated_fields},
        db=db,
    )

    return {
        "success": True,
        "patient": {
            "patient_id": patient.patient_id,
            "full_name": patient.full_name,
            "updated_fields": updated_fields,
            "updated_at": patient.updated_at.isoformat() if patient.updated_at else None,
        },
    }


@router.delete("/{patient_id}", summary="Delete a patient record (Admin/Doctor only)")
def delete_patient(
    patient_id: str,
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Deletes a patient record (Prohibited for Researcher role)."""
    caller = _resolve_caller(authorization=authorization, genomeai_session=genomeai_session, db=db)
    if caller.get("role") == "Researcher":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"message": "Permission denied. Researchers have read-only clinical access."},
        )
    if caller.get("role") not in {"Administrator", "Doctor", "Laboratory Manager"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"message": "Permission denied. Only clinical staff and administrators can delete patient records."},
        )

    lab_id = caller["lab_id"]
    patient = get_patient_by_id(patient_id=patient_id, lab_id=lab_id, db=db)
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient '{patient_id}' not found.",
        )

    db.delete(patient)
    db.commit()
    return {"success": True, "message": f"Patient '{patient_id}' deleted successfully."}


@router.post("", summary="Create a new patient in the central database", status_code=status.HTTP_201_CREATED)
def create_patient(
    req: CreatePatientRequest,
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Creates a new patient record directly in the central database under the caller's tenancy."""
    caller = _resolve_caller(authorization=authorization, genomeai_session=genomeai_session, db=db)
    if caller.get("role") == "Researcher":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"message": "Permission denied. Researchers have read-only access and cannot register new patients."},
        )
    lab_id = caller["lab_id"]

    try:
        new_patient = create_patient_record(
            patient_data=req.model_dump(),
            lab_id=lab_id,
            db=db,
        )

        log_activity(
            action_type=ActionType.PATIENT_CREATED,
            status="SUCCESS",
            user_id=caller.get("user_id"),
            lab_id=lab_id,
            actor_email=caller.get("email"),
            actor_name=caller.get("full_name"),
            entity_type="PATIENT",
            entity_id=new_patient.patient_id,
            patient_id=new_patient.patient_id,
            metadata={
                "full_name": new_patient.full_name,
                "gender": new_patient.gender,
                "age": new_patient.age,
                "clinical_indication": new_patient.clinical_indication,
            },
            db=db,
        )

        return {
            "success": True,
            "patient": {
                "patient_id": new_patient.patient_id,
                "full_name": new_patient.full_name,
                "dob": new_patient.dob,
                "gender": new_patient.gender,
                "clinical_indication": new_patient.clinical_indication,
                "created_at": new_patient.created_at.isoformat() if new_patient.created_at else None,
            },
        }
    except ValueError as val_err:
        log_activity(
            action_type=ActionType.PATIENT_CREATED,
            status="FAILURE",
            user_id=caller.get("user_id"),
            lab_id=lab_id,
            actor_email=caller.get("email"),
            actor_name=caller.get("full_name"),
            entity_type="PATIENT",
            entity_id=req.patient_id,
            patient_id=req.patient_id,
            error_category="VALIDATION_OR_DUPLICATE_ERROR",
            metadata={"error": str(val_err)},
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))
    except Exception as exc:
        log_activity(
            action_type=ActionType.PATIENT_CREATED,
            status="FAILURE",
            user_id=caller.get("user_id"),
            lab_id=lab_id,
            actor_email=caller.get("email"),
            actor_name=caller.get("full_name"),
            entity_type="PATIENT",
            entity_id=req.patient_id,
            patient_id=req.patient_id,
            error_category="PATIENT_CREATION_FAILED",
            metadata={"error": str(exc)},
        )
        logger.error(f"Failed to create patient: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error while creating patient: {exc}",
        )


@router.get("/{patient_id}", summary="Retrieve detailed patient profile with related cases and files")
def get_patient(
    patient_id: str,
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Retrieves full details for a single patient by ID, including related cases, uploaded files, and variants."""
    caller = _resolve_caller(authorization=authorization, genomeai_session=genomeai_session, db=db)
    lab_id = caller["lab_id"]

    patient = get_patient_by_id(patient_id=patient_id, lab_id=lab_id, db=db)
    if not patient:
        log_activity(
            action_type=ActionType.PATIENT_LOOKUP,
            status="FAILURE",
            user_id=caller.get("user_id"),
            lab_id=lab_id,
            actor_email=caller.get("email"),
            actor_name=caller.get("full_name"),
            entity_type="PATIENT",
            entity_id=patient_id,
            patient_id=patient_id,
            error_category="PATIENT_NOT_FOUND",
            metadata={"outcome": "NOT_FOUND"},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient '{patient_id}' not found or inaccessible under your laboratory credentials.",
        )

    # Log successful patient lookup recording outcome without duplicating patient details
    log_activity(
        action_type=ActionType.PATIENT_LOOKUP,
        status="SUCCESS",
        user_id=caller.get("user_id"),
        lab_id=lab_id,
        actor_email=caller.get("email"),
        actor_name=caller.get("full_name"),
        entity_type="PATIENT",
        entity_id=patient.patient_id,
        patient_id=patient.patient_id,
        metadata={"outcome": "FOUND"},
        db=db,
    )

    # Safely deserialize JSON fields
    symptoms = []
    if patient.symptoms_json:
        try:
            symptoms = json.loads(patient.symptoms_json)
        except Exception:
            symptoms = [patient.symptoms_json]

    family_history = {}
    if patient.family_history_json:
        try:
            family_history = json.loads(patient.family_history_json)
        except Exception:
            family_history = {"notes": patient.family_history_json}

    timeline = []
    if patient.timeline_json:
        try:
            timeline = json.loads(patient.timeline_json)
        except Exception:
            timeline = []

    # Map relational cases
    cases_list = [
        {
            "case_id": c.case_id,
            "analysis_status": c.analysis_status,
            "reference_assembly": c.reference_assembly,
            "validation_status": c.validation_status,
            "total_variants": c.total_variants,
            "vcf_filename": c.vcf_filename,
            "file_storage_path": c.file_storage_path,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c in (patient.cases or [])
    ]

    # Map relational uploaded files
    files_list = [
        {
            "file_id": f.file_id,
            "case_id": f.case_id,
            "original_filename": f.original_filename,
            "file_storage_path": f.file_storage_path,
            "file_size_bytes": f.file_size_bytes,
            "file_format": f.file_format,
            "file_hash_sha256": f.file_hash_sha256,
            "validation_status": f.validation_status,
            "created_at": f.created_at.isoformat() if f.created_at else None,
        }
        for f in (patient.files or [])
    ]

    # Map relational variants / analysis results
    variants_list = [
        {
            "id": v.id,
            "case_id": v.case_id,
            "gene": v.gene,
            "variant_name": v.variant_name,
            "chromosome": v.chromosome,
            "position": v.position,
            "ref": v.ref,
            "alt": v.alt,
            "consequence": v.consequence,
            "zygosity": v.zygosity,
            "clinical_significance": v.clinical_significance,
            "priority_tier": v.priority_tier,
            "clinvar_id": v.clinvar_id,
        }
        for v in (patient.variants or [])
    ]

    return {
        "success": True,
        "patient": {
            "patient_id": patient.patient_id,
            "full_name": patient.full_name,
            "age": patient.age,
            "dob": patient.dob,
            "gender": patient.gender,
            "clinical_indication": patient.clinical_indication,
            "symptoms": symptoms,
            "family_history": family_history,
            "timeline": timeline,
            "sample_id": patient.sample_id,
            "accession_number": patient.accession_number,
            "default_vcf_name": patient.default_vcf_name,
            "is_demo": getattr(patient, "is_demo", False),
            "created_at": patient.created_at.isoformat() if patient.created_at else None,
            "case_count": len(patient.cases) if patient.cases else 0,
            "cases": cases_list,
            "uploaded_files": files_list,
            "analysis_results": variants_list,
        },
    }
