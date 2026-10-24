import numpy as np
import pytest

from backend.predictor import cnn_predictor
from backend.predictor import predictor as predictor_module


def test_predict_disease_uses_mocked_cnn_predict(monkeypatch):
    def fake_predict(tokens):
        return {
            "label": 1,
            "confidence": 0.91,
            "probabilities": [0.0, 0.91, 0.02, 0.01, 0.01, 0.01, 0.01, 0.01, 0.01, 0.01],
        }

    monkeypatch.setattr(predictor_module, "predict", fake_predict)

    sequence = "ATGCN" * 40 + "A"
    result = predictor_module.predict_disease(sequence)

    assert result["predicted_disease"] == "Hereditary Breast & Ovarian Cancer"
    assert result["confidence"] == 91.0
    assert result["confidence_level"] == "Very High"
    assert result["model"] == "CNN"
    assert result["sequence_length"] == 201
    assert len(result["all_predictions"]) == 10
    assert result["all_predictions"][0] == {
        "disease": "Hereditary Breast & Ovarian Cancer",
        "probability": 91.0,
    }
    assert result["all_predictions"][-1]["disease"] == "Healthy"


def test_cnn_does_not_generate_fallback_scores_when_model_is_unavailable(monkeypatch):
    monkeypatch.setattr(cnn_predictor, "get_model", lambda: False)

    with pytest.raises(RuntimeError, match="trained CNN model is unavailable"):
        cnn_predictor.predict(np.zeros((1, 201), dtype=np.int32))


def test_cnn_predict_returns_model_probabilities_without_applying_softmax_again(monkeypatch):
    expected = np.array([[0.05, 0.10, 0.15, 0.20, 0.10, 0.10, 0.05, 0.10, 0.05, 0.10]])

    class FakeModel:
        def __call__(self, tokens, training=False):
            return expected

    monkeypatch.setattr(cnn_predictor, "get_model", lambda: FakeModel())

    result = cnn_predictor.predict(np.zeros((1, 201), dtype=np.int32))

    np.testing.assert_allclose(result["matrix"], expected)
    np.testing.assert_allclose(result["probabilities"], expected[0])
    assert result["confidence"] == pytest.approx(0.20)


def test_confidence_is_the_averaged_model_probability_without_heuristic_override(monkeypatch):
    forward = np.array([[0.1, 0.2, 0.3, 0.1, 0.1, 0.05, 0.05, 0.05, 0.025, 0.025]])
    reverse = np.array([[0.2, 0.1, 0.1, 0.1, 0.1, 0.05, 0.05, 0.2, 0.05, 0.05]])
    outputs = iter((forward, reverse))

    def fake_predict(tokens):
        matrix = next(outputs)
        return {"matrix": matrix.tolist(), "probabilities": matrix[0].tolist()}

    monkeypatch.setattr(predictor_module, "predict", fake_predict)
    sequence = predictor_module.T2D_MOTIFS[0] + "A" * (201 - len(predictor_module.T2D_MOTIFS[0]))

    result = predictor_module.predict_disease(sequence)

    expected = (forward[0] + reverse[0]) / 2
    assert result["label"] == int(np.argmax(expected))
    assert result["confidence"] == round(float(np.max(expected)) * 100, 2)
    assert result["predicted_disease"] == predictor_module.get_disease(int(np.argmax(expected)))
    assert sum(item["probability"] for item in result["all_predictions"]) == pytest.approx(100, abs=0.02)
    assert result["all_predictions"][0]["probability"] == result["confidence"]
