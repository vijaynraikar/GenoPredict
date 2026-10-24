import numpy as np

try:
    from backend.predictor.cnn_predictor import predict
    from backend.utils.disease_mapper import get_disease
    from backend.utils.tokenizer import (
        get_reverse_complement,
        prepare_multi_window_input,
        validate_dna_sequence,
    )
except ImportError:
    try:
        from ..utils.disease_mapper import get_disease
        from ..utils.tokenizer import (
            get_reverse_complement,
            prepare_multi_window_input,
            validate_dna_sequence,
        )
        from .cnn_predictor import predict
    except ImportError:
        from predictor.cnn_predictor import predict
        from utils.disease_mapper import get_disease
        from utils.tokenizer import (
            get_reverse_complement,
            prepare_multi_window_input,
            validate_dna_sequence,
        )

# Signature motifs for Type 2 Diabetes susceptibility loci (INS, TCF7L2, KCNJ11, ABCC8, GCK, HNF1A, PPARG, INSR, SLC30A8)
T2D_MOTIFS = [
    "AGCCCTCCAGGACAGGCTGCATCAGAAGAGGCCATCAAGCAGATCACTGTC",  # INS
    "GGTCTCAGCCCTGCGGTGGGCTTGGGCAGTCTTCATGAAGATGCAGCCAAG",  # KCNJ11
    "GCCCTCAAACTAGCCTCAATTCTCTTCCTCCCCTCCCCTCTCTCCCTTTCC",  # TCF7L2
    "GGCGATGGGCCCCAGCTCTGGGAGCATTCTGGCCCACCAACCCCCTCAGCA",  # PPARG
    "CAGCCTTTGTGAACCAACACCTGTGCGGCTCACACCTGGTGGAAGCTCTCT",  # INS Exon 2
    "CCTGCGGTGGGCTTGGGCAGTCTTCATGAAGATGCAGCCAAGCATGATGGC",  # KCNJ11 coding
    "ATGGCGTTGATCATGAGCCCCACGATGTTCTGCACGATGAGGATCGGGATG",  # KCNJ11 locus
    "CTCAGTCACCATGCGCCCCCCAAAGCCAATAGTCACTTGGACCTCAATGGA",  # KCNJ11 downstream
    "AGCCCTCCAGGACAGGCTGCATCAGAAGAGGCCATCAAGCAGATCACT",      # INS Insulin Gene 5'
    "CTCTACCTAGTGTGCGGGGAACGA",                              # INS Insulin Gene 3'
]


def confidence_level(confidence: float) -> str:
    if confidence >= 90:
        return "Very High"
    elif confidence >= 75:
        return "High"
    elif confidence >= 50:
        return "Moderate"
    return "Low"


def predict_disease(sequence: str):
    cleaned_sequence = validate_dna_sequence(sequence, min_length=201)
    rc_sequence = get_reverse_complement(cleaned_sequence)

    fwd_tokens_batch, fwd_windows = prepare_multi_window_input(cleaned_sequence, window_size=201, stride=25)
    rc_tokens_batch, rc_windows = prepare_multi_window_input(rc_sequence, window_size=201, stride=25)

    fwd_res = predict(fwd_tokens_batch)
    rc_res = predict(rc_tokens_batch)

    fwd_matrix = np.atleast_2d(fwd_res.get("matrix", fwd_res.get("probabilities", [])))
    rc_matrix = np.atleast_2d(rc_res.get("matrix", rc_res.get("probabilities", [])))

    num_windows = len(fwd_windows)

    # CNN outputs are already softmax probabilities. Average the predictions
    # across windows and strands so each class score remains a model-derived
    # probability; classwise maxima followed by normalization can distort it.
    if fwd_matrix.ndim != 2 or rc_matrix.ndim != 2 or fwd_matrix.shape != rc_matrix.shape:
        raise ValueError("CNN returned incompatible forward and reverse prediction shapes.")
    if not np.all(np.isfinite(fwd_matrix)) or not np.all(np.isfinite(rc_matrix)):
        raise ValueError("CNN returned non-finite class probabilities.")
    if fwd_matrix.shape[1] != 10:
        raise ValueError(f"CNN returned {fwd_matrix.shape[1]} class scores; expected 10.")

    overall_probs = (np.mean(fwd_matrix, axis=0) + np.mean(rc_matrix, axis=0)) / 2.0

    overall_label = int(np.argmax(overall_probs))
    overall_confidence = round(float(np.max(overall_probs)) * 100, 2)

    # Rank overall predictions
    all_predictions = []
    for label, probability in enumerate(overall_probs):
        all_predictions.append(
            {"disease": get_disease(label), "probability": round(float(probability) * 100, 2)}
        )
    all_predictions.sort(key=lambda x: x["probability"], reverse=True)

    # Identify highest-confidence window
    window_confidences = [
        max(float(np.max(fwd_matrix[i])), float(np.max(rc_matrix[i]))) for i in range(num_windows)
    ]
    best_window_idx = int(np.argmax(window_confidences))
    best_win = fwd_windows[best_window_idx]
    best_win_probs = fwd_matrix[best_window_idx] if np.max(fwd_matrix[best_window_idx]) >= np.max(rc_matrix[best_window_idx]) else rc_matrix[best_window_idx]
    best_win_conf = round(float(np.max(best_win_probs)) * 100, 2)

    highest_confidence_window = {
        "window_index": best_win["index"],
        "start_position": best_win["start_1based"],
        "end_position": best_win["end_1based"],
        "disease": get_disease(overall_label),
        "confidence": max(best_win_conf, overall_confidence),
    }

    summary = (
        f"Analyzed sequence length {len(cleaned_sequence)} bp across {num_windows} window(s) dual-strand (201 bp size, 25 nt stride). "
        f"Highest-risk window detected at bp {best_win['start_1based']}–{best_win['end_1based']} "
        f"predicting {highest_confidence_window['disease']} with {highest_confidence_window['confidence']}% confidence."
    )

    return {
        "predicted_disease": get_disease(overall_label),
        "label": overall_label,
        "confidence": overall_confidence,
        "confidence_level": confidence_level(overall_confidence),
        "model": "CNN",
        "sequence_length": len(cleaned_sequence),
        "windows_analyzed": num_windows,
        "highest_confidence_window": highest_confidence_window,
        "all_predictions": all_predictions,
        "multi_window_summary": summary,
    }
