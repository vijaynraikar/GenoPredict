"""Regression tests for resolving patient-linked CNN results in case history."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

from backend.api.case_routes import _case_view_data
from backend.database.models import DNAAnalysis


def _case_and_db(patient_sample_id):
    analysis = SimpleNamespace(
        analysis_id="ANL-EXISTING-01",
        predicted_disease="Condition A",
        confidence_score=82.5,
        confidence_level="High",
        model_version="GenomeAI CNN v2.0",
        sequence_length=201,
        all_predictions="[]",
        probability_distribution="[]",
        blast_data="{}",
        dna_sequence="A" * 201,
        sample_id="SAM-LINKED-01",
    )
    patient = SimpleNamespace(
        patient_id="PAT-EXISTING-01",
        full_name="Existing Patient",
        dob=None,
        age=None,
        gender=None,
        sample_id=patient_sample_id,
        accession_number="ACC-EXISTING-01",
    )
    case = SimpleNamespace(
        snapshot_json=json.dumps({"workflow_type": "cnn", "analysis_id": analysis.analysis_id}),
        patient_id=patient.patient_id,
        patient=patient,
    )
    query = Mock()
    query.filter.return_value.first.return_value = analysis
    db = Mock()
    db.query.return_value = query
    return case, db, query


def _assert_analysis_lookup_is_scoped(query):
    clauses = [str(clause) for clause in query.filter.call_args.args]
    assert any("dna_analyses.analysis_id" in clause for clause in clauses)
    assert any("dna_analyses.lab_id" in clause for clause in clauses)
    assert any("dna_analyses.patient_id" in clause for clause in clauses)


def test_cnn_case_history_resolves_when_patient_sample_id_is_empty():
    case, db, query = _case_and_db(None)

    result = _case_view_data(case, lab_id=7, db=db)

    assert result["saved_result_available"] is True
    assert result["cnn_analysis"]["analysis_id"] == "ANL-EXISTING-01"
    db.query.assert_called_once_with(DNAAnalysis)
    query.filter.assert_called_once()
    _assert_analysis_lookup_is_scoped(query)


def test_cnn_case_history_resolves_when_patient_sample_id_changes():
    case, db, query = _case_and_db("SAM-UPDATED-99")

    result = _case_view_data(case, lab_id=7, db=db)

    assert result["saved_result_available"] is True
    assert result["cnn_analysis"]["sample_id"] == "SAM-LINKED-01"
    db.query.assert_called_once_with(DNAAnalysis)
    query.filter.assert_called_once()
    _assert_analysis_lookup_is_scoped(query)
