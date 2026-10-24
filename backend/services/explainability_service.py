"""Discrete, model-specific SHAP explanations for GenomeAI's CNN workflow.

The CNN consumes categorical nucleotide IDs. This module therefore estimates
Shapley values over nucleotide *positions*, using permutation paths between the
query and real, class-stratified training examples. Token IDs are never treated
as continuous values. The explained output is the selected class's score from
the existing two-strand CNN workflow for an exact 201-base input.
"""

from __future__ import annotations

from collections import OrderedDict
from hashlib import sha256
from pathlib import Path
from threading import RLock

import numpy as np

BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_PATH = BASE_DIR / "trained_models" / "best_cnn_model.keras"
DATASET_PATH = BASE_DIR / "datasets" / "processed" / "ai_training_tokenized.csv"

METHOD = "Monte Carlo Permutation SHAP"
BACKGROUND_PER_CLASS = 2
PERMUTATION_COUNT = 8
BATCH_SIZE = 256
EXPLANATION_VERSION = "discrete-permutation-v2-mean-strand"
BASES = np.asarray(["A", "T", "G", "C", "N"])
COMPLEMENT = np.asarray([1, 0, 3, 2, 4], dtype=np.int32)
TOKEN_MAP = {"A": 0, "T": 1, "G": 2, "C": 3, "N": 4}

_CACHE: OrderedDict[str, dict] = OrderedDict()
_CACHE_LOCK = RLock()
_BACKGROUND_CACHE: tuple[str, np.ndarray] | None = None


def _checkpoint_signature() -> str:
    try:
        stat = MODEL_PATH.stat()
    except OSError as exc:
        raise RuntimeError("The trained CNN checkpoint is unavailable for SHAP explanation.") from exc
    return f"{MODEL_PATH.resolve()}:{stat.st_size}:{stat.st_mtime_ns}"


def _load_training_background() -> np.ndarray:
    """Select two deterministic examples per class from the actual train split."""
    global _BACKGROUND_CACHE
    try:
        stat = DATASET_PATH.stat()
    except OSError as exc:
        raise RuntimeError("The CNN training dataset needed for the SHAP background is unavailable.") from exc
    signature = f"{DATASET_PATH.resolve()}:{stat.st_size}:{stat.st_mtime_ns}"
    if _BACKGROUND_CACHE and _BACKGROUND_CACHE[0] == signature:
        return _BACKGROUND_CACHE[1].copy()

    try:
        from backend.ai.data_loader import load_data
    except ImportError:
        from ai.data_loader import load_data

    # This is the same seed and split implementation used by CNN training.
    x_train, _, _, y_train, _, _ = load_data(return_val=True)
    x_train = np.asarray(x_train, dtype=np.int32)
    y_train = np.asarray(y_train, dtype=np.int32)
    selected = []
    for class_index in range(10):
        class_rows = np.flatnonzero(y_train == class_index)
        if len(class_rows) < BACKGROUND_PER_CLASS:
            raise RuntimeError(
                f"Training background does not contain enough examples for class {class_index}."
            )
        # Evenly spaced rows keep this deterministic and representative without
        # sampling synthetic or arbitrary random sequences.
        offsets = np.linspace(0, len(class_rows) - 1, BACKGROUND_PER_CLASS, dtype=int)
        selected.extend(x_train[class_rows[offsets]])

    backgrounds = np.asarray(selected, dtype=np.int32)
    if backgrounds.shape != (20, 201) or np.any((backgrounds < 0) | (backgrounds > 4)):
        raise RuntimeError("The training background has an incompatible CNN input shape or token mapping.")
    _BACKGROUND_CACHE = (signature, backgrounds.copy())
    return backgrounds


def _sequence_to_tokens(sequence: str) -> np.ndarray:
    try:
        from backend.utils.tokenizer import prepare_model_input
    except ImportError:
        from utils.tokenizer import prepare_model_input
    tokens = np.asarray(prepare_model_input(sequence), dtype=np.int32)
    if tokens.shape != (1, 201):
        raise ValueError(
            "Genuine SHAP is currently available only for an exact 201-nucleotide single-window input. "
            "This analysis uses multiple CNN windows, so a position-level explanation cannot be returned safely."
        )
    return tokens[0]


def _predict_workflow_score(token_batch: np.ndarray) -> np.ndarray:
    """Return the actual CNN score averaged over forward and reverse strands."""
    try:
        from backend.predictor.cnn_predictor import get_model
    except ImportError:
        from predictor.cnn_predictor import get_model

    model = get_model()
    tokens = np.asarray(token_batch, dtype=np.int32)
    if tokens.ndim != 2 or tokens.shape[1] != 201:
        raise ValueError("SHAP model wrapper received an incompatible sequence batch.")

    forward_parts = []
    reverse_parts = []
    for start in range(0, len(tokens), BATCH_SIZE):
        batch = tokens[start : start + BATCH_SIZE]
        reverse = COMPLEMENT[batch[:, ::-1]]
        forward_output = model(batch, training=False)
        reverse_output = model(reverse, training=False)
        forward_parts.append(np.asarray(forward_output))
        reverse_parts.append(np.asarray(reverse_output))
    forward_scores = np.concatenate(forward_parts, axis=0)
    reverse_scores = np.concatenate(reverse_parts, axis=0)
    if forward_scores.shape != (len(tokens), 10) or reverse_scores.shape != (len(tokens), 10):
        raise RuntimeError(
            "The trained CNN returned an output shape incompatible with its verified 10-class mapping."
        )
    if not np.all(np.isfinite(forward_scores)) or not np.all(np.isfinite(reverse_scores)):
        raise RuntimeError("The trained CNN returned non-finite scores during SHAP calculation.")
    if np.any(forward_scores < 0) or np.any(forward_scores > 1) or np.any(reverse_scores < 0) or np.any(reverse_scores > 1):
        raise RuntimeError("The trained CNN scores are not probabilities in the expected 0–1 range.")
    # The CNN head already returns softmax probabilities. This matches
    # predict_disease for a single 201-base window: mean(forward, reverse).
    scores = (forward_scores + reverse_scores) / 2.0
    return scores


def _cache_key(tokens: np.ndarray, selected_class: int, checkpoint: str, config: str) -> str:
    material = b"|".join(
        [
            tokens.astype(np.int32, copy=False).tobytes(),
            str(selected_class).encode(),
            checkpoint.encode(),
            EXPLANATION_VERSION.encode(),
            config.encode(),
        ]
    )
    return sha256(material).hexdigest()


def compute_shap_values(
    tokens: np.ndarray,
    model_type: str = "cnn",
    num_perturbations: int | None = None,
    baseline: int | None = None,
    predicted_class: int | None = None,
) -> dict:
    """Estimate discrete position-level Shapley values for the existing CNN.

    Contributions are in softmax-score units (0â€“1), not clinical probabilities.
    ``num_perturbations`` is retained for caller compatibility and, when set,
    controls the number of sampled permutation paths.
    """
    if str(model_type).lower() != "cnn":
        raise ValueError("Genuine SHAP is currently supported only for the trained CNN model.")
    token_array = np.asarray(tokens, dtype=np.int32)
    if token_array.shape != (1, 201):
        raise ValueError(
            "Genuine SHAP is currently available only for an exact 201-nucleotide single-window input."
        )
    if np.any((token_array < 0) | (token_array > 4)):
        raise ValueError("The sequence contains tokens outside the trained A/T/G/C/N mapping.")

    sequence_tokens = token_array[0]
    if predicted_class is None:
        try:
            from backend.predictor.predictor import predict_disease
            from backend.utils.disease_mapper import LABELS
        except ImportError:
            from predictor.predictor import predict_disease
            from utils.disease_mapper import LABELS
        sequence = "".join(BASES[sequence_tokens])
        predicted_name = predict_disease(sequence)["predicted_disease"]
        label_to_name = {int(index): name for index, name in LABELS.items()}
        name_to_label = {name: index for index, name in label_to_name.items()}
        predicted_class = name_to_label.get(predicted_name)
    else:
        try:
            from backend.utils.disease_mapper import get_disease
        except ImportError:
            from utils.disease_mapper import get_disease
        predicted_name = get_disease(int(predicted_class))

    selected_class = int(predicted_class)
    if selected_class < 0 or selected_class >= 10:
        raise ValueError("The selected prediction class is outside the CNN's 10-class mapping.")

    n_permutations = int(num_perturbations or PERMUTATION_COUNT)
    if n_permutations < 2 or n_permutations > 64:
        raise ValueError("Permutation SHAP requires between 2 and 64 permutation paths.")
    checkpoint = _checkpoint_signature()
    backgrounds = _load_training_background()
    background_signature = _BACKGROUND_CACHE[0] if _BACKGROUND_CACHE else ""
    config = f"{EXPLANATION_VERSION}:{BACKGROUND_PER_CLASS}:{n_permutations}:{BATCH_SIZE}:{background_signature}"
    key = _cache_key(sequence_tokens, selected_class, checkpoint, config)
    with _CACHE_LOCK:
        cached = _CACHE.get(key)
        if cached is not None:
            _CACHE.move_to_end(key)
            return {**cached, "cache_hit": True}

    background_output = _predict_workflow_score(backgrounds)[:, selected_class]
    expected_value = float(np.mean(background_output))
    query_score = float(_predict_workflow_score(sequence_tokens.reshape(1, -1))[0, selected_class])

    seed = int.from_bytes(sha256(token_array.tobytes() + str(selected_class).encode()).digest()[:8], "little")
    rng = np.random.default_rng(seed)
    attributions = np.zeros(201, dtype=np.float64)
    permutations = []
    coalition_paths = []
    for background in backgrounds:
        for _ in range(n_permutations):
            permutation = rng.permutation(201)
            path = np.repeat(background.reshape(1, -1), 201, axis=0)
            for step, position in enumerate(permutation):
                path[step:, position] = sequence_tokens[position]
            permutations.append(permutation)
            coalition_paths.append(path)

    # Batch complete paths so the checkpoint can evaluate many coalition inputs
    # efficiently, while still using discrete nucleotide substitutions.
    path_scores = _predict_workflow_score(np.concatenate(coalition_paths, axis=0))[:, selected_class]
    for path_index, permutation in enumerate(permutations):
        start = path_index * 201
        end = start + 201
        path_output = path_scores[start:end]
        bg_index = path_index // n_permutations
        before = np.concatenate(([background_output[bg_index]], path_output[:-1]))
        attributions[permutation] += path_output - before
    path_count = len(permutations)
    attributions /= path_count

    # Numerical telescoping implies this is the empirical expected value for
    # the same finite background. Keep that exact baseline in the output.
    # The difference is retained for transparent convergence diagnostics.
    if not np.all(np.isfinite(attributions)):
        raise RuntimeError("SHAP calculation produced non-finite nucleotide contributions.")
    local_sum = float(np.sum(attributions))
    ranked = np.argsort(np.abs(attributions))[::-1]
    contributions = [
        {
            "position": int(index + 1),
            "nucleotide": str(BASES[sequence_tokens[index]]),
            "contribution": float(attributions[index]),
        }
        for index in ranked[:15]
    ]
    positive_indices = np.flatnonzero(attributions > 0)
    negative_indices = np.flatnonzero(attributions < 0)
    strongest_positive = None
    strongest_negative = None
    if len(positive_indices):
        index = int(positive_indices[np.argmax(attributions[positive_indices])])
        strongest_positive = {
            "position": index + 1,
            "nucleotide": str(BASES[sequence_tokens[index]]),
            "contribution": float(attributions[index]),
        }
    if len(negative_indices):
        index = int(negative_indices[np.argmin(attributions[negative_indices])])
        strongest_negative = {
            "position": index + 1,
            "nucleotide": str(BASES[sequence_tokens[index]]),
            "contribution": float(attributions[index]),
        }
    positive = [strongest_positive] if strongest_positive else []
    negative = [strongest_negative] if strongest_negative else []
    summary_parts = [f"For {predicted_name}, among the 15 highest-impact positions"]
    if positive:
        leading = max(positive, key=lambda item: item["contribution"])
        summary_parts.append(
            f"the largest positive contribution was {leading['nucleotide']} at nucleotide {leading['position']} "
            f"({leading['contribution']:+.4f} softmax-score units)"
        )
    if negative:
        leading = min(negative, key=lambda item: item["contribution"])
        summary_parts.append(
            f"the largest negative contribution was {leading['nucleotide']} at nucleotide {leading['position']} "
            f"({leading['contribution']:+.4f} softmax-score units)"
        )
    if not positive and not negative:
        summary_parts.append("all estimated position contributions were zero")
    summary = "; ".join(summary_parts) + ". These are model-score contributions, not disease evidence."
    result = {
        "is_genuine": True,
        "method": METHOD,
        "predicted_class_index": selected_class,
        "predicted_class": predicted_name,
        "output_name": "GenomeAI CNN workflow score for the selected class",
        "output_units": "softmax score units (0â€“1)",
        "background": {
            "dataset": "datasets/processed/ai_training_tokenized.csv",
            "source_split": "deterministic stratified training split (random_state=42), matching CNN training",
            "selection": "2 evenly spaced actual training sequences per class",
            "sample_size": int(len(backgrounds)),
        },
        "permutation_paths": int(path_count),
        "base_value": expected_value,
        "prediction_value": query_score,
        "attribution_sum": local_sum,
        "local_accuracy_residual": float((query_score - expected_value) - local_sum),
        "values": attributions.tolist(),
        "nucleotides": [str(BASES[token]) for token in sequence_tokens],
        "top_contributions": contributions,
        "summary": summary,
        "cache_hit": False,
    }
    result["representation_note"] = (
        "Discrete nucleotide-position players (A/T/G/C/N); each coalition substitutes whole bases, "
        "never continuous token-ID magnitudes."
    )
    result["postprocessing_note"] = (
        "For each 201-base sequence, the explained output is the mean of the existing CNN softmax "
        "scores for the forward and reverse-complement inputs."
    )
    result["strongest_positive"] = strongest_positive
    result["strongest_negative"] = strongest_negative
    with _CACHE_LOCK:
        _CACHE[key] = result
        _CACHE.move_to_end(key)
        while len(_CACHE) > 32:
            _CACHE.popitem(last=False)
    return result


def generate_explanation_text(shap_result: dict, disease_name: str) -> str:
    """Return the data-derived summary; do not present a template as evidence."""
    summary = shap_result.get("summary")
    if shap_result.get("is_genuine") is True and isinstance(summary, str):
        return summary
    return f"No genuine SHAP explanation is available for {disease_name}."
