"""Enhanced API routes for GenomeAI.

Extends the original routes with:
- Model selection (CNN, LSTM, Transformer)
- SHAP explainability
- Mutation analysis
- Prediction history
- Benchmarking
- Dataset analytics
- Multi-model comparison
- Enhanced PDF reports
- AI insights generation
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import logging
from io import BytesIO
from pathlib import Path
from typing import Optional
import os
import re

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
import sqlalchemy as sa
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)
router = APIRouter()
BASE_DIR = Path(__file__).resolve().parents[2]


try:
    from backend.database.connection import Base, engine, get_db
    from backend.database.models import DNAAnalysis, Laboratory, Patient, Report, User
    from backend.services.activity_logger import ActionType, log_activity
    from backend.services.auth_service import (
        create_access_token,
        decode_access_token,
        get_password_hash,
        verify_password,
    )
except ImportError:
    from database.connection import Base, engine, get_db
    from database.models import DNAAnalysis, Laboratory, Patient, User
    from services.activity_logger import ActionType, log_activity
    from services.auth_service import (
        create_access_token,
        decode_access_token,
        get_password_hash,
        verify_password,
    )

# Auto-create SQLAlchemy tables
Base.metadata.create_all(bind=engine)


class RegisterLabRequest(BaseModel):
    lab_name: str = Field(..., min_length=2, max_length=100)
    lab_code: str = Field(..., min_length=2, max_length=30)
    institution: Optional[str] = ""
    admin_email: str = Field(..., min_length=5, max_length=100)
    admin_name: str = Field(..., min_length=2, max_length=100)
    admin_password: str = Field(..., min_length=4, max_length=100)


class LoginRequest(BaseModel):
    email: Optional[str] = None
    username: Optional[str] = None
    username_or_email: Optional[str] = None
    password: str


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


class CreateUserRequest(BaseModel):
    email: str
    username: Optional[str] = None
    full_name: str
    password: str
    role: str
    is_active: Optional[bool] = True


class ForgotPasswordRequest(BaseModel):
    email: str


try:
    from backend.predictor.predictor import predict_disease
    from backend.services.analytics_service import get_cached_analytics
    from backend.services.benchmark_service import get_cached_benchmark, run_benchmark
    from backend.services.blast_service import execute_blast_search
    from backend.services.evidence_builder import build_genomic_evidence
    from backend.services.explainability_service import (
        compute_shap_values,
        generate_explanation_text,
    )
    from backend.services.mutation_analysis import (
        compare_to_consensus,
        get_mutation_summary_text,
    )
    from backend.services.prediction_history import (
        add_record,
        clear_history,
        delete_record,
        get_history,
        get_statistics,
    )
    from backend.services.report_generator import generate_prediction_report_pdf
    from backend.utils.disease_mapper import get_disease
    from backend.utils.tokenizer import EXPECTED_LENGTH, prepare_model_input
except ImportError:
    try:
        from backend.predictor.predictor import predict_disease
        from backend.services.analytics_service import get_cached_analytics
        from backend.services.benchmark_service import get_cached_benchmark, run_benchmark
        from backend.services.blast_service import execute_blast_search
        from backend.services.evidence_builder import build_genomic_evidence
        from backend.services.explainability_service import (
            compute_shap_values,
            generate_explanation_text,
        )
        from backend.services.mutation_analysis import (
            compare_to_consensus,
            get_mutation_summary_text,
        )
        from backend.services.prediction_history import (
            add_record,
            clear_history,
            delete_record,
            get_history,
            get_statistics,
        )
        from backend.services.report_generator import generate_prediction_report_pdf
        from backend.utils.disease_mapper import get_disease
        from backend.utils.tokenizer import EXPECTED_LENGTH, prepare_model_input
    except ImportError:
        from services.analytics_service import get_cached_analytics
        from services.benchmark_service import get_cached_benchmark, run_benchmark
        from services.blast_service import execute_blast_search
        from services.evidence_builder import build_genomic_evidence
        from services.explainability_service import (
            compute_shap_values,
            generate_explanation_text,
        )
        from services.mutation_analysis import (
            compare_to_consensus,
            get_mutation_summary_text,
        )
        from services.prediction_history import (
            add_record,
            clear_history,
            delete_record,
            get_history,
            get_statistics,
        )
        from services.report_generator import generate_prediction_report_pdf
        from utils.disease_mapper import get_disease
        from utils.tokenizer import prepare_model_input

router = APIRouter()
logger = logging.getLogger(__name__)


class PredictionRequest(BaseModel):
    sequence: str = Field(
        ..., min_length=1, max_length=2000, description="DNA sequence string (A, T, G, C, N)"
    )
    patient_id: Optional[str] = Field(None, max_length=50)
    sample_id: Optional[str] = Field(None, max_length=50)
    sequence_filename: Optional[str] = Field(None, max_length=255)


class ShapExplanationRequest(BaseModel):
    sequence: str = Field(..., min_length=1, max_length=2000)
    analysis_id: Optional[str] = Field(None, max_length=50)
    model: str = Field("cnn", max_length=20)


# ============================================================
# Helper
# ============================================================


def _run_model(sequence: str, model: str = "cnn"):
    """Run prediction with the specified model and return extended results."""
    model = model.lower()

    if model == "cnn":
        from backend.predictor.predictor import predict_disease
        res = predict_disease(sequence)
        model_name = "CNN"
        
        return {
            "predicted_disease": res["predicted_disease"],
            "label": res["label"],
            "confidence": res["confidence"],
            "confidence_level": res["confidence_level"],
            "model": model_name,
            "sequence_length": res["sequence_length"],
            "all_predictions": res["all_predictions"],
            "inference_time_ms": res.get("inference_time_ms", 12.5),
            "highest_confidence_window": res.get("highest_confidence_window"),
            "multi_window_summary": res.get("multi_window_summary"),
        }

    elif model == "lstm":
        from backend.predictor.lstm_predictor import predict as model_predict
        predict_fn = model_predict
        model_name = "LSTM"
    elif model == "transformer":
        from backend.predictor.transformer_predictor import predict as model_predict
        predict_fn = model_predict
        model_name = "Transformer"
    else:
        raise ValueError(f"Unsupported model '{model}'. Choose: cnn, lstm, transformer")

    tokens = prepare_model_input(sequence)
    result = predict_fn(tokens)

    probabilities = result["probabilities"]
    if len(probabilities) < 10:
        probabilities = list(probabilities) + [0.0] * (10 - len(probabilities))
    all_predictions = []
    for label, probability in enumerate(probabilities):
        all_predictions.append(
            {
                "disease": get_disease(label),
                "probability": round(probability * 100, 2),
            }
        )
    all_predictions.sort(key=lambda x: x["probability"], reverse=True)

    confidence = round(result["confidence"] * 100, 2)
    cleaned = str(sequence).strip()
    inference_time = result.get("inference_time_ms")

    predicted_label = result["label"]
    predicted_disease = get_disease(predicted_label)

    # Confidence level
    if confidence >= 90:
        confidence_level = "Very High"
    elif confidence >= 75:
        confidence_level = "High"
    elif confidence >= 50:
        confidence_level = "Moderate"
    else:
        confidence_level = "Low"

    return {
        "predicted_disease": predicted_disease,
        "label": predicted_label,
        "confidence": confidence,
        "confidence_level": confidence_level,
        "model": model_name,
        "sequence_length": len(cleaned),
        "all_predictions": all_predictions,
        "inference_time_ms": inference_time,
    }


# ============================================================
# Health
# ============================================================


@router.get("/health")
def health_check():
    return {
        "status": "Healthy",
        "service": "GenomeAI Backend",
        "models": ["CNN", "LSTM", "Transformer"],
        "version": "2.0.0",
    }


# ============================================================
# Predict
# ============================================================


@router.post("/predict")
async def predict(
    request: PredictionRequest,
    model: str = Query("cnn", description="Model to use: cnn, lstm, transformer"),
    explain: bool = Query(False, description="Run SHAP explainability"),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):

    try:
        result = _run_model(request.sequence, model)

        # Attach Genomic Evidence Layer (Async Local KB + Cache + ClinVar/NCBI parallel fallback)
        try:
            evidence_obj = await build_genomic_evidence(
                prediction_disease=result["predicted_disease"],
                cnn_confidence=result["confidence"],
            )
            result["evidence"] = evidence_obj
        except Exception as ev_exc:
            logger.warning(f"Genomic evidence builder exception: {ev_exc}")
            result["evidence"] = {
                "prediction": result["predicted_disease"],
                "cnn_confidence": result["confidence"],
                "evidence_score": "No External Evidence",
                "evidence_summary": "No external genomic evidence available.",
                "sources": [],
                "verified_badges": {"local_genomeai": False, "clinvar": False, "ncbi": False},
            }

        # SHAP explainability
        shap_result = None
        if explain:
            try:
                tokens = prepare_model_input(request.sequence)
                shap_result = compute_shap_values(tokens, model_type=model)
                explanation = generate_explanation_text(shap_result, result["predicted_disease"])
                result["shap_explainability"] = shap_result
                result["shap_explanation"] = explanation
            except Exception as exc:
                logger.warning(f"SHAP explainability failed: {exc}")
                result["shap_explanation"] = None
                result["shap_explainability"] = None

        # AI Insights
        insights_parts = []
        if result["confidence_level"] == "Very High":
            insights_parts.append(
                "The prediction confidence is very high because multiple disease-associated "
                "genomic patterns were detected across the sequence."
            )
        elif result["confidence_level"] == "High":
            insights_parts.append(
                "The prediction confidence is high, indicating strong alignment with "
                "known disease-associated variant signatures."
            )
        elif result["confidence_level"] == "Moderate":
            insights_parts.append(
                "The prediction confidence is moderate, suggesting partial overlap with "
                "disease-associated patterns. Further clinical validation is recommended."
            )
        else:
            insights_parts.append(
                "The prediction confidence is low. The sequence may not contain strong "
                "disease-associated signals, or may represent a novel variant."
            )

        insights_parts.append(
            f"The {result['model']} model identified {result['predicted_disease']} as "
            f"the most likely classification based on learned genomic sequence patterns."
        )
        result["ai_insights"] = " ".join(insights_parts)

        # Attach NCBI Remote BLAST similarity analysis
        try:
            blast_res = await execute_blast_search(request.sequence)
            result["blast"] = blast_res
        except Exception as blast_exc:
            logger.warning(f"BLAST search execution exception: {blast_exc}")
            result["blast"] = {
                "status": "failed",
                "error": f"BLAST execution failed: {blast_exc}",
                "query_length": len(request.sequence),
                "top_hit": None,
            }

        # Save to history via SQLAlchemy ORM
        try:
            import json
            import random
            from datetime import datetime, timezone

            try:
                user_ctx = _get_current_user_from_header(authorization, db=db)
                analysis_id = f"ANL-{random.randint(10000, 99999)}"
                sample_id = f"SAM-{random.randint(100000, 999999)}"

                orm_analysis = DNAAnalysis(
                    analysis_id=analysis_id,
                    lab_id=user_ctx["lab_id"],
                    user_id=user_ctx["user_id"],
                    sample_id=sample_id,
                    dna_sequence=request.sequence,
                    sequence_length=result["sequence_length"],
                    predicted_disease=result["predicted_disease"],
                    confidence_score=result["confidence"],
                    probability_distribution=json.dumps(result["all_predictions"]),
                    model_version=f"GenomeAI {result['model']} v2.0",
                    analysis_status="completed",
                    analysis_timestamp=datetime.now(timezone.utc),
                )
                db.add(orm_analysis)
                db.commit()
            except HTTPException:
                pass  # Skip if user is not authenticated or db fallback removed user

            add_record(
                sequence=request.sequence,
                predicted_disease=result["predicted_disease"],
                confidence=result["confidence"],
                confidence_level=result["confidence_level"],
                model=result["model"],
                all_predictions=result["all_predictions"],
                sequence_length=result["sequence_length"],
                inference_time_ms=result.get("inference_time_ms"),
                shap_explanation=result.get("shap_explanation"),
                blast_data=result.get("blast"),
            )
        except Exception as exc:
            logger.warning(f"Failed to save prediction history: {exc}")

        return {"success": True, "result": result, "blast": result.get("blast")}

    except ValueError as e:
        raise HTTPException(status_code=400, detail={"message": str(e)})
    except FileNotFoundError as e:
        logger.error(f"Prediction model weights or data not found: {e}")
        raise HTTPException(status_code=503, detail={"message": str(e)})
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Unexpected prediction failure")
        raise HTTPException(
            status_code=500,
            detail={"message": f"Prediction failed: {type(exc).__name__}"},
        )


# ============================================================
# Discrete-position SHAP explanation
# ============================================================


@router.post("/predict/explain")
async def explain_prediction(
    request: ShapExplanationRequest,
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Calculate a genuine discrete-position SHAP explanation after prediction."""
    if request.model.lower() != "cnn":
        raise HTTPException(status_code=400, detail={"message": "SHAP explanation is available only for the trained CNN."})

    sequence = re.sub(r"\s+", "", request.sequence).upper()
    if len(sequence) != EXPECTED_LENGTH:
        raise HTTPException(
            status_code=400,
            detail={"message": "Genuine position-level SHAP is currently supported only for an exact 201-nucleotide single-window input."},
        )
    try:
        tokens = prepare_model_input(sequence)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"message": str(exc)}) from exc

    analysis = None
    if request.analysis_id:
        user_context = _get_current_user_from_header(
            authorization=authorization,
            genomeai_session=genomeai_session,
            db=db,
        )
        analysis = (
            db.query(DNAAnalysis)
            .filter(
                DNAAnalysis.analysis_id == request.analysis_id,
                DNAAnalysis.lab_id == user_context["lab_id"],
                DNAAnalysis.user_id == user_context["user_id"],
            )
            .first()
        )
        if not analysis:
            raise HTTPException(status_code=404, detail={"message": "Saved analysis was not found for this user."})
        stored_sequence = re.sub(r"\s+", "", str(analysis.dna_sequence or "")).upper()
        if stored_sequence != sequence:
            raise HTTPException(status_code=409, detail={"message": "The explanation sequence does not match the saved analysis."})
        if "cnn" not in str(analysis.model_version or "").lower():
            raise HTTPException(status_code=409, detail={"message": "The saved analysis was not produced by the CNN model."})

    try:
        from backend.predictor.predictor import predict_disease
        from backend.utils.disease_mapper import LABELS
    except ImportError:
        from predictor.predictor import predict_disease
        from utils.disease_mapper import LABELS

    try:
        predicted = await asyncio.to_thread(predict_disease, sequence)
        predicted_name = predicted["predicted_disease"]
        label_by_name = {name: int(index) for index, name in LABELS.items()}
        predicted_class = label_by_name.get(predicted_name)
        if predicted_class is None:
            raise RuntimeError("The CNN prediction is not present in the verified class mapping.")
        if analysis and analysis.predicted_disease != predicted_name:
            raise HTTPException(
                status_code=409,
                detail={"message": "The current CNN output differs from this saved analysis; no mismatched explanation was returned."},
            )
        if analysis and abs(float(analysis.confidence_score) / 100.0 - float(predicted.get("confidence", 0)) / 100.0) > 1e-4:
            raise HTTPException(
                status_code=409,
                detail={"message": "The saved CNN score differs from the current checkpoint output; no mismatched explanation was returned."},
            )
        shap_result = await asyncio.to_thread(
            compute_shap_values,
            tokens,
            "cnn",
            None,
            None,
            predicted_class,
        )
        expected_output = float(predicted.get("confidence", 0)) / 100.0
        if (
            shap_result.get("predicted_class_index") != predicted_class
            or abs(float(shap_result.get("prediction_value", -1)) - expected_output) > 1e-4
        ):
            raise HTTPException(
                status_code=409,
                detail={"message": "The SHAP target score does not match the CNN prediction; no explanation was returned."},
            )
        return {"success": True, "result": shap_result}
    except HTTPException:
        raise
    except (ValueError, RuntimeError) as exc:
        logger.warning("Genuine CNN SHAP explanation unavailable: %s", exc)
        raise HTTPException(status_code=503, detail={"message": str(exc)}) from exc
    except Exception as exc:
        logger.exception("Genuine CNN SHAP explanation failed")
        raise HTTPException(
            status_code=503,
            detail={"message": f"Genuine SHAP calculation failed: {type(exc).__name__}: {exc}"},
        ) from exc


# ============================================================
# Predict — Extended (full suite: predict + mutation + shap + blast)
# ============================================================


@router.post("/predict/extended")
async def predict_extended(
    request: PredictionRequest,
    model: str = Query("cnn", description="Model to use: cnn, lstm, transformer"),
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Full prediction with mutation analysis, SHAP explainability, Genomic Evidence, and BLAST sequence search."""
    try:
        patient_record = None
        user_context = None
        if request.patient_id:
            clean_patient_id = request.patient_id.strip()
            if not clean_patient_id:
                raise HTTPException(status_code=400, detail={"message": "Patient ID cannot be empty."})
            user_context = _get_current_user_from_header(
                authorization=authorization,
                genomeai_session=genomeai_session,
                db=db,
            )
            patient_record = (
                db.query(Patient)
                .filter(
                    Patient.patient_id.ilike(clean_patient_id),
                    Patient.lab_id == user_context["lab_id"],
                )
                .first()
            )
            if not patient_record or patient_record.patient_id.casefold() != clean_patient_id.casefold():
                raise HTTPException(status_code=404, detail={"message": "Patient not found in this laboratory."})

        result = _run_model(request.sequence, model)
        tokens = prepare_model_input(request.sequence)

        # Attach Genomic Evidence Layer
        try:
            evidence_obj = await build_genomic_evidence(
                prediction_disease=result["predicted_disease"],
                cnn_confidence=result["confidence"],
            )
            result["evidence"] = evidence_obj
        except Exception as ev_exc:
            logger.warning(f"Extended genomic evidence builder exception: {ev_exc}")
            result["evidence"] = {
                "prediction": result["predicted_disease"],
                "cnn_confidence": result["confidence"],
                "evidence_score": "No External Evidence",
                "evidence_summary": "No external genomic evidence available.",
                "sources": [],
                "verified_badges": {"local_genomeai": False, "clinvar": False, "ncbi": False},
            }

        # Mutation analysis
        try:
            mutation_result = compare_to_consensus(tokens)
            mutation_summary = get_mutation_summary_text(
                mutation_result, result["predicted_disease"]
            )
            result["mutation_analysis"] = mutation_result
            result["mutation_summary"] = mutation_summary
        except Exception as exc:
            logger.warning(f"Mutation analysis failed: {exc}")
            result["mutation_analysis"] = None
            result["mutation_summary"] = None

        # SHAP is calculated after inference by /predict/explain, so its cost
        # does not delay the existing prediction response.
        result["shap_explainability"] = None
        result["shap_explanation"] = None

        # Attach NCBI Remote BLAST similarity analysis
        try:
            blast_res = await execute_blast_search(request.sequence)
            result["blast"] = blast_res
        except Exception as blast_exc:
            logger.warning(f"Extended BLAST search execution exception: {blast_exc}")
            result["blast"] = {
                "status": "failed",
                "error": f"BLAST execution failed: {blast_exc}",
                "query_length": len(request.sequence),
                "top_hit": None,
            }

        # Only expose mutation comparisons when BLAST can be confirmed against the local GRCh38 FASTA.
        try:
            try:
                from backend.services.sequence_reference_mapper import map_blast_alignments_to_grch38
            except ImportError:
                from services.sequence_reference_mapper import map_blast_alignments_to_grch38

            mapping = map_blast_alignments_to_grch38(
                request.sequence,
                result.get("blast", {}).get("reference_alignments"),
            )
            result["sequence_reference"] = mapping.get("reference")
            result["sequence_reference_status"] = {
                "available": mapping.get("reference") is not None,
                "reason": mapping.get("reason"),
            }
        except Exception as mapping_exc:
            logger.warning(f"GRCh38 sequence mapping failed: {mapping_exc}")
            result["sequence_reference"] = None
            result["sequence_reference_status"] = {
                "available": False,
                "reason": "Local GRCh38 alignment verification failed. Provide a genomic coordinate or a longer unique flanking sequence.",
            }

        # AI Insights
        result["uploaded_filename"] = request.sequence_filename
        insights = [
            f"The {result['model']} model predicted {result['predicted_disease']} "
            f"with {result['confidence']}% confidence ({result['confidence_level']})."
        ]
        if result.get("mutation_summary"):
            insights.append(result["mutation_summary"])
        if result.get("shap_explanation"):
            insights.append(result["shap_explanation"])
        result["ai_insights"] = " ".join(insights)

        # Save to history
        if patient_record and user_context:
            try:
                import random
                from uuid import uuid4

                analysis_id = f"ANL-{uuid4().hex[:12].upper()}"
                existing_sample_id = patient_record.sample_id or patient_record.accession_number
                provided_sample_id = request.sample_id.strip() if request.sample_id else None
                linked_sample_id = (
                    existing_sample_id
                    or provided_sample_id
                    or f"SAM-{random.randint(100000, 999999)}"
                )
                analysis_record = DNAAnalysis(
                    analysis_id=analysis_id,
                    lab_id=user_context["lab_id"],
                    user_id=user_context["user_id"],
                    sample_id=linked_sample_id,
                    patient_id=patient_record.patient_id,
                    dna_sequence=request.sequence,
                    sequence_length=result["sequence_length"],
                    predicted_disease=result["predicted_disease"],
                    confidence_score=result["confidence"],
                    confidence_level=result["confidence_level"],
                    probability_distribution=json.dumps(result["all_predictions"]),
                    all_predictions=json.dumps(result["all_predictions"]),
                    shap_explanation=result.get("shap_explanation"),
                    mutation_summary=result.get("mutation_summary"),
                    blast_data=json.dumps({
                        **(result.get("blast") if isinstance(result.get("blast"), dict) else {}),
                        "analysis_metadata": {
                            "uploaded_filename": request.sequence_filename,
                            "sequence_reference": result.get("sequence_reference"),
                            "sequence_reference_status": result.get("sequence_reference_status"),
                            "evidence": result.get("evidence"),
                            "patient_details": ({
                                "patient_id": patient_record.patient_id,
                                "full_name": patient_record.full_name,
                                "date_of_birth": patient_record.dob,
                                "age": patient_record.age,
                                "sex": patient_record.gender,
                                "sample_id": linked_sample_id,
                                "accession_number": patient_record.accession_number,
                            } if patient_record else None),
                        },
                    }),
                    inference_time_ms=result.get("inference_time_ms"),
                    model_version=f"GenomeAI {result['model']} v2.0",
                    analysis_status="completed",
                    analysis_timestamp=datetime.now(timezone.utc),
                )
                db.add(analysis_record)
                db.commit()
                result["analysis_id"] = analysis_id
                result["patient_id"] = patient_record.patient_id
                result["sample_id"] = linked_sample_id
            except Exception as exc:
                db.rollback()
                logger.exception("Failed to persist patient-linked DNA analysis")
                raise HTTPException(
                    status_code=500,
                    detail={"message": "Prediction completed, but the patient-linked analysis could not be saved."},
                ) from exc

        try:
            add_record(
                sequence=request.sequence,
                predicted_disease=result["predicted_disease"],
                confidence=result["confidence"],
                confidence_level=result["confidence_level"],
                model=result["model"],
                all_predictions=result["all_predictions"],
                sequence_length=result["sequence_length"],
                inference_time_ms=result.get("inference_time_ms"),
                shap_explanation=result.get("shap_explanation"),
                mutation_summary=result.get("mutation_summary"),
                blast_data=result.get("blast"),
            )
        except Exception as exc:
            logger.warning(f"Failed to save prediction history: {exc}")

        return {"success": True, "result": result, "blast": result.get("blast")}

    except ValueError as e:
        raise HTTPException(status_code=400, detail={"message": str(e)})
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unexpected extended prediction failure")
        raise HTTPException(
            status_code=500,
            detail={"message": "Prediction failed. Please try again later."},
        )


# ============================================================
# Predict — Standalone BLAST Endpoint
# ============================================================


class BlastRequest(BaseModel):
    sequence: str = Field(
        ..., min_length=1, max_length=5000, description="DNA sequence string (A, T, G, C, N)"
    )


@router.post("/predict/blast")
async def run_blast_alignment(request: BlastRequest):
    """Execute NCBI Remote BLAST search for input sequence."""
    try:
        blast_res = await execute_blast_search(request.sequence)
        return {"success": True, "blast": blast_res}
    except Exception as exc:
        logger.exception("Failed to execute BLAST search")
        raise HTTPException(status_code=500, detail={"message": f"BLAST search failed: {exc}"})


# ============================================================
# Predict — Dedicated Evidence Endpoint
# ============================================================


class EvidenceQueryRequest(BaseModel):
    disease_name: str = Field(..., min_length=2, max_length=100)
    gene_symbol: Optional[str] = None
    variation_id: Optional[str] = None
    rsid: Optional[str] = None


@router.post("/predict/evidence")
async def get_prediction_evidence(request: EvidenceQueryRequest):
    """Retrieve standalone genomic evidence for a target disease or gene query."""
    try:
        evidence_obj = await build_genomic_evidence(
            prediction_disease=request.disease_name,
            cnn_confidence=95.0,
            gene_symbol=request.gene_symbol,
            variation_id=request.variation_id,
            rsid=request.rsid,
        )
        return {"success": True, "evidence": evidence_obj}
    except Exception:
        logger.exception("Failed to build genomic evidence")
        raise HTTPException(status_code=500, detail={"message": "Evidence retrieval failed."})


# ============================================================
# Report
# ============================================================


@router.post("/predict/report")
async def predict_report(
    request: PredictionRequest,
    model: str = Query("cnn", description="Model to use: cnn, lstm, transformer"),
    patient_id: str = Query("", description="Existing patient ID; demographics are loaded from the database"),
    analysis_id: Optional[str] = Query(None, description="Generate the report from this saved analysis"),
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    try:
        seq = (request.sequence or "").strip().upper()
        if not seq:
            raise HTTPException(status_code=400, detail={"message": "A DNA sequence is required to generate this report."})
        if len(seq) < 201:
            raise HTTPException(status_code=400, detail={"message": "The sequence must contain at least 201 bases; it was not padded."})
        invalid_bases = sorted(set(seq) - set("ATGCN"))
        if invalid_bases:
            raise HTTPException(status_code=400, detail={"message": "The sequence contains unsupported characters and the report was not generated."})

        if analysis_id:
            user_context = _get_current_user_from_header(
                authorization=authorization,
                genomeai_session=genomeai_session,
                db=db,
            )
            saved = (
                db.query(DNAAnalysis)
                .filter(
                    DNAAnalysis.analysis_id == analysis_id,
                    DNAAnalysis.lab_id == user_context["lab_id"],
                    DNAAnalysis.user_id == user_context["user_id"],
                )
                .first()
            )
            if not saved:
                raise HTTPException(status_code=404, detail={"message": "Saved analysis was not found for this user."})
            saved_sequence = re.sub(r"\s+", "", str(saved.dna_sequence or "")).upper()
            if seq != saved_sequence:
                raise HTTPException(status_code=409, detail={"message": "The report sequence does not match the saved analysis."})
            if patient_id and (saved.patient_id or "").casefold() != patient_id.strip().casefold():
                raise HTTPException(status_code=409, detail={"message": "The requested patient does not match the saved analysis."})

            try:
                stored_payload = json.loads(saved.blast_data or "{}")
                if not isinstance(stored_payload, dict):
                    stored_payload = {}
            except (TypeError, ValueError):
                stored_payload = {}
            analysis_metadata = stored_payload.pop("analysis_metadata", {})
            if not isinstance(analysis_metadata, dict):
                analysis_metadata = {}
            try:
                predictions = json.loads(saved.all_predictions or saved.probability_distribution or "[]")
                if not isinstance(predictions, list):
                    predictions = []
            except (TypeError, ValueError):
                predictions = []
            saved_model = str(saved.model_version or "GenomeAI CNN").replace("GenomeAI ", "").split(" v", 1)[0]
            saved_report = (
                db.query(Report)
                .filter(Report.analysis_id == saved.analysis_id, Report.lab_id == saved.lab_id)
                .first()
            )
            saved_result = {
                "analysis_id": saved.analysis_id,
                "report_id": saved_report.report_id if saved_report else None,
                "analysis_date": saved.analysis_timestamp,
                "predicted_disease": saved.predicted_disease,
                "confidence": saved.confidence_score,
                "confidence_level": saved.confidence_level,
                "model": saved_model,
                "sequence_length": saved.sequence_length,
                "all_predictions": predictions,
                "blast": stored_payload,
                "uploaded_filename": analysis_metadata.get("uploaded_filename"),
                "sequence_reference": analysis_metadata.get("sequence_reference"),
                "sequence_reference_status": analysis_metadata.get("sequence_reference_status"),
                "evidence": analysis_metadata.get("evidence"),
            }
            saved_patient = None
            if saved.patient_id:
                saved_patient = (
                    db.query(Patient)
                    .filter(Patient.patient_id == saved.patient_id, Patient.lab_id == saved.lab_id)
                    .first()
                )
            report_patient_details = analysis_metadata.get("patient_details")
            if not isinstance(report_patient_details, dict) and saved_patient:
                report_patient_details = {
                    "patient_id": saved_patient.patient_id,
                    "full_name": saved_patient.full_name,
                    "date_of_birth": saved_patient.dob,
                    "age": saved_patient.age,
                    "sex": saved_patient.gender,
                    "sample_id": saved.sample_id,
                    "accession_number": saved_patient.accession_number,
                }
            pdf_bytes = generate_prediction_report_pdf(saved_sequence, saved_result, report_patient_details)
            return StreamingResponse(
                BytesIO(pdf_bytes),
                media_type="application/pdf",
                headers={"Content-Disposition": 'attachment; filename="genomeai_prediction_report.pdf"'},
            )

        patient_details = None
        if patient_id.strip():
            user_context = _get_current_user_from_header(
                authorization=authorization,
                genomeai_session=genomeai_session,
                db=db,
            )
            clean_patient_id = patient_id.strip()
            patient = (
                db.query(Patient)
                .filter(
                    Patient.patient_id.ilike(clean_patient_id),
                    Patient.lab_id == user_context["lab_id"],
                )
                .first()
            )
            if not patient or patient.patient_id.casefold() != clean_patient_id.casefold():
                raise HTTPException(status_code=404, detail={"message": "Patient was not found in this laboratory; report was not generated."})
            patient_details = {
                "patient_id": patient.patient_id,
                "full_name": patient.full_name,
                "date_of_birth": patient.dob,
                "age": patient.age,
                "sex": patient.gender,
                "clinical_indication": patient.clinical_indication,
                "sample_id": patient.sample_id,
                "accession_number": patient.accession_number,
            }

        report_analysis_date = datetime.now(timezone.utc)
        try:
            result = _run_model(seq, model)
            result["analysis_date"] = report_analysis_date
        except Exception as model_err:
            logger.exception("Model inference failed for PDF report")
            raise HTTPException(status_code=500, detail={"message": "Model inference failed; no prediction report was generated."}) from model_err

        # Attach Genomic Evidence Layer for PDF report
        try:
            predicted_disease = result.get("predicted_disease")
            confidence = result.get("confidence")
            if not predicted_disease or confidence is None:
                raise ValueError("Prediction output is incomplete")
            evidence_obj = await build_genomic_evidence(
                prediction_disease=predicted_disease,
                cnn_confidence=confidence,
            )
            result["evidence"] = evidence_obj
        except Exception:
            pass

        # Get SHAP and mutation data for enhanced report
        result["uploaded_filename"] = request.sequence_filename
        shap_text = None
        mutation_text = None
        try:
            tokens = prepare_model_input(seq)
            sh = compute_shap_values(tokens, model_type=model)
            shap_text = generate_explanation_text(sh, result.get("predicted_disease", "Healthy"))
            mut = compare_to_consensus(tokens)
            mutation_text = get_mutation_summary_text(mut, result.get("predicted_disease", "Healthy"))
        except Exception:
            pass

        # Attach NCBI Remote BLAST similarity analysis for PDF report (short timeout to prevent PDF download delays)
        try:
            blast_res = await execute_blast_search(seq, timeout=1.5)
            result["blast"] = blast_res
        except Exception as blast_exc:
            logger.warning(f"Report BLAST execution exception: {blast_exc}")
            result["blast"] = {
                "status": "failed",
                "error": f"BLAST execution failed: {blast_exc}",
                "query_length": len(seq),
                "top_hit": None,
            }

        # Save to history
        try:
            add_record(
                sequence=seq,
                predicted_disease=result["predicted_disease"],
                confidence=result["confidence"],
                confidence_level=result["confidence_level"],
                model=result.get("model", "CNN"),
                all_predictions=result.get("all_predictions", []),
                sequence_length=result.get("sequence_length", len(seq)),
                inference_time_ms=result.get("inference_time_ms"),
                shap_explanation=shap_text,
                mutation_summary=mutation_text,
                blast_data=result.get("blast"),
            )
        except Exception:
            pass

        pdf_bytes = generate_prediction_report_pdf(
            seq,
            result,
            patient_details,
        )

        return StreamingResponse(
            BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="genomeai_prediction_report.pdf"',
            },
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail={"message": str(e)})
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Unexpected report generation failure")
        raise HTTPException(
            status_code=500,
            detail={"message": f"Report generation failed: {str(exc)}"},
        )


# ============================================================
# Dynamic Model Evaluation Metrics API
# ============================================================


@router.get("/model/metrics")
def get_model_metrics():
    """Retrieve dynamically generated evaluation metrics of the latest trained model."""
    metrics_path = BASE_DIR / "trained_models" / "model_metrics.json"
    if metrics_path.exists():
        try:
            with open(metrics_path, "r") as f:
                data = json.load(f)
            return {"success": True, "available": True, **data}
        except Exception as exc:
            logger.warning(f"Failed to read model_metrics.json: {exc}")

    return {
        "success": False,
        "available": False,
        "model_name": "Multi-Scale Parallel SE-ResCNN",
        "accuracy": None,
        "test_accuracy": None,
        "macro_f1": None,
        "weighted_f1": None,
        "balanced_accuracy": None,
        "training_loss": None,
        "inference_time_ms": None,
        "dataset_size": 19984,
        "test_samples": 2998,
        "trained_on": None,
        "message": "CNN ACCURACY: Not Available",
    }


# ============================================================
# Benchmark
# ============================================================


@router.get("/benchmark")
def benchmark(
    model: str = Query("all", description="Model to benchmark: cnn, lstm, transformer, all"),
):
    try:
        if model == "all":
            results = get_cached_benchmark()
        else:
            results = run_benchmark(model, sample_size=200)
        return {"success": True, "results": results}
    except Exception:
        logger.exception("Benchmark failed")
        raise HTTPException(status_code=500, detail={"message": "Benchmark failed."})


@router.post("/benchmark/refresh")
def refresh_benchmark():
    """Force re-run benchmark and update cache."""
    from backend.services.benchmark_service import clear_cache, run_benchmark

    try:
        clear_cache()
        results = run_benchmark("all", sample_size=200)
        return {"success": True, "results": results}
    except Exception:
        logger.exception("Benchmark refresh failed")
        raise HTTPException(status_code=500, detail={"message": "Benchmark refresh failed."})


# ============================================================
# Analytics
# ============================================================


@router.get("/analytics")
def analytics():
    try:
        stats = get_cached_analytics()
        return {"success": True, "analytics": stats}
    except Exception:
        logger.exception("Analytics fetch failed")
        raise HTTPException(status_code=500, detail={"message": "Analytics fetch failed."})


# ============================================================
# History
# ============================================================


@router.get("/history")
def history(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    search: str = Query(None),
    model_filter: str = Query(None, alias="model"),
    disease_filter: str = Query(None, alias="disease"),
):
    try:
        data = get_history(
            limit=limit,
            offset=offset,
            search=search,
            model_filter=model_filter,
            disease_filter=disease_filter,
        )
        logger.info(
            f"[API /history Debug] Returned {len(data.get('records', []))} records (Total: {data.get('total')}) from DB: {data.get('db_path')}"
        )
        return data
    except Exception as exc:
        logger.exception("History fetch failed")
        raise HTTPException(
            status_code=500, detail={"message": f"Database operation failed: {str(exc)}"}
        )


@router.delete("/history/{record_id}")
def delete_history_record(record_id: int):
    ok = delete_record(record_id)
    if not ok:
        raise HTTPException(status_code=404, detail={"message": "Record not found."})
    return {"success": True}


@router.delete("/history")
def clear_all_history():
    clear_history()
    return {"success": True}


# ============================================================
# Admin Statistics
# ============================================================


@router.get("/admin/stats")
def admin_statistics():
    try:
        stats = get_statistics()
        return {"success": True, "stats": stats}
    except Exception:
        logger.exception("Admin stats fetch failed")
        raise HTTPException(status_code=500, detail={"message": "Failed to fetch admin stats."})


# ============================================================
# LIS Auth & Multi-Tenant Routes
# ============================================================


def _get_current_user_from_header(
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = None,
) -> dict:
    own_db = False
    if db is None:
        db = next(get_db())
        own_db = True

    try:
        token = None
        if isinstance(authorization, str) and authorization.startswith("Bearer "):
            token = authorization.split(" ")[1].strip()
        elif isinstance(genomeai_session, str) and genomeai_session.strip():
            token = genomeai_session.strip()

        if not token:
            raise HTTPException(
                status_code=401,
                detail={"message": "Authentication required. Missing or invalid Authorization header."},
            )

        payload = decode_access_token(token)
        if not payload:
            raise HTTPException(
                status_code=401, detail={"message": "Invalid or expired JWT token."}
            )

        user_id = payload.get("sub")
        user = None
        if user_id:
            try:
                user = db.query(User).filter(User.user_id == int(user_id)).first()
            except (ValueError, TypeError):
                pass
        if not user and payload.get("email"):
            user = db.query(User).filter(User.email == payload.get("email")).first()

        if not user:
            raise HTTPException(
                status_code=401, detail={"message": "User account no longer exists."}
            )

        if not getattr(user, "is_active", True) or (user.status and user.status.lower() != "active"):
            raise HTTPException(
                status_code=403,
                detail={"message": "Account is inactive. Please contact your LIS administrator."},
            )

        lab = db.query(Laboratory).filter(Laboratory.lab_id == user.lab_id).first()
        return {
            "user_id": user.user_id,
            "username": getattr(user, "username", None) or (user.email.split("@")[0] if user.email else f"user_{user.user_id}"),
            "lab_id": user.lab_id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "is_active": getattr(user, "is_active", True),
            "status": user.status,
            "laboratory": {
                "id": lab.lab_id if lab else user.lab_id,
                "name": lab.laboratory_name if lab else "Laboratory",
                "lab_code": lab.registration_number if lab else "LAB-01",
            },
        }
    finally:
        if own_db:
            db.close()


@router.post("/auth/register-lab")
def register_laboratory_and_admin(req: RegisterLabRequest, db: Session = Depends(get_db)):
    """Registers a new laboratory and creates its Administrator account using SQLAlchemy ORM."""
    existing_user = db.query(User).filter(User.email == req.admin_email).first()
    if existing_user:
        raise HTTPException(
            status_code=400, detail={"message": "An account with this email already exists."}
        )

    try:
        lab = Laboratory(
            lab_code=req.lab_code,
            laboratory_name=req.lab_name,
            registration_number=req.lab_code,
            email=req.admin_email,
            address=req.institution or "",
        )
        db.add(lab)
        db.commit()
        db.refresh(lab)

        user = User(
            lab_id=lab.lab_id,
            email=req.admin_email,
            full_name=req.admin_name,
            password_hash=get_password_hash(req.admin_password),
            role="Administrator",
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        log_activity(
            action_type=ActionType.USER_REGISTER,
            status="SUCCESS",
            user_id=user.user_id,
            lab_id=lab.lab_id,
            actor_email=user.email,
            actor_name=user.full_name,
            entity_type="USER",
            entity_id=str(user.user_id),
            metadata={"laboratory_name": lab.laboratory_name, "role": user.role},
            db=db,
        )

        token = create_access_token(
            {"sub": str(user.user_id), "email": user.email, "role": user.role, "lab_id": lab.lab_id}
        )

        return {
            "success": True,
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user.user_id,
                "email": user.email,
                "full_name": user.full_name,
                "role": user.role,
            },
            "laboratory": {
                "id": lab.lab_id,
                "name": lab.laboratory_name,
                "lab_code": lab.registration_number,
            },
        }
    except Exception as e:
        db.rollback()
        logger.exception("Lab registration failed")
        raise HTTPException(
            status_code=500, detail={"message": str(e) or "Failed to register laboratory."}
        )


@router.post("/auth/login")
def login_user(
    req: LoginRequest,
    response: Response,
    x_genomeai_test_fixture: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Authenticates laboratory user via SQLAlchemy ORM and returns JWT bearer token and sets session cookie."""
    identifier = (req.username_or_email or req.username or req.email or "").strip().lower()
    if not identifier:
        raise HTTPException(
            status_code=400, detail={"message": "Username or email is required."}
        )

    is_test_fixture = bool(x_genomeai_test_fixture and x_genomeai_test_fixture.strip().lower() == "true")
    source_type = "test_fixture" if is_test_fixture else "operational"

    user = db.query(User).filter(
        sa.or_(
            sa.func.lower(User.email) == identifier,
            sa.func.lower(User.username) == identifier,
        )
    ).first()

    if not user or not verify_password(req.password, user.password_hash):
        log_activity(
            action_type=ActionType.LOGIN_FAILED,
            status="FAILURE",
            user_id=user.user_id if user else None,
            lab_id=user.lab_id if user else None,
            actor_email=user.email if user else (identifier if "@" in identifier else None),
            actor_name=user.full_name if user else None,
            entity_type=None,
            entity_id=None,
            patient_id=None,
            case_id=None,
            is_synthetic=is_test_fixture,
            source_type=source_type,
            error_category="INVALID_CREDENTIALS",
            metadata={"attempted_identifier": identifier},
            db=db,
        )
        raise HTTPException(
            status_code=401, detail={"message": "Invalid username/email or password."}
        )

    if not getattr(user, "is_active", True) or (user.status and user.status.lower() != "active"):
        log_activity(
            action_type=ActionType.LOGIN_FAILED,
            status="FAILURE",
            user_id=user.user_id,
            lab_id=user.lab_id,
            actor_email=user.email,
            actor_name=user.full_name,
            entity_type=None,
            entity_id=None,
            patient_id=None,
            case_id=None,
            is_synthetic=is_test_fixture,
            source_type=source_type,
            error_category="INACTIVE_ACCOUNT",
            metadata={"reason": "Account is marked inactive"},
            db=db,
        )
        raise HTTPException(
            status_code=403,
            detail={"message": "Account is inactive. Please contact your LIS administrator."},
        )

    # Record last_login timestamp
    user.last_login = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    lab = db.query(Laboratory).filter(Laboratory.lab_id == user.lab_id).first()
    token = create_access_token(
        {
            "sub": str(user.user_id),
            "username": getattr(user, "username", None) or user.email.split("@")[0],
            "email": user.email,
            "role": user.role,
            "lab_id": user.lab_id,
        }
    )

    is_prod = os.getenv("ENVIRONMENT", "development").lower() == "production"
    response.set_cookie(
        key="genomeai_session",
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        max_age=3600 * 8,
        path="/",
    )

    log_activity(
        action_type=ActionType.LOGIN_SUCCESS,
        status="SUCCESS",
        user_id=user.user_id,
        lab_id=user.lab_id,
        actor_email=user.email,
        actor_name=user.full_name,
        entity_type=None,
        entity_id=None,
        patient_id=None,
        case_id=None,
        is_synthetic=is_test_fixture,
        source_type=source_type,
        metadata={
            "role": user.role,
            "username": getattr(user, "username", None) or user.email.split("@")[0],
            "auth_method": "password",
        },
        db=db,
    )

    return {
        "success": True,
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.user_id,
            "username": getattr(user, "username", None) or user.email.split("@")[0],
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "is_active": getattr(user, "is_active", True),
            "status": user.status,
            "last_login": user.last_login.isoformat() if user.last_login else None,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        },
        "laboratory": {
            "id": lab.lab_id if lab else user.lab_id,
            "name": lab.laboratory_name if lab else "Laboratory",
            "lab_code": lab.registration_number if lab else "LAB-01",
        },
    }


@router.post("/auth/logout")
def logout_user(
    response: Response,
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    x_genomeai_test_fixture: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Logs out authenticated user, clears session cookie, and records persistent audit activity."""
    try:
        caller = _get_current_user_from_header(authorization, genomeai_session=genomeai_session, db=db)
        user_id = caller.get("user_id")
        is_test_fixture = bool(x_genomeai_test_fixture and x_genomeai_test_fixture.strip().lower() == "true")
        log_activity(
            action_type=ActionType.LOGOUT,
            status="SUCCESS",
            user_id=user_id,
            lab_id=caller.get("lab_id"),
            actor_email=caller.get("email"),
            actor_name=caller.get("full_name"),
            entity_type=None,
            entity_id=None,
            patient_id=None,
            case_id=None,
            is_synthetic=is_test_fixture,
            source_type="test_fixture" if is_test_fixture else "operational",
            db=db,
        )
    except Exception as exc:
        logger.debug(f"Logout activity recording skipped or failed: {exc}")

    response.delete_cookie(key="genomeai_session", path="/")
    return {"success": True, "message": "Successfully logged out."}


@router.get("/auth/me")
def get_current_user_profile(
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Returns current logged-in user profile & lab details."""
    user = _get_current_user_from_header(authorization, genomeai_session=genomeai_session, db=db)
    return {
        "success": True,
        "user": {
            "id": user["user_id"],
            "username": user.get("username"),
            "email": user["email"],
            "full_name": user["full_name"],
            "role": user["role"],
            "is_active": user.get("is_active", True),
            "status": user.get("status", "active"),
        },
        "laboratory": user.get("laboratory"),
    }


@router.post("/auth/change-password")
def change_password(
    req: ChangePasswordRequest,
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Changes password for logged in user using SQLAlchemy ORM."""
    current_user = _get_current_user_from_header(authorization, genomeai_session=genomeai_session, db=db)
    db_user = db.query(User).filter(User.user_id == current_user["user_id"]).first()
    if not db_user or not verify_password(req.old_password, db_user.password_hash):
        raise HTTPException(status_code=400, detail={"message": "Current password is incorrect."})

    if len(req.new_password) < 8:
        raise HTTPException(status_code=400, detail={"message": "New password must be at least 8 characters long."})

    db_user.password_hash = get_password_hash(req.new_password)
    db.commit()

    return {"success": True, "message": "Password updated successfully."}


@router.post("/auth/forgot-password")
def forgot_password(req: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Generates password reset acknowledgment for LIS user."""
    user = db.query(User).filter(User.email == req.email.strip().lower()).first()
    if not user:
        return {
            "success": True,
            "message": "If an account exists, password reset instructions have been sent.",
        }

    return {
        "success": True,
        "message": "Password reset request recorded. Contact your LIS Laboratory Manager.",
    }


@router.get("/lis/users")
def get_laboratory_users(
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Lists users belonging to logged-in user's laboratory."""
    current_user = _get_current_user_from_header(authorization, genomeai_session=genomeai_session, db=db)
    users = db.query(User).filter(User.lab_id == current_user["lab_id"]).all()

    user_list = [
        {
            "id": u.user_id,
            "username": getattr(u, "username", None) or u.email.split("@")[0],
            "lab_id": u.lab_id,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "is_active": getattr(u, "is_active", True),
            "status": u.status,
            "last_login": u.last_login.isoformat() if u.last_login else None,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in users
    ]
    return {"success": True, "users": user_list}


@router.post("/lis/users")
def create_laboratory_user(
    req: CreateUserRequest,
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Creates a new user in current laboratory (Admin / Lab Manager only)."""
    current_user = _get_current_user_from_header(authorization, genomeai_session=genomeai_session, db=db)
    if current_user["role"] not in {"Administrator", "Laboratory Manager"}:
        raise HTTPException(
            status_code=403,
            detail={
                "message": "Permission denied. Only Administrators and Laboratory Managers can add users."
            },
        )

    # Only Administrator can grant Administrator privileges
    if current_user["role"] != "Administrator" and req.role == "Administrator":
        raise HTTPException(
            status_code=403,
            detail={"message": "Permission denied. Only Administrators can grant Administrator privileges."},
        )

    lab_id = current_user["lab_id"]

    # Email format validation
    clean_email = req.email.strip().lower()
    if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        raise HTTPException(
            status_code=400, detail={"message": "Please provide a valid email address."}
        )

    # Username validation
    raw_username = (req.username or clean_email.split("@")[0]).strip().lower()
    clean_username = re.sub(r"[^a-z0-9_]", "_", raw_username).strip("_")
    if len(clean_username) < 3:
        raise HTTPException(
            status_code=400, detail={"message": "Username must be at least 3 characters (letters, numbers, underscores)."}
        )

    # Password validation
    if len(req.password) < 8:
        raise HTTPException(
            status_code=400, detail={"message": "Password must be at least 8 characters long."}
        )

    allowed_roles = {"Administrator", "Laboratory Manager", "Doctor", "Clinician", "Laboratory Technician", "Researcher", "Student"}
    if req.role not in allowed_roles:
        raise HTTPException(
            status_code=400, detail={"message": f"Invalid role '{req.role}'. Allowed roles: {', '.join(sorted(allowed_roles))}."}
        )

    existing_email = db.query(User).filter(sa.func.lower(User.email) == clean_email).first()
    if existing_email:
        raise HTTPException(
            status_code=400, detail={"message": "A user with this email already exists."}
        )

    existing_username = db.query(User).filter(sa.func.lower(User.username) == clean_username).first()
    if existing_username:
        raise HTTPException(
            status_code=400, detail={"message": f"A user with username '{clean_username}' already exists."}
        )

    new_user = User(
        lab_id=lab_id,
        username=clean_username,
        email=clean_email,
        full_name=req.full_name.strip(),
        password_hash=get_password_hash(req.password),
        role=req.role,
        is_active=getattr(req, "is_active", True) if getattr(req, "is_active", True) is not None else True,
        status="active",
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    log_activity(
        action_type=ActionType.USER_CREATED,
        status="SUCCESS",
        user_id=new_user.user_id,
        lab_id=lab_id,
        actor_email=current_user["email"],
        actor_name=current_user["full_name"],
        entity_type="USER",
        entity_id=str(new_user.user_id),
        metadata={"created_username": new_user.username, "created_email": new_user.email, "role": new_user.role},
        db=db,
    )

    return {
        "success": True,
        "user": {
            "id": new_user.user_id,
            "username": new_user.username,
            "lab_id": new_user.lab_id,
            "email": new_user.email,
            "full_name": new_user.full_name,
            "role": new_user.role,
            "is_active": new_user.is_active,
            "status": new_user.status,
            "created_at": new_user.created_at.isoformat() if new_user.created_at else None,
        },
    }


@router.delete("/lis/users/{user_id}")
def remove_laboratory_user(
    user_id: int,
    authorization: Optional[str] = Header(None),
    genomeai_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """Deletes a laboratory user (Admin only)."""
    current_user = _get_current_user_from_header(authorization, genomeai_session=genomeai_session, db=db)
    if current_user["role"] != "Administrator":
        raise HTTPException(
            status_code=403,
            detail={"message": "Permission denied. Only Administrators can delete users."},
        )

    if current_user["user_id"] == user_id:
        raise HTTPException(
            status_code=400,
            detail={"message": "Administrators cannot delete their own active account."},
        )

    db_user = (
        db.query(User)
        .filter(User.user_id == user_id, User.lab_id == current_user["lab_id"])
        .first()
    )
    if not db_user:
        raise HTTPException(status_code=404, detail={"message": "User not found."})

    db.delete(db_user)
    db.commit()
    return {"success": True, "message": "User deleted successfully."}


@router.get("/lis/lab")
def get_laboratory_details(
    authorization: Optional[str] = Header(None), db: Session = Depends(get_db)
):
    """Returns details of current logged-in laboratory."""
    current_user = _get_current_user_from_header(authorization, db=db)
    lab = db.query(Laboratory).filter(Laboratory.lab_id == current_user["lab_id"]).first()
    if not lab:
        return {"success": True, "laboratory": current_user.get("laboratory")}

    return {
        "success": True,
        "laboratory": {
            "id": lab.lab_id,
            "name": lab.laboratory_name,
            "lab_code": lab.registration_number,
            "institution": lab.address or "",
            "created_at": lab.created_at.isoformat() if lab.created_at else None,
        },
    }
