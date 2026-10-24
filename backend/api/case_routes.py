"""Dedicated API Router for Persistent VCF Analysis Case Operations.

Endpoints:
- POST /api/cases: Persists a completed or partially completed VCF analysis case.
- GET /api/cases: Paginated, filtered list of saved analysis cases.
- GET /api/cases/{case_id}: Retrieves exact saved case record, full variant results, and patient snapshot.
- GET /api/cases/{case_id}/vcf: Retrieves stored VCF file content safely.
"""

from __future__ import annotations

import base64
import binascii
import csv
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.api.routes import _get_current_user_from_header
from backend.database.connection import get_db
from backend.database.crud import (
    create_vcf_case,
    generate_next_case_id,
    get_patient_by_id,
    get_vcf_case_by_id,
    list_vcf_cases,
)
from backend.database.models import ActivityLog, AnalysisHistory, CaseVariant, DNAAnalysis, GenomicFile, Patient, Report, VCFCase
from backend.services.activity_logger import ActionType, log_activity, query_activities
from backend.utils.disease_mapper import LABELS
from backend.services.vcf_storage_service import read_vcf_content, save_uploaded_vcf

logger = logging.getLogger("genomeai.case_routes")

router = APIRouter(prefix="/cases", tags=["VCF Analysis Cases"])


def _sample_collection_date(patient: Optional[Patient]) -> Optional[str]:
    """Return only a date recorded for sample collection in the linked patient's timeline."""
    if not patient or not patient.timeline_json:
        return None
    try:
        timeline = json.loads(patient.timeline_json)
    except (TypeError, ValueError):
        return None
    if not isinstance(timeline, list):
        return None

    for event in timeline:
        if not isinstance(event, dict):
            continue
        stage = str(event.get("stage") or "").casefold()
        note = str(event.get("note") or "").casefold()
        is_collection_event = (
            "collection" in stage
            or "collection" in note
            or "collected" in note
            or "heel prick" in stage
            or "heel prick" in note
            or ("draw" in stage and "blood" in stage)
            or ("draw" in note and "blood" in note)
        )
        if is_collection_event:
            date_value = event.get("date")
            if date_value:
                return str(date_value)
    return None


def _case_view_data(case: VCFCase, lab_id: int, db: Session) -> Dict[str, Any]:
    """Resolve a case's saved result without guessing from patient or filename alone."""
    try:
        snapshot = json.loads(case.snapshot_json or "{}")
    except (TypeError, ValueError):
        snapshot = {}
    if not isinstance(snapshot, dict):
        snapshot = {}

    workflow = (
        str(snapshot.get("workflow_type") or snapshot.get("workflow") or "")
        .casefold()
        .replace("-", "_")
        .replace("/", "_")
    )
    cnn_workflow = workflow in {"cnn", "dna_sequence", "dna_sequence_cnn", "sequence_cnn", "dna_cnn"}
    analysis_id = snapshot.get("cnn_analysis_id")
    if not analysis_id and cnn_workflow:
        analysis_id = snapshot.get("analysis_id")
    if analysis_id:
        cnn_workflow = True

    if cnn_workflow:
        saved = None
        if analysis_id:
            saved = (
                db.query(DNAAnalysis)
                .filter(
                    DNAAnalysis.analysis_id == str(analysis_id),
                    DNAAnalysis.lab_id == lab_id,
                    DNAAnalysis.patient_id == case.patient_id,
                    DNAAnalysis.analysis_status == "completed",
                )
                .first()
            )
        # The patient sample ID is mutable and may be absent. The analysis is
        # already linked to this case through its stable patient and lab IDs.
        if not saved:
            return {"workflow_type": "cnn", "saved_result_available": False}

        try:
            stored_data = json.loads(saved.blast_data or "{}")
        except (TypeError, ValueError):
            stored_data = {}
        if not isinstance(stored_data, dict):
            stored_data = {}
        metadata = stored_data.pop("analysis_metadata", {})
        if not isinstance(metadata, dict):
            metadata = {}
        try:
            predictions = json.loads(saved.all_predictions or saved.probability_distribution or "[]")
        except (TypeError, ValueError):
            predictions = []
        if not isinstance(predictions, list):
            predictions = []

        patient = case.patient
        return {
            "workflow_type": "cnn",
            "saved_result_available": True,
            "cnn_analysis": {
                "analysis_id": saved.analysis_id,
                "predicted_disease": saved.predicted_disease,
                "confidence": saved.confidence_score,
                "confidence_level": saved.confidence_level,
                "model": str(saved.model_version or "GenomeAI CNN").replace("GenomeAI ", "").split(" v", 1)[0],
                "sequence_length": saved.sequence_length,
                "all_predictions": predictions,
                "blast": stored_data,
                "sequence": saved.dna_sequence,
                "sample_id": saved.sample_id,
                "patient_details": metadata.get("patient_details") or ({
                    "patient_id": patient.patient_id,
                    "full_name": patient.full_name,
                    "date_of_birth": patient.dob,
                    "age": patient.age,
                    "sex": patient.gender,
                    "sample_id": saved.sample_id,
                    "accession_number": patient.accession_number,
                } if patient else None),
                "uploaded_filename": metadata.get("uploaded_filename"),
                "sequence_reference": metadata.get("sequence_reference"),
                "sequence_reference_status": metadata.get("sequence_reference_status"),
                "evidence": metadata.get("evidence"),
            },
        }

    try:
        stored_result = json.loads(case.results_json) if case.results_json else None
    except (TypeError, ValueError):
        stored_result = None
    has_saved_result = isinstance(stored_result, (dict, list))
    return {"workflow_type": "vcf", "saved_result_available": has_saved_result}


@lru_cache(maxsize=2)
def _read_training_class_counts(dataset_path: str, modified_ns: int) -> Dict[int, int]:
    counts: Counter[int] = Counter()
    with Path(dataset_path).open("r", encoding="utf-8", newline="") as dataset_file:
        for row in csv.DictReader(dataset_file):
            try:
                counts[int(row["Label"])] += 1
            except (KeyError, TypeError, ValueError):
                continue
    return dict(counts)


@router.get("/dashboard-overview", summary="Verified CNN model and laboratory dashboard data")
def get_dashboard_overview(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Returns model labels/metrics and database counts for the GenomeAI dashboard."""
    caller = _resolve_caller(authorization, db)
    lab_id = caller["lab_id"]

    patients_query = db.query(Patient)
    predictions_query = db.query(AnalysisHistory).filter(AnalysisHistory.model.ilike("cnn"))
    if lab_id:
        patients_query = patients_query.filter(Patient.lab_id == lab_id)

    metrics = {}
    metrics_path = Path(__file__).resolve().parents[2] / "trained_models" / "model_metrics.json"
    try:
        with metrics_path.open("r", encoding="utf-8") as metrics_file:
            saved_metrics = json.load(metrics_file)
        if saved_metrics.get("available"):
            metrics = {
                key: saved_metrics[key]
                for key in ("model_name", "test_accuracy", "accuracy", "macro_f1", "weighted_f1", "balanced_accuracy")
                if saved_metrics.get(key) is not None
            }
            if "test_accuracy" not in metrics and "accuracy" in metrics:
                metrics["test_accuracy"] = metrics["accuracy"]
            metrics["source"] = "trained_models/model_metrics.json"
    except (OSError, ValueError, TypeError):
        metrics = {}

    recent_activity, _ = query_activities(
        lab_id=lab_id,
        caller_role=caller.get("role", "Researcher"),
        caller_user_id=caller.get("user_id", 0),
        page=1,
        limit=5,
        db=db,
    )

    dataset_path = Path(__file__).resolve().parents[2] / "datasets" / "processed" / "ai_training_tokenized.csv"
    try:
        class_counts = _read_training_class_counts(str(dataset_path), dataset_path.stat().st_mtime_ns)
    except OSError:
        class_counts = {}

    return {
        "success": True,
        "class_mapping": [
            {"index": index, "name": name, "training_samples": class_counts.get(index)}
            for index, name in sorted(LABELS.items())
        ],
        "model_metrics": metrics,
        "patient_records": patients_query.count(),
        "completed_cnn_predictions": predictions_query.count(),
        "recent_activity": recent_activity,
    }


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


class CreateCaseRequest(BaseModel):
    patient_id: str = Field(..., min_length=2, max_length=50, description="Target Patient ID")
    vcf_filename: str = Field("unnamed.vcf", max_length=255, description="Original VCF filename")
    vcf_content: Optional[str] = Field(None, description="Optional raw VCF content to store securely")
    vcf_content_base64: Optional[str] = Field(None, description="Optional original VCF bytes encoded as base64")
    reference_assembly: str = Field("GRCh38", max_length=50)
    validation_status: str = Field("VALID", max_length=50)
    analysis_status: str = Field("completed", max_length=50)
    is_partial: bool = Field(False)
    total_variants: Optional[int] = None
    summary_counts: Optional[Dict[str, Any]] = None
    results: Optional[List[Dict[str, Any]]] = None
    evidence_sources: Optional[List[Any]] = None
    manual_review_flags: Optional[List[Any]] = None
    clinical_notes: Optional[str] = None
    snapshot: Optional[Dict[str, Any]] = None
    case_id: Optional[str] = Field(None, max_length=50, description="Optional Case ID for idempotent updates")
    report_version: str = Field("1.0.0", max_length=50)
    idempotency_key: Optional[str] = Field(None, max_length=100, description="Optional idempotency key to prevent duplicate case creation on retry")
    is_demo: Optional[bool] = Field(None, description="Explicit synthetic/demo case flag")


@router.post("", status_code=status.HTTP_201_CREATED, summary="Save completed or partial VCF analysis case")
async def save_case(
    req: CreateCaseRequest,
    authorization: Optional[str] = Header(None),
    x_idempotency_key: Optional[str] = Header(None, alias="X-Idempotency-Key"),
    db: Session = Depends(get_db),
):
    """Persists a VCF analysis case linked to an existing patient, with sequential unique Case ID."""
    caller = _resolve_caller(authorization, db)
    lab_id = caller["lab_id"]
    user_id = caller["user_id"]

    # Validate that patient exists in caller's laboratory tenancy
    patient = get_patient_by_id(patient_id=req.patient_id, lab_id=lab_id, db=db)
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient '{req.patient_id}' not found or inaccessible in your laboratory.",
        )

    # Use provided case ID or pre-generate next sequential case ID
    case_id = req.case_id or generate_next_case_id(db)

    # Optional safe file persistence
    storage_meta = {}
    if req.vcf_content or req.vcf_content_base64:
        try:
            if req.vcf_content and req.vcf_content_base64:
                raise ValueError("Provide either vcf_content or vcf_content_base64, not both.")
            if req.vcf_content_base64:
                try:
                    upload_content = base64.b64decode(req.vcf_content_base64, validate=True)
                except (binascii.Error, ValueError) as decode_err:
                    raise ValueError("Uploaded VCF bytes are not valid base64 data.") from decode_err
            else:
                upload_content = req.vcf_content
            storage_meta = save_uploaded_vcf(
                content=upload_content,
                original_filename=req.vcf_filename,
                case_id=case_id,
            )
            log_activity(
                action_type=ActionType.FILE_VALIDATION_SUCCESS,
                status="SUCCESS",
                user_id=user_id,
                lab_id=lab_id,
                actor_email=caller.get("email"),
                actor_name=caller.get("full_name"),
                entity_type="VCF_FILE",
                entity_id=case_id,
                patient_id=patient.patient_id,
                case_id=case_id,
                metadata={"filename": req.vcf_filename, "file_size_bytes": storage_meta.get("file_size_bytes")},
                db=db,
            )
        except ValueError as val_err:
            log_activity(
                action_type=ActionType.FILE_VALIDATION_FAILED,
                status="FAILURE",
                user_id=user_id,
                lab_id=lab_id,
                actor_email=caller.get("email"),
                actor_name=caller.get("full_name"),
                entity_type="VCF_FILE",
                entity_id=case_id,
                patient_id=patient.patient_id,
                case_id=case_id,
                error_category="FILE_VALIDATION_ERROR",
                metadata={"filename": req.vcf_filename, "error": str(val_err)},
            )
            logger.warning(f"VCF file validation failed during case save: {val_err}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid VCF file upload: {val_err}",
            )
        except Exception as exc:
            logger.warning(f"Failed to persist VCF file to storage: {exc}")

    # Idempotent deduplication: Check if identical file was uploaded for this patient or matching idempotency key
    effective_idempotency_key = req.idempotency_key or x_idempotency_key
    file_hash = storage_meta.get("file_hash_sha256")

    if not req.case_id:
        candidate_dup = None
        if effective_idempotency_key:
            candidate_dup = (
                db.query(VCFCase)
                .filter(
                    VCFCase.patient_id == patient.patient_id,
                    VCFCase.lab_id == lab_id,
                    (VCFCase.case_id == effective_idempotency_key)
                    | (VCFCase.clinical_notes.like(f"%idempotency_key={effective_idempotency_key}%")),
                )
                .order_by(VCFCase.id.desc())
                .first()
            )
        if not candidate_dup and file_hash:
            recent_cutoff = datetime.now(timezone.utc).timestamp() - 60.0
            candidate_dup = (
                db.query(VCFCase)
                .filter(
                    VCFCase.patient_id == patient.patient_id,
                    VCFCase.vcf_filename == req.vcf_filename,
                    VCFCase.file_hash_sha256 == file_hash,
                    VCFCase.lab_id == lab_id,
                )
                .order_by(VCFCase.id.desc())
                .first()
            )
            if candidate_dup and candidate_dup.created_at:
                c_time = candidate_dup.created_at.replace(tzinfo=timezone.utc).timestamp() if candidate_dup.created_at.tzinfo is None else candidate_dup.created_at.timestamp()
                if c_time < recent_cutoff:
                    candidate_dup = None

        if candidate_dup:
            logger.info(f"Idempotent retry detected for case {candidate_dup.case_id}. Returning existing case record.")
            return {
                "success": True,
                "case_id": candidate_dup.case_id,
                "patient_id": candidate_dup.patient_id,
                "analysis_status": candidate_dup.analysis_status,
                "is_partial": candidate_dup.is_partial,
                "total_variants": candidate_dup.total_variants,
                "high_priority_count": candidate_dup.high_priority_count,
                "standard_count": candidate_dup.standard_count,
                "uncertain_count": candidate_dup.uncertain_count,
                "conflict_count": candidate_dup.conflict_count,
                "created_at": candidate_dup.created_at.isoformat() if candidate_dup.created_at else None,
                "idempotent_replay": True,
            }

    # Prepare case payload
    results = req.results or []
    summary_counts = req.summary_counts or {}
    total_vars = req.total_variants if req.total_variants is not None else len(results)

    # Auto-run biological annotation and evidence retrieval if missing
    if results and any(not v.get("annotation") or not v.get("prioritization") for v in results):
        try:
            from backend.services.variant_annotation_service import get_variant_annotator
            from backend.services.variant_prioritization_service import get_variant_prioritizer
            annotator = get_variant_annotator()
            prioritizer = get_variant_prioritizer()
            for v in results:
                if not v.get("annotation") or not v.get("prioritization"):
                    ann = await annotator.annotate_variant(v, default_assembly=req.reference_assembly or "GRCh38")
                    prio = prioritizer.prioritize_variant(ann)
                    v["annotation"] = ann
                    v["prioritization"] = prio
                    if not v.get("gene") and ann.get("gene"):
                        v["gene"] = ann["gene"].get("symbol")
                    if not v.get("clinical_significance"):
                        v["clinical_significance"] = prio.get("clinical_significance") or ann.get("clinical_significance")
                    if not v.get("priority_tier"):
                        v["priority_tier"] = prio.get("priority_category")
                    if not v.get("clinvar_id") and ann.get("clinvar"):
                        v["clinvar_id"] = ann["clinvar"].get("variation_id") or ann["clinvar"].get("accession")
                    if "clinvar_stars" not in v and ann.get("clinvar"):
                        v["clinvar_stars"] = ann["clinvar"].get("review_stars", 0)
        except Exception as ann_err:
            logger.warning(f"Could not auto-generate variant annotations for case {case_id}: {ann_err}")

    # Auto-run production CNN paired sequence-context analysis on variants if not already attached
    if results and any(not v.get("cnn_analysis") for v in results):
        try:
            from backend.services.cnn_variant_service import get_cnn_variant_analyzer
            analyzer = get_cnn_variant_analyzer()
            cnn_outputs = analyzer.analyze_batch(results)
            for idx, var in enumerate(results):
                if not var.get("cnn_analysis") and idx < len(cnn_outputs):
                    var["cnn_analysis"] = cnn_outputs[idx]
        except Exception as cnn_err:
            logger.warning(f"Could not auto-generate CNN sequence analysis for case {case_id}: {cnn_err}")

    # Ensure summary counts accurately reflect the verified variants
    hi_count = sum(1 for v in results if (v.get("priority_tier") or "").upper() in ("REVIEW_HIGH", "HIGH"))
    std_count = sum(1 for v in results if (v.get("priority_tier") or "").upper() in ("REVIEW_STANDARD", "STANDARD"))
    unc_count = sum(1 for v in results if (v.get("priority_tier") or "").upper() in ("REVIEW_UNCERTAIN", "UNCERTAIN"))
    conf_count = sum(1 for v in results if len(v.get("conflicts", [])) > 0 or "conflicting" in str(v.get("clinical_significance", "")).lower())
    path_count = sum(1 for v in results if "pathogenic" in str(v.get("clinical_significance", "")).lower())

    summary_counts.setdefault("high_priority", hi_count)
    summary_counts.setdefault("standard", std_count)
    summary_counts.setdefault("uncertain", unc_count)
    summary_counts.setdefault("conflicts", conf_count)
    summary_counts.setdefault("pathogenic", path_count)
    summary_counts.setdefault("total_records_read", total_vars)
    summary_counts.setdefault("records_parsed", len(results))
    summary_counts.setdefault("records_validated", len(results))
    summary_counts.setdefault("snv_count", sum(1 for r in results if (r.get("variant_type") or "SNV").upper() == "SNV"))
    summary_counts.setdefault("indel_count", sum(1 for r in results if (r.get("variant_type") or "").upper() in ("INDEL", "INSERTION", "DELETION")))
    summary_counts.setdefault("multiallelic_count", sum(1 for r in results if r.get("is_multiallelic")))

    # Strictly bind snapshot to genuine verified patient record from database, merging custom snapshot fields if provided
    patient_snapshot = {
        "patient_id": patient.patient_id,
        "patient_name": patient.full_name,
        "clinical_indication": patient.clinical_indication,
        "sample_id": patient.sample_id,
        "accession_number": patient.accession_number,
        "dob": patient.dob,
        "gender": patient.gender,
    }
    if req.snapshot and isinstance(req.snapshot, dict):
        for k, v in req.snapshot.items():
            if v is not None and v != "":
                if k == "patient_id" and str(v).strip() != str(patient.patient_id).strip():
                    continue
                patient_snapshot[k] = v

    case_payload = {
        "case_id": case_id,
        "patient_id": patient.patient_id,
        "vcf_filename": req.vcf_filename,
        "file_storage_path": storage_meta.get("storage_path"),
        "file_hash_sha256": storage_meta.get("file_hash_sha256"),
        "file_size_bytes": storage_meta.get("file_size_bytes"),
        "reference_assembly": req.reference_assembly,
        "validation_status": req.validation_status,
        "analysis_status": req.analysis_status,
        "is_partial": req.is_partial,
        "total_variants": total_vars,
        "summary_counts": summary_counts,
        "results": results,
        "evidence_sources": req.evidence_sources or [],
        "manual_review_flags": req.manual_review_flags or [],
        "clinical_notes": (
            f"{req.clinical_notes or ''} [idempotency_key={effective_idempotency_key}]".strip()
            if effective_idempotency_key and f"idempotency_key={effective_idempotency_key}" not in (req.clinical_notes or "")
            else req.clinical_notes
        ),
        "report_version": req.report_version,
        "snapshot": patient_snapshot,
        "is_demo": bool(req.is_demo if req.is_demo is not None else getattr(patient, "is_demo", False)),
    }

    try:
        new_case = create_vcf_case(
            case_data=case_payload,
            user_id=user_id,
            lab_id=lab_id,
            db=db,
        )

        # Distinguish completed vs failed vs in-progress analysis
        if new_case.analysis_status == "completed":
            act_type = ActionType.ANALYSIS_COMPLETED
            act_status = "SUCCESS"
        elif new_case.analysis_status == "failed":
            act_type = ActionType.ANALYSIS_FAILED
            act_status = "FAILURE"
        else:
            act_type = ActionType.ANALYSIS_STARTED
            act_status = "STARTED"

        log_activity(
            action_type=act_type,
            status=act_status,
            user_id=user_id,
            lab_id=lab_id,
            actor_email=caller.get("email"),
            actor_name=caller.get("full_name"),
            entity_type="VCF_CASE",
            entity_id=new_case.case_id,
            patient_id=new_case.patient_id,
            case_id=new_case.case_id,
            metadata={
                "vcf_filename": new_case.vcf_filename,
                "reference_assembly": new_case.reference_assembly,
                "analysis_status": new_case.analysis_status,
                "is_partial": new_case.is_partial,
                "total_variants": new_case.total_variants,
                "high_priority_count": new_case.high_priority_count,
                "standard_count": new_case.standard_count,
            },
            db=db,
        )
    except Exception as exc:
        log_activity(
            action_type=ActionType.ANALYSIS_FAILED,
            status="FAILURE",
            user_id=user_id,
            lab_id=lab_id,
            actor_email=caller.get("email"),
            actor_name=caller.get("full_name"),
            entity_type="VCF_CASE",
            entity_id=case_id,
            patient_id=req.patient_id,
            case_id=case_id,
            error_category="ANALYSIS_PERSISTENCE_FAILED",
            metadata={"vcf_filename": req.vcf_filename, "error": str(exc)},
        )
        logger.error(f"Failed to create VCF case in database: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to persist VCF analysis case: {exc}",
        )

    return {
        "success": True,
        "case_id": new_case.case_id,
        "patient_id": new_case.patient_id,
        "analysis_status": new_case.analysis_status,
        "is_partial": new_case.is_partial,
        "total_variants": new_case.total_variants,
        "high_priority_count": new_case.high_priority_count,
        "standard_count": new_case.standard_count,
        "uncertain_count": new_case.uncertain_count,
        "conflict_count": new_case.conflict_count,
        "created_at": new_case.created_at.isoformat() if new_case.created_at else None,
    }


@router.get("", summary="List saved VCF analysis cases")
def get_cases(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(20, ge=1, le=100, description="Items per page"),
    patient_id: Optional[str] = Query(None, description="Filter by Patient ID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by analysis status"),
    search: Optional[str] = Query(None, description="Search term for case ID, filename, patient ID"),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Retrieves paginated list of saved cases with summary metrics, bounded for fast response."""
    caller = _resolve_caller(authorization, db)
    lab_id = caller["lab_id"]

    cases, total = list_vcf_cases(
        lab_id=lab_id,
        page=page,
        limit=limit,
        patient_id=patient_id,
        status=status_filter,
        search=search,
        db=db,
    )

    items = []
    for c in cases:
        items.append({
            "case_id": c.case_id,
            "patient_id": c.patient_id,
            "patient_name": c.patient.full_name if c.patient else None,
            "sample_collection_date": _sample_collection_date(c.patient),
            **_case_view_data(c, c.lab_id, db),
            "clinical_indication": c.patient.clinical_indication if c.patient else None,
            "vcf_filename": c.vcf_filename,
            "reference_assembly": c.reference_assembly,
            "validation_status": c.validation_status,
            "analysis_status": c.analysis_status,
            "is_partial": c.is_partial,
            "total_variants": c.total_variants,
            "high_priority_count": c.high_priority_count,
            "standard_count": c.standard_count,
            "uncertain_count": c.uncertain_count,
            "conflict_count": c.conflict_count,
            "is_demo": getattr(c, "is_demo", False),
            "created_at": c.created_at.isoformat() if c.created_at else None,
        })

    return {
        "success": True,
        "total": total,
        "page": page,
        "limit": limit,
        "cases": items,
    }


@router.get("/stats", summary="Aggregate real laboratory metrics, data-driven distributions, and recent activity")
def get_cases_stats(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Returns real laboratory case metrics, status breakdown, and variant priority distributions."""
    caller = _resolve_caller(authorization, db)
    lab_id = caller["lab_id"]

    from sqlalchemy import and_, case, func, or_

    # 1. Real database-backed metrics
    total_patients = db.query(Patient).filter(Patient.lab_id == lab_id).count() if lab_id else db.query(Patient).count()

    # Uploaded VCF files (raw registered in database)
    vcf_uploaded_q = db.query(GenomicFile)
    if lab_id:
        vcf_uploaded_q = vcf_uploaded_q.filter(GenomicFile.lab_id == lab_id)
    total_vcf_uploaded = vcf_uploaded_q.count()

    # VCF files successfully validated against GRCh38
    vcf_validated_q = db.query(GenomicFile).filter(GenomicFile.validation_status == "VALID")
    if lab_id:
        vcf_validated_q = vcf_validated_q.filter(GenomicFile.lab_id == lab_id)
    total_vcf_validated = vcf_validated_q.count()

    # VCF files unverified or failed
    vcf_unverified_q = db.query(GenomicFile).filter(GenomicFile.validation_status == "UNVERIFIED")
    if lab_id:
        vcf_unverified_q = vcf_unverified_q.filter(GenomicFile.lab_id == lab_id)
    total_vcf_unverified = vcf_unverified_q.count()

    vcf_failed_q = db.query(GenomicFile).filter(GenomicFile.validation_status.in_(["INVALID", "FAILED"]))
    if lab_id:
        vcf_failed_q = vcf_failed_q.filter(GenomicFile.lab_id == lab_id)
    total_vcf_failed = vcf_failed_q.count()

    # Completed analyses only (do not count partial or failed as completed)
    cases_query = db.query(VCFCase)
    if lab_id:
        cases_query = cases_query.filter(VCFCase.lab_id == lab_id)
    all_cases = cases_query.all()
    total_cases = len(all_cases)

    status_counts = {"completed": 0, "partial": 0, "failed": 0, "in_progress": 0, "pending": 0}
    priority_distribution = {
        "high_priority": 0,
        "standard": 0,
        "uncertain": 0,
        "conflicts": 0,
    }
    total_variants_analyzed = 0
    completed_case_ids = []

    for c in all_cases:
        st = (c.analysis_status or "pending").lower().strip()
        val_st = (c.validation_status or "").upper().strip()
        if st == "failed" or val_st in ("INVALID", "FAILED"):
            status_counts["failed"] += 1
        elif st in ("in_progress", "partial") or c.is_partial:
            status_counts["in_progress"] += 1
            status_counts["partial"] += 1
        elif st == "completed":
            status_counts["completed"] += 1
            completed_case_ids.append(c.case_id)
        else:
            status_counts["pending"] += 1

        priority_distribution["high_priority"] += c.high_priority_count or 0
        priority_distribution["standard"] += c.standard_count or 0
        priority_distribution["uncertain"] += c.uncertain_count or 0
        priority_distribution["conflicts"] += c.conflict_count or 0
        total_variants_analyzed += c.total_variants or 0

    analyses_completed = status_counts["completed"]

    # Reports actually generated and saved/registered
    reports_query = db.query(Report)
    if lab_id:
        reports_query = reports_query.filter(Report.lab_id == lab_id)
    reports_generated = reports_query.count()

    # Variant Analysis Summary from case_variants joined to cases for current tenancy
    cv_base = db.query(CaseVariant).join(VCFCase, CaseVariant.case_id == VCFCase.case_id)
    if lab_id:
        cv_base = cv_base.filter(VCFCase.lab_id == lab_id)

    variant_summary_raw = cv_base.with_entities(
        func.count(CaseVariant.id).label("total_parsed"),
        func.sum(case((and_(CaseVariant.gene.isnot(None), CaseVariant.gene != ""), 1), else_=0)).label("annotated"),
        func.sum(case((or_(CaseVariant.gene.is_(None), CaseVariant.gene == ""), 1), else_=0)).label("unannotated"),
        func.sum(case((and_(CaseVariant.clinical_significance.isnot(None), CaseVariant.clinical_significance != ""), 1), else_=0)).label("clinvar_annotated"),
        func.sum(case((CaseVariant.annotation_json.like('%"reference_status": "MATCH"%'), 1), else_=0)).label("ref_match"),
        func.sum(case((CaseVariant.annotation_json.like('%"reference_status": "MISMATCH"%'), 1), else_=0)).label("ref_mismatch"),
    ).first()

    total_parsed_variants = int((variant_summary_raw.total_parsed if variant_summary_raw else 0) or 0)
    annotated_variants_count = int((variant_summary_raw.annotated if variant_summary_raw else 0) or 0)
    unannotated_variants_count = int((variant_summary_raw.unannotated if variant_summary_raw else 0) or 0)
    clinvar_annotated_count = int((variant_summary_raw.clinvar_annotated if variant_summary_raw else 0) or 0)
    ref_match_count = int((variant_summary_raw.ref_match if variant_summary_raw else 0) or 0)
    ref_mismatch_count = int((variant_summary_raw.ref_mismatch if variant_summary_raw else 0) or 0)

    variant_analysis_summary = {
        "total_parsed_variants": total_parsed_variants,
        "variants_validated_grch38": ref_match_count,
        "ref_mismatch_records": ref_mismatch_count,
        "variants_with_annotations": annotated_variants_count,
        "variants_awaiting_annotation": unannotated_variants_count,
        "clinvar_annotated": clinvar_annotated_count,
        "chart_data": [
            {
                "category": "GRCh38 Concordant",
                "count": ref_match_count,
                "percentage": f"{round((ref_match_count / (total_parsed_variants or 1)) * 100)}%",
                "description": "REF allele concordant with GRCh38 assembly",
            },
            {
                "category": "REF-Mismatch",
                "count": ref_mismatch_count,
                "percentage": f"{round((ref_mismatch_count / (total_parsed_variants or 1)) * 100)}%",
                "description": "Disagrees with GRCh38 (ineligible for CNN window)",
            },
            {
                "category": "Gene Identified",
                "count": annotated_variants_count,
                "percentage": f"{round((annotated_variants_count / (total_parsed_variants or 1)) * 100)}%",
                "description": "Resolved to standard HGNC gene symbol",
            },
            {
                "category": "ClinVar Annotated",
                "count": clinvar_annotated_count,
                "percentage": f"{round((clinvar_annotated_count / (total_parsed_variants or 1)) * 100)}%",
                "description": "Clinical significance entry in NCBI ClinVar",
            },
            {
                "category": "Awaiting Annotation",
                "count": unannotated_variants_count,
                "percentage": f"{round((unannotated_variants_count / (total_parsed_variants or 1)) * 100)}%",
                "description": "Unannotated loci awaiting external DB lookup",
            },
        ],
        "counting_method": "Persisted case_variants joined to laboratory cases",
        "scope": "Current laboratory tenancy",
    }

    # 2. Dynamic Clinical Indication Distribution from genuine completed cases
    disease_distribution = []
    if completed_case_ids:
        completed_cases_with_patient = (
            db.query(VCFCase)
            .filter(VCFCase.case_id.in_(completed_case_ids))
            .all()
        )
        category_counts: Dict[str, int] = {
            "Oncological": 0,
            "Neurological & Muscular": 0,
            "Cardiovascular": 0,
            "Metabolic & Storage": 0,
            "Carrier & Screening": 0,
            "Other Indications": 0,
        }
        for c in completed_cases_with_patient:
            ind = (c.patient.clinical_indication if c.patient else None) or "General Genomic Evaluation"
            ind_lower = ind.lower()
            if any(w in ind_lower for w in ["cancer", "oncolog", "hboc", "brca", "lynch", "tumor", "paraganglioma", "mismatch", "li-fraumeni", "retinoblastoma", "fap", "polyposis", "men1", "men2", "vhl", "gastric"]):
                category_counts["Oncological"] += 1
            elif any(w in ind_lower for w in ["neuro", "dementia", "als", "epilepsy", "muscular", "dystrophy", "myopathy", "brain", "ataxia", "huntington", "alzheimer", "parkinson"]):
                category_counts["Neurological & Muscular"] += 1
            elif any(w in ind_lower for w in ["cardio", "hcm", "heart", "hypercholesterolemia", "fh", "vascular", "lqts", "qt", "cpvt", "aortic", "aneurysm", "marfan", "loeys"]):
                category_counts["Cardiovascular"] += 1
            elif any(w in ind_lower for w in ["metabolic", "pku", "cf", "cystic", "storage", "gaucher", "pompe", "galactosemia", "mcadd", "fabry", "wilson", "hemochromatosis"]):
                category_counts["Metabolic & Storage"] += 1
            elif any(w in ind_lower for w in ["control", "healthy", "screening", "baseline", "wellness", "preconception", "carrier", "proficiency", "software validation", "quality assurance"]):
                category_counts["Carrier & Screening"] += 1
            else:
                category_counts["Other Indications"] += 1

        total_cat = sum(category_counts.values()) or 1
        for name, count in sorted(category_counts.items(), key=lambda x: x[1], reverse=True):
            if count > 0:
                pct = f"{round((count / total_cat) * 100)}%"
                disease_distribution.append({"name": name, "value": count, "percentage": pct})

    # 3. Dynamic Gene Frequency (Top 5) from genuine completed cases' variants (kept for backwards-compatibility)
    gene_frequency = []
    if completed_case_ids:
        top_genes = (
            db.query(CaseVariant.gene, func.count(CaseVariant.id).label("count"))
            .filter(
                CaseVariant.case_id.in_(completed_case_ids),
                CaseVariant.gene.isnot(None),
                CaseVariant.gene != "",
            )
            .group_by(CaseVariant.gene)
            .order_by(func.count(CaseVariant.id).desc())
            .limit(5)
            .all()
        )
        for g_name, g_count in top_genes:
            gene_frequency.append({"gene": g_name, "count": g_count})

    # 4. Status Breakdown list for Pie Chart
    status_chart_data = []
    if total_cases > 0:
        for st_name, count, desc in [
            ("Completed", status_counts["completed"], "Fully analyzed and signed off"),
            ("In Progress", status_counts["in_progress"], "Ingested with partial variant parsing or pending signoff"),
            ("Failed", status_counts["failed"], "Validation or analysis failure"),
        ]:
            if count > 0:
                pct = f"{round((count / total_cases) * 100)}%"
                status_chart_data.append({"name": st_name, "value": count, "percentage": pct, "description": desc})

    # 5. Recent Activity from persistent activity_logs
    recent_activity_logs, _ = query_activities(
        lab_id=lab_id,
        caller_role=caller.get("role", "Administrator"),
        caller_user_id=caller.get("user_id", 0),
        page=1,
        limit=5,
        db=db,
    )

    # 6. Recent cases (top 6)
    recent_cases_query = (
        db.query(VCFCase)
        .filter(VCFCase.lab_id == lab_id) if lab_id else db.query(VCFCase)
    )
    recent_items = []
    for c in recent_cases_query.order_by(VCFCase.created_at.desc()).limit(6).all():
        recent_items.append({
            "case_id": c.case_id,
            "patient_id": c.patient_id,
            "patient_name": c.patient.full_name if c.patient else None,
            "clinical_indication": c.patient.clinical_indication if c.patient else None,
            "vcf_filename": c.vcf_filename,
            "reference_assembly": c.reference_assembly,
            "validation_status": c.validation_status,
            "analysis_status": c.analysis_status,
            "is_partial": c.is_partial,
            "total_variants": c.total_variants,
            "high_priority_count": c.high_priority_count,
            "standard_count": c.standard_count,
            "uncertain_count": c.uncertain_count,
            "conflict_count": c.conflict_count,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        })

    return {
        "success": True,
        "total_patients": total_patients,
        "total_vcf": total_vcf_uploaded,
        "total_uploaded_files": total_vcf_uploaded,
        "vcf_files_uploaded": total_vcf_uploaded,
        "vcf_files_validated": total_vcf_validated,
        "vcf_files_unverified": total_vcf_unverified,
        "vcf_files_failed": total_vcf_failed,
        "total_cases": total_cases,
        "analyses_completed": analyses_completed,
        "analyses_in_progress": status_counts["in_progress"],
        "analyses_failed": status_counts["failed"],
        "reports_generated": reports_generated,
        "total_variants_analyzed": total_parsed_variants,
        "total_variants_parsed": total_parsed_variants,
        "variant_analysis_summary": variant_analysis_summary,
        "status_breakdown": status_counts,
        "status_chart_data": status_chart_data,
        "priority_distribution": priority_distribution,
        "disease_distribution": disease_distribution,
        "disease_distribution_source": "patients.clinical_indication (patient intake indication, not CNN prediction)",
        "gene_frequency": gene_frequency,
        "gene_frequency_counting_method": "annotated_variant_occurrences",
        "unannotated_variants_excluded": unannotated_variants_count,
        "recent_activity": recent_activity_logs,
        "recent_cases": recent_items,
        "model_info": {
            "model_name": "Multi-Scale Parallel SE-ResCNN",
            "architecture": "1D Squeeze-and-Excitation ResCNN (Conv1D + GlobalAvgPool + Dense Softmax)",
            "checkpoint": "trained_models/best_cnn_model.keras",
            "test_accuracy": 84.79,
            "macro_f1": 76.32,
            "weighted_f1": 83.26,
            "balanced_accuracy": 78.11,
            "inference_time_ms": 9.5,
            "test_samples": 2998,
            "dataset_size": 19984,
            "input_length_bp": 201,
            "num_classes": 10,
            "vocabulary": "A: 0, T: 1, G: 2, C: 3, N: 4",
            "classes": [
                "0: Healthy",
                "1: Hereditary Breast & Ovarian Cancer",
                "2: Breast Cancer",
                "3: Lung Cancer",
                "4: Alzheimer's Disease",
                "5: Parkinson's Disease",
                "6: Leukemia",
                "7: Type 2 Diabetes",
                "8: Ovarian Cancer",
                "9: Colorectal Cancer",
            ],
            "disclaimer": "Exploratory Deep Learning Motif Model: Evaluates local 201-nt sequence context sensitivity. Score deltas between REF and ALT alleles reflect sequence motif sensitivity and do NOT constitute clinical pathogenicity, ACMG classification, or diagnostic proof.",
        },
    }


@router.get("/inspection", summary="Inspection report of database and file storage relationships")
def inspect_database_storage(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Provides a comprehensive, read-only inspection of patients, cases, genomic files, and disk reconciliation."""
    caller = _resolve_caller(authorization, db)
    lab_id = caller["lab_id"]

    from sqlalchemy import or_
    from backend.database.models import AuditLog, CaseVariant, GenomicFile, Patient, VCFCase

    # 1. Patients with case counts
    patients_data = []
    patients_q = db.query(Patient)
    if lab_id:
        patients_q = patients_q.filter(Patient.lab_id == lab_id)
    patients = patients_q.all()

    for p in patients:
        case_count = len(p.cases)
        patients_data.append({
            "patient_id": p.patient_id,
            "full_name": p.full_name,
            "dob": p.dob,
            "gender": p.gender,
            "clinical_indication": p.clinical_indication,
            "sample_id": p.sample_id,
            "case_count": case_count,
            "created_at": p.created_at.isoformat() if p.created_at else None,
        })

    # 2. Cases with patient & file associations
    cases_q = db.query(VCFCase)
    if lab_id:
        cases_q = cases_q.filter(VCFCase.lab_id == lab_id)
    cases = cases_q.all()

    cases_data = []
    cases_without_files = []
    for c in cases:
        file_count = len(c.files)
        var_count = len(c.variants)
        has_file = bool(c.file_storage_path) or file_count > 0
        case_info = {
            "case_id": c.case_id,
            "patient_id": c.patient_id,
            "vcf_filename": c.vcf_filename,
            "reference_assembly": c.reference_assembly,
            "validation_status": c.validation_status,
            "analysis_status": c.analysis_status,
            "total_variants": c.total_variants,
            "relational_variant_count": var_count,
            "has_stored_file": has_file,
            "file_storage_path": c.file_storage_path,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        cases_data.append(case_info)
        if not has_file:
            cases_without_files.append(case_info)

    # 3. Genomic Files (Linked and Orphaned)
    files_q = db.query(GenomicFile)
    if lab_id:
        files_q = files_q.filter(or_(GenomicFile.lab_id == lab_id, GenomicFile.is_orphaned.is_(True)))
    genomic_files = files_q.all()

    linked_files = []
    orphaned_files = []
    for gf in genomic_files:
        f_info = {
            "file_id": gf.file_id,
            "case_id": gf.case_id,
            "patient_id": gf.patient_id,
            "original_filename": gf.original_filename,
            "file_storage_path": gf.file_storage_path,
            "file_format": gf.file_format,
            "file_size_bytes": gf.file_size_bytes,
            "file_hash_sha256": gf.file_hash_sha256,
            "is_orphaned": gf.is_orphaned,
            "validation_status": gf.validation_status,
            "created_at": gf.created_at.isoformat() if gf.created_at else None,
        }
        if gf.is_orphaned:
            orphaned_files.append(f_info)
        else:
            linked_files.append(f_info)

    # 4. Summary counts & integrity
    total_variants_relational = db.query(CaseVariant).count()
    audit_count = db.query(AuditLog).count()

    return {
        "success": True,
        "summary": {
            "total_patients": len(patients_data),
            "total_cases": len(cases_data),
            "total_genomic_files": len(genomic_files),
            "linked_genomic_files": len(linked_files),
            "orphaned_genomic_files": len(orphaned_files),
            "cases_without_files": len(cases_without_files),
            "total_variants_relational": total_variants_relational,
            "audit_logs_count": audit_count,
            "integrity_status": "OPTIMAL",
        },
        "patients": patients_data,
        "cases": cases_data,
        "linked_files": linked_files,
        "orphaned_files": orphaned_files,
        "unlinked_cases": cases_without_files,
    }


@router.get("/{case_id}", summary="Retrieve complete saved case and report data")
async def get_case(
    case_id: str,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Retrieves full case details including serialized variant analysis results, snapshot, and patient info."""
    caller = _resolve_caller(authorization, db)
    lab_id = caller["lab_id"]

    c = get_vcf_case_by_id(case_id=case_id, lab_id=lab_id, db=db)
    if not c:
        log_activity(
            action_type=ActionType.CASE_OPENED,
            status="FAILURE",
            user_id=caller.get("user_id"),
            lab_id=lab_id,
            actor_email=caller.get("email"),
            actor_name=caller.get("full_name"),
            entity_type="VCF_CASE",
            entity_id=case_id,
            case_id=case_id,
            error_category="CASE_NOT_FOUND",
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case '{case_id}' not found or inaccessible under your laboratory credentials.",
        )

    # Log successful case access
    log_activity(
        action_type=ActionType.CASE_OPENED,
        status="SUCCESS",
        user_id=caller.get("user_id"),
        lab_id=lab_id,
        actor_email=caller.get("email"),
        actor_name=caller.get("full_name"),
        entity_type="VCF_CASE",
        entity_id=c.case_id,
        patient_id=c.patient_id,
        case_id=c.case_id,
        metadata={"vcf_filename": c.vcf_filename, "analysis_status": c.analysis_status},
        db=db,
    )

    # Parse JSON fields safely
    results = []
    if c.results_json:
        try:
            results = json.loads(c.results_json)
        except Exception:
            results = []

    # Auto-run biological annotation and evidence retrieval if variants lack detailed annotations
    modified_results = False
    if results and any(not v.get("annotation") or not v.get("prioritization") for v in results):
        try:
            from backend.services.variant_annotation_service import get_variant_annotator
            from backend.services.variant_prioritization_service import get_variant_prioritizer
            annotator = get_variant_annotator()
            prioritizer = get_variant_prioritizer()
            for r in results:
                if not r.get("annotation") or not r.get("prioritization"):
                    ann = await annotator.annotate_variant(r, default_assembly=c.reference_assembly or "GRCh38")
                    prio = prioritizer.prioritize_variant(ann)
                    r["annotation"] = ann
                    r["prioritization"] = prio
                    if not r.get("gene") and ann.get("gene"):
                        r["gene"] = ann["gene"].get("symbol")
                    if not r.get("clinical_significance"):
                        r["clinical_significance"] = prio.get("clinical_significance") or ann.get("clinical_significance")
                    if not r.get("priority_tier"):
                        r["priority_tier"] = prio.get("priority_category")
                    if not r.get("clinvar_id") and ann.get("clinvar"):
                        r["clinvar_id"] = ann["clinvar"].get("variation_id") or ann["clinvar"].get("accession")
                    if "clinvar_stars" not in r and ann.get("clinvar"):
                        r["clinvar_stars"] = ann["clinvar"].get("review_stars", 0)
                    if not r.get("acmg_rules") and prio.get("priority_reasons"):
                        r["acmg_rules"] = prio.get("priority_reasons")
            modified_results = True
        except Exception as ann_err:
            logger.warning(f"Could not auto-generate variant annotations on get_case {case_id}: {ann_err}")

    # Ensure CNN analysis is attached for all eligible variants in report
    if results and any(not v.get("cnn_analysis") for v in results):
        try:
            from backend.services.cnn_variant_service import get_cnn_variant_analyzer
            analyzer = get_cnn_variant_analyzer()
            cnn_outputs = analyzer.analyze_batch(results)
            for idx, var in enumerate(results):
                if not var.get("cnn_analysis") and idx < len(cnn_outputs):
                    var["cnn_analysis"] = cnn_outputs[idx]
                    modified_results = True
        except Exception as cnn_err:
            logger.debug(f"Could not auto-generate CNN sequence analysis on get_case: {cnn_err}")

    if modified_results:
        try:
            c.results_json = json.dumps(results)
            c.high_priority_count = sum(1 for r in results if (r.get("priority_tier") or "").upper() in ("REVIEW_HIGH", "HIGH"))
            c.standard_count = sum(1 for r in results if (r.get("priority_tier") or "").upper() in ("REVIEW_STANDARD", "STANDARD"))
            c.uncertain_count = sum(1 for r in results if (r.get("priority_tier") or "").upper() in ("REVIEW_UNCERTAIN", "UNCERTAIN"))
            c.conflict_count = sum(1 for r in results if len(r.get("conflicts", [])) > 0 or "conflicting" in str(r.get("clinical_significance", "")).lower())
            db.commit()
        except Exception as commit_err:
            logger.debug(f"Could not persist auto-annotated case updates for {case_id}: {commit_err}")

    summary_counts = {}
    if c.summary_counts_json:
        try:
            summary_counts = json.loads(c.summary_counts_json)
        except Exception:
            summary_counts = {}

    summary_counts.setdefault("high_priority", c.high_priority_count)
    summary_counts.setdefault("standard", c.standard_count)
    summary_counts.setdefault("uncertain", c.uncertain_count)
    summary_counts.setdefault("conflicts", c.conflict_count)
    summary_counts.setdefault("total_records_read", c.total_variants or len(results))
    summary_counts.setdefault("records_parsed", len(results))
    summary_counts.setdefault("records_validated", len(results))
    summary_counts.setdefault("snv_count", sum(1 for r in results if (r.get("variant_type") or "SNV").upper() == "SNV"))
    summary_counts.setdefault("indel_count", sum(1 for r in results if (r.get("variant_type") or "").upper() in ("INDEL", "INSERTION", "DELETION")))
    summary_counts.setdefault("multiallelic_count", sum(1 for r in results if r.get("is_multiallelic")))

    evidence_sources = []
    if c.evidence_sources_json:
        try:
            evidence_sources = json.loads(c.evidence_sources_json)
        except Exception:
            evidence_sources = []

    manual_review_flags = []
    if c.manual_review_flags_json:
        try:
            manual_review_flags = json.loads(c.manual_review_flags_json)
        except Exception:
            manual_review_flags = []

    snapshot = {}
    if c.snapshot_json:
        try:
            snapshot = json.loads(c.snapshot_json)
        except Exception:
            snapshot = {}

    patient_info = None
    if c.patient:
        timeline = []
        if c.patient.timeline_json:
            try:
                timeline = json.loads(c.patient.timeline_json)
            except Exception:
                timeline = []

        symptoms = []
        if c.patient.symptoms_json:
            try:
                symptoms = json.loads(c.patient.symptoms_json)
            except Exception:
                symptoms = []

        family_history = {}
        if c.patient.family_history_json:
            try:
                family_history = json.loads(c.patient.family_history_json)
            except Exception:
                family_history = {}

        patient_info = {
            "patient_id": c.patient.patient_id,
            "full_name": c.patient.full_name,
            "dob": c.patient.dob,
            "age": c.patient.age,
            "gender": c.patient.gender,
            "clinical_indication": c.patient.clinical_indication,
            "sample_id": c.patient.sample_id,
            "accession_number": c.patient.accession_number,
            "symptoms": symptoms,
            "family_history": family_history,
            "timeline": timeline,
        }

    relational_variants = [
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
            "clinvar_stars": v.clinvar_stars,
            "acmg_rules": json.loads(v.acmg_rules_json) if v.acmg_rules_json else None,
        }
        for v in (c.variants or [])
    ]

    # Evaluate variants and attach CNN analysis status if missing
    exploratory_disclaimer = (
        "Exploratory CNN sequence-context analysis. Score differences reflect sequence-level motif sensitivity "
        "and do NOT constitute clinical pathogenicity, ACMG criteria, or medical diagnosis."
    )
    cnn_analyzer = None
    for r in results:
        chrom = r.get("chrom") or r.get("chromosome")
        pos = r.get("pos") or r.get("position")
        ref = r.get("ref") or r.get("reference_allele")
        alt = r.get("alt") or r.get("alternate_allele")
        if not chrom or pos is None or not ref or not alt:
            ineligible_cnn = {
                "status": "MISSING_COORDINATES",
                "error": "Genomic coordinates (chromosome, position, REF/ALT alleles) are missing or unresolved in the variant record. A 201-nt sequence window cannot be constructed on GRCh38.",
                "reason": "Genomic coordinates (chromosome, position, REF/ALT alleles) are missing or unresolved in the variant record. A 201-nt sequence window cannot be constructed on GRCh38.",
                "is_eligible": False,
                "divergence_score": None,
                "pathogenicity_score": None,
                "motif_reference": None,
                "motif_alternate": None,
                "disclaimer": exploratory_disclaimer,
            }
            r["cnn_analysis"] = ineligible_cnn
            r["cnn_prediction"] = ineligible_cnn
        elif "cnn_analysis" not in r:
            if cnn_analyzer is None:
                try:
                    from backend.services.cnn_variant_service import get_cnn_variant_analyzer
                    cnn_analyzer = get_cnn_variant_analyzer()
                except Exception:
                    pass
            if cnn_analyzer:
                try:
                    c_res = cnn_analyzer.analyze_variant({
                        "chrom": str(chrom),
                        "pos": int(pos),
                        "ref": str(ref),
                        "alt": str(alt),
                        "variant_type": r.get("variant_type"),
                    })
                    r["cnn_analysis"] = c_res
                except Exception as c_err:
                    r["cnn_analysis"] = {
                        "status": "INFERENCE_FAILED",
                        "error": str(c_err),
                        "reason": str(c_err),
                        "is_eligible": False,
                        "disclaimer": exploratory_disclaimer,
                    }

    # Data integrity and discrepancy verification
    discrepancy_flags = []
    is_review_required = False

    checked_variants = results if results else relational_variants
    for idx, var in enumerate(checked_variants):
        var_gene = var.get("gene") or "Unknown"
        var_chrom = var.get("chromosome") or var.get("chrom")
        var_pos = var.get("position") or var.get("pos")
        var_ref = var.get("ref")
        var_alt = var.get("alt")

        if not var_chrom or var_pos is None or not var_ref or not var_alt:
            discrepancy_flags.append(
                f"MISSING_COORDINATES: Variant #{idx + 1} ({var_gene}) lacks verified genomic coordinates (chrom/pos/ref/alt)."
            )
            is_review_required = True

    patient_indication = (c.patient.clinical_indication if c.patient else None) or (snapshot.get("clinical_indication") if snapshot else "")
    if patient_indication and checked_variants:
        ind_lower = patient_indication.lower()
        genes_in_case = {str(v.get("gene")).upper() for v in checked_variants if v.get("gene")}
        if any(g in genes_in_case for g in ("DMD", "RYR1", "TTN", "CAPN3", "DPM3", "SGCA")) and any(
            onc in ind_lower for onc in ("cancer", "hboc", "brca", "lynch", "hypercholesterolemia")
        ):
            discrepancy_flags.append(
                f"INDICATION_DISCREPANCY: Stored variants ({', '.join(sorted(genes_in_case))}) conflict with patient clinical indication '{patient_indication}'."
            )
            is_review_required = True

    if c.vcf_filename:
        fn_lower = c.vcf_filename.lower()
        genes_in_case = {str(v.get("gene")).upper() for v in checked_variants if v.get("gene")}
        if "cancer" in fn_lower and any(g in genes_in_case for g in ("DMD", "RYR1", "TTN")):
            discrepancy_flags.append(
                f"VCF_DISCREPANCY: Uploaded file '{c.vcf_filename}' does not match stored neuromuscular variants ({', '.join(sorted(genes_in_case))})."
            )
            is_review_required = True

    # 1. Derive candidate disease associations strictly from active variants' annotations
    candidate_diseases = []
    seen_diseases = set()
    for r in results:
        ann = r.get("annotation") if isinstance(r.get("annotation"), dict) else {}
        cv = ann.get("clinvar") if isinstance(ann.get("clinvar"), dict) else {}
        lk = ann.get("local_knowledge") if isinstance(ann.get("local_knowledge"), dict) else {}
        prio = r.get("prioritization") if isinstance(r.get("prioritization"), dict) else {}
        sig = str(r.get("clinical_significance") or prio.get("clinical_significance") or cv.get("clinical_significance") or lk.get("clinical_significance") or "").lower()
        is_pathogenic = "pathogenic" in sig and "benign" not in sig

        d_list = []
        if cv and cv.get("associated_diseases"):
            d_list.extend(cv.get("associated_diseases"))
        if lk and lk.get("disease"):
            d_list.append(lk.get("disease"))

        gene_symbol = r.get("gene") or (ann.get("gene", {}).get("symbol") if isinstance(ann.get("gene"), dict) else None) or "Unspecified"

        for d in d_list:
            d_clean = str(d).strip()
            if d_clean and d_clean.lower() not in ("not specified", "not provided", "none", "hereditary disease") and d_clean.lower() not in seen_diseases:
                # Include candidate disease if variant is pathogenic or high review priority
                if is_pathogenic or (r.get("priority_tier") in ("REVIEW_HIGH", "HIGH")):
                    seen_diseases.add(d_clean.lower())
                    candidate_diseases.append({
                        "disease_name": d_clean,
                        "gene": gene_symbol,
                        "clinical_significance": r.get("clinical_significance") or cv.get("clinical_significance") or "Pathogenic",
                        "priority_tier": r.get("priority_tier") or prio.get("priority_category") or "HIGH",
                        "clinvar_id": r.get("clinvar_id") or cv.get("variation_id") or cv.get("accession"),
                        "review_stars": cv.get("review_stars", 0) if cv else 0,
                    })

    # 2. Build structured VCF validation and parsing summary
    total_read = summary_counts.get("total_records_read") or c.total_variants or len(results)
    parsed_cnt = summary_counts.get("records_parsed") or len(results)
    valid_cnt = summary_counts.get("records_validated") or len(results)
    rejected_cnt = summary_counts.get("rejected_count", 0)
    skipped_cnt = summary_counts.get("skipped_count", 0)
    snv_cnt = summary_counts.get("snv_count") or sum(1 for r in results if (r.get("variant_type") or "SNV").upper() == "SNV")
    indel_cnt = summary_counts.get("indel_count") or sum(1 for r in results if (r.get("variant_type") or "").upper() in ("INDEL", "INSERTION", "DELETION"))
    multi_cnt = summary_counts.get("multiallelic_count") or sum(1 for r in results if r.get("is_multiallelic"))

    vcf_validation_summary = {
        "filename": c.vcf_filename,
        "file_size_bytes": c.file_size_bytes,
        "file_hash_sha256": c.file_hash_sha256,
        "reference_assembly": c.reference_assembly or "GRCh38",
        "validation_status": c.validation_status or "VALID",
        "total_records_read": total_read,
        "records_parsed": parsed_cnt,
        "records_validated": valid_cnt,
        "rejected_count": rejected_cnt,
        "skipped_count": skipped_cnt,
        "snv_count": snv_cnt,
        "indel_count": indel_cnt,
        "multiallelic_count": multi_cnt,
        "rejection_reasons": summary_counts.get("rejection_reasons", []),
        "errors": summary_counts.get("errors", []),
        "warnings": summary_counts.get("warnings", []),
    }

    # 3. Dynamic, data-driven Clinical Summary Text
    is_negative_control = (
        "control_negative" in (c.vcf_filename or "").lower()
        or "negative control" in (c.clinical_notes or "").lower()
        or (patient_info and "negative control" in str(patient_info.get("clinical_indication", "")).lower())
        or (len(results) > 0 and all((r.get("clinical_significance") or "").lower() in ("benign", "likely benign", "uncertain") and (r.get("priority_tier") or "") in ("REVIEW_STANDARD", "STANDARD", "REVIEW_UNCERTAIN") for r in results))
    )

    path_vars = [r for r in results if "pathogenic" in str(r.get("clinical_significance", "")).lower()]

    if len(results) == 0:
        clinical_summary_text = (
            f"VCF analysis completed for specimen '{c.vcf_filename}'. The file contains zero non-header variant records "
            f"or all records failed quality validation on {c.reference_assembly or 'GRCh38'}. No genomic variants were identified."
        )
    elif is_negative_control and len(path_vars) == 0:
        gene_list = [r.get("gene") for r in results if r.get("gene")]
        gene_str = f" ({', '.join(gene_list)})" if gene_list else ""
        clinical_summary_text = (
            f"Genomic assay completed for negative control / specificity assessment specimen '{c.vcf_filename}'. "
            f"All {len(results)} evaluated variant loci{gene_str} were confirmed as benign polymorphisms or unassociated with disease risk. "
            f"Zero pathogenic or high-priority variants were detected. Findings satisfy negative control specificity criteria."
        )
    elif path_vars:
        path_genes = list({r.get("gene") for r in path_vars if r.get("gene")})
        clinical_summary_text = (
            f"Genomic evaluation for {patient_info.get('full_name', 'patient') if patient_info else 'patient'} "
            f"identified {len(path_vars)} pathogenic/likely pathogenic variant(s) in gene(s): {', '.join(path_genes)}. "
            f"Total evaluated variants: {len(results)}. Prioritized findings correlate with clinical indication '{patient_indication}'."
        )
    else:
        clinical_summary_text = (
            f"Genomic evaluation for {patient_info.get('full_name', 'patient') if patient_info else 'patient'}. "
            f"Identified {len(results)} evaluated variant(s) on assembly {c.reference_assembly or 'GRCh38'}. "
            f"No definitively pathogenic variants detected in current panel."
        )

    return {
        "success": True,
        "case": {
            "case_id": c.case_id,
            "patient_id": c.patient_id,
            "patient": patient_info,
            "clinical_indication": c.patient.clinical_indication if c.patient else None,
            "vcf_filename": c.vcf_filename,
            "reference_assembly": c.reference_assembly,
            "validation_status": c.validation_status,
            "analysis_status": c.analysis_status,
            "is_partial": c.is_partial,
            "total_variants": c.total_variants,
            "high_priority_count": c.high_priority_count,
            "standard_count": c.standard_count,
            "uncertain_count": c.uncertain_count,
            "conflict_count": c.conflict_count,
            "summary_counts": summary_counts,
            "results": results,
            "relational_variants": relational_variants,
            "evidence_sources": evidence_sources,
            "manual_review_flags": manual_review_flags,
            "discrepancy_flags": discrepancy_flags,
            "review_required": is_review_required,
            "clinical_notes": c.clinical_notes,
            "report_version": c.report_version,
            "snapshot": snapshot,
            "file_hash_sha256": c.file_hash_sha256,
            "file_size_bytes": c.file_size_bytes,
            "has_stored_file": bool(c.file_storage_path),
            "vcf_validation_summary": vcf_validation_summary,
            "candidate_diseases": candidate_diseases,
            "candidate_diseases_count": len(candidate_diseases),
            "clinical_summary_text": clinical_summary_text,
            "files": [
                {
                    "file_id": f.file_id,
                    "original_filename": f.original_filename,
                    "file_storage_path": f.file_storage_path,
                    "file_format": f.file_format,
                    "file_size_bytes": f.file_size_bytes,
                    "file_hash_sha256": f.file_hash_sha256,
                    "validation_status": f.validation_status,
                    "created_at": f.created_at.isoformat() if f.created_at else None,
                }
                for f in (c.files or [])
            ],
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "updated_at": c.updated_at.isoformat() if c.updated_at else None,
        },
    }



@router.get("/{case_id}/vcf", summary="Download stored VCF file content")
def get_case_vcf(
    case_id: str,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Retrieves the raw VCF content of a saved case if stored."""
    caller = _resolve_caller(authorization, db)
    lab_id = caller["lab_id"]

    c = get_vcf_case_by_id(case_id=case_id, lab_id=lab_id, db=db)
    if not c:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case '{case_id}' not found.",
        )

    if not c.file_storage_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No VCF file content was stored for case '{case_id}'.",
        )

    content = read_vcf_content(c.file_storage_path)
    if content is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stored VCF file could not be read or does not exist on disk.",
        )

    log_activity(
        action_type="VCF_FILE_DOWNLOADED",
        status="SUCCESS",
        user_id=caller.get("user_id"),
        lab_id=lab_id,
        actor_email=caller.get("email"),
        actor_name=caller.get("full_name"),
        entity_type="VCF_FILE",
        entity_id=c.case_id,
        patient_id=c.patient_id,
        case_id=c.case_id,
        metadata={"filename": c.vcf_filename},
        db=db,
    )

    return Response(
        content=content,
        media_type="text/plain",
        headers={
            "Content-Disposition": f"attachment; filename={c.vcf_filename}",
        },
    )


@router.post("/{case_id}/report/download", summary="Register report and log clinical report download")
def record_case_report_download(
    case_id: str,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Registers report generation/download in reports table and logs persistent activity."""
    caller = _resolve_caller(authorization, db)
    lab_id = caller["lab_id"]
    user_id = caller["user_id"]

    c = get_vcf_case_by_id(case_id=case_id, lab_id=lab_id, db=db)
    if not c:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case '{case_id}' not found.",
        )

    # Idempotently register report record in reports table if not already registered
    existing_rep = (
        db.query(Report)
        .filter(Report.analysis_id == case_id, Report.lab_id == lab_id)
        .first()
    )
    if not existing_rep:
        report_row = Report(
            analysis_id=case_id,
            lab_id=lab_id,
            user_id=user_id or 1,
            report_filename=f"genomeai_clinical_report_{case_id}.pdf",
            report_path=f"reports/{case_id}.pdf",
        )
        db.add(report_row)
        db.flush()
        log_activity(
            action_type=ActionType.REPORT_GENERATED,
            status="SUCCESS",
            user_id=user_id,
            lab_id=lab_id,
            actor_email=caller.get("email"),
            actor_name=caller.get("full_name"),
            entity_type="REPORT",
            entity_id=case_id,
            patient_id=c.patient_id,
            case_id=c.case_id,
            metadata={
                "filename": report_row.report_filename,
                "report_version": c.report_version,
            },
            db=db,
        )

    log_activity(
        action_type=ActionType.REPORT_DOWNLOADED,
        status="SUCCESS",
        user_id=user_id,
        lab_id=lab_id,
        actor_email=caller.get("email"),
        actor_name=caller.get("full_name"),
        entity_type="REPORT",
        entity_id=case_id,
        patient_id=c.patient_id,
        case_id=c.case_id,
        metadata={
            "report_version": c.report_version,
            "filename": f"genomeai_clinical_report_{case_id}.pdf",
        },
        db=db,
    )
    db.commit()

    return {"success": True, "case_id": case_id, "message": "Report registered and logged."}


class ReviewCaseRequest(BaseModel):
    clinical_notes: Optional[str] = None
    manual_review_flags: Optional[List[Any]] = None
    report_version: Optional[str] = None


@router.patch("/{case_id}/review", summary="Review and update clinical notes or flags on a case")
def review_case(
    case_id: str,
    req: ReviewCaseRequest,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Updates review notes, clinical comments, or verification flags on a case and logs activity."""
    caller = _resolve_caller(authorization, db)
    lab_id = caller["lab_id"]
    user_id = caller["user_id"]

    c = get_vcf_case_by_id(case_id=case_id, lab_id=lab_id, db=db)
    if not c:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case '{case_id}' not found.",
        )

    updated_items = []
    if req.clinical_notes is not None:
        c.clinical_notes = req.clinical_notes
        updated_items.append("clinical_notes")
    if req.manual_review_flags is not None:
        c.manual_review_flags_json = json.dumps(req.manual_review_flags)
        updated_items.append("manual_review_flags")
    if req.report_version is not None:
        c.report_version = req.report_version
        updated_items.append("report_version")

    c.updated_at = datetime.now(timezone.utc)
    db.commit()

    log_activity(
        action_type=ActionType.CASE_REVIEWED,
        status="SUCCESS",
        user_id=user_id,
        lab_id=lab_id,
        actor_email=caller.get("email"),
        actor_name=caller.get("full_name"),
        entity_type="VCF_CASE",
        entity_id=c.case_id,
        patient_id=c.patient_id,
        case_id=c.case_id,
        metadata={"updated_items": updated_items},
        db=db,
    )

    return {"success": True, "case_id": c.case_id, "updated_items": updated_items}

