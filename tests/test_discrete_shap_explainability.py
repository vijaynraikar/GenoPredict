import numpy as np
import pytest

from backend.services import explainability_service as service
from backend.utils.tokenizer import prepare_model_input

_ORIGINAL_WORKFLOW_SCORE = service._predict_workflow_score


def _sequence():
    return ("ATGC" * 50) + "A"


def _fake_score(batch):
    """A deterministic categorical score function used for wrapper tests."""
    rows = np.asarray(batch, dtype=np.int32)
    a_fraction = np.mean(rows == 0, axis=1)
    c_fraction = np.mean(rows == 3, axis=1)
    out = np.zeros((len(rows), 10), dtype=np.float64)
    out[:, 7] = 0.2 + 0.5 * a_fraction - 0.2 * c_fraction
    out[:, 2] = 0.3
    return out


@pytest.fixture(autouse=True)
def _clear_cache(monkeypatch):
    with service._CACHE_LOCK:
        service._CACHE.clear()
    monkeypatch.setattr(service, "_checkpoint_signature", lambda: "test-checkpoint-v1")
    backgrounds = np.tile(np.array([0, 1, 2, 3, 4], dtype=np.int32), (20, 41))[:, :201]
    monkeypatch.setattr(service, "_load_training_background", lambda: backgrounds.copy())
    monkeypatch.setattr(service, "_predict_workflow_score", _fake_score)


def test_preprocessing_uses_existing_integer_mapping_and_single_window_shape():
    tokens = prepare_model_input(_sequence())
    assert tokens.shape == (1, 201)
    assert tokens[0, :5].tolist() == [0, 1, 2, 3, 0]
    assert tokens.dtype == np.int32


def test_shap_output_has_selected_class_signed_values_positions_and_repeatable_cache():
    tokens = prepare_model_input(_sequence())
    first = service.compute_shap_values(tokens, predicted_class=7, num_perturbations=2)
    second = service.compute_shap_values(tokens, predicted_class=7, num_perturbations=2)

    assert first["is_genuine"] is True
    assert first["method"] == "Monte Carlo Permutation SHAP"
    assert first["predicted_class_index"] == 7
    assert first["predicted_class"] == "Type 2 Diabetes"
    assert len(first["values"]) == 201
    assert all(np.isfinite(value) for value in first["values"])
    assert len(first["top_contributions"]) == 15
    assert all(1 <= item["position"] <= 201 for item in first["top_contributions"])
    assert any(item["contribution"] > 0 for item in first["top_contributions"])
    assert any(item["contribution"] < 0 for item in first["top_contributions"])
    assert first["strongest_positive"]["contribution"] == max(first["values"])
    assert first["strongest_negative"]["contribution"] == min(first["values"])
    assert "Discrete nucleotide-position players" in first["representation_note"]
    assert first["background"]["sample_size"] == 20
    assert first["local_accuracy_residual"] == pytest.approx(0.0, abs=1e-10)
    assert first["values"] == second["values"]
    assert second["cache_hit"] is True


def test_cache_is_separated_by_checkpoint_and_explanation_configuration(monkeypatch):
    tokens = prepare_model_input(_sequence())
    first = service.compute_shap_values(tokens, predicted_class=7, num_perturbations=2)
    assert first["cache_hit"] is False

    monkeypatch.setattr(service, "_checkpoint_signature", lambda: "test-checkpoint-v2")
    changed_checkpoint = service.compute_shap_values(tokens, predicted_class=7, num_perturbations=2)
    changed_configuration = service.compute_shap_values(tokens, predicted_class=7, num_perturbations=3)
    assert changed_checkpoint["cache_hit"] is False
    assert changed_configuration["cache_hit"] is False


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"model_type": "transformer"}, "only for the trained CNN"),
        ({"predicted_class": 10}, "outside the CNN's 10-class mapping"),
        ({"num_perturbations": 65, "predicted_class": 0}, "between 2 and 64"),
    ],
)
def test_unsupported_model_class_or_configuration_fails_clearly(kwargs, message):
    tokens = prepare_model_input(_sequence())
    with pytest.raises(ValueError, match=message):
        service.compute_shap_values(tokens, **kwargs)


def test_multiwindow_input_is_not_silently_truncated_for_explanation():
    tokens = prepare_model_input(_sequence())
    multiwindow_tokens = np.repeat(tokens, 2, axis=0)
    with pytest.raises(ValueError, match="exact 201-nucleotide"):
        service.compute_shap_values(multiwindow_tokens, predicted_class=0)


def test_missing_checkpoint_is_a_specific_unavailable_error(monkeypatch):
    tokens = prepare_model_input(_sequence())

    def missing_checkpoint():
        raise RuntimeError("The trained CNN checkpoint is unavailable for SHAP explanation.")

    monkeypatch.setattr(service, "_checkpoint_signature", missing_checkpoint)
    with pytest.raises(RuntimeError, match="checkpoint is unavailable"):
        service.compute_shap_values(tokens, predicted_class=0)


def test_workflow_score_uses_forward_reverse_mean_without_postprocessing(monkeypatch):
    class FakeModel:
        def __call__(self, tokens, training=False):
            rows = np.asarray(tokens)
            outputs = np.zeros((len(rows), 10), dtype=np.float64)
            forward = rows[:, 0] == 0
            outputs[forward, 0] = 0.2
            outputs[forward, 2] = 0.8
            outputs[~forward, 0] = 0.6
            outputs[~forward, 2] = 0.4
            return outputs

    monkeypatch.setattr("backend.predictor.cnn_predictor.get_model", lambda: FakeModel())
    monkeypatch.setattr(service, "_predict_workflow_score", _ORIGINAL_WORKFLOW_SCORE)
    tokens = np.zeros((1, 201), dtype=np.int32)

    score = service._predict_workflow_score(tokens)

    assert score.shape == (1, 10)
    assert score[0, 0] == pytest.approx(0.4)
    assert score[0, 2] == pytest.approx(0.6)
    assert np.sum(score[0]) == pytest.approx(1.0)

