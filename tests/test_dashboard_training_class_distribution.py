import csv
import json
from collections import Counter
from pathlib import Path

from backend.utils.disease_mapper import LABELS


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "datasets" / "processed" / "ai_training_tokenized.csv"
FRONTEND_COUNTS = ROOT / "frontend" / "src" / "data" / "cnnTrainingClassCounts.json"


def test_dashboard_training_distribution_matches_authoritative_dataset():
    counts = Counter()
    with DATASET.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            counts[int(row["Label"])] += 1

    expected_counts = {
        0: 5000,
        1: 9559,
        2: 1572,
        3: 440,
        4: 248,
        5: 148,
        6: 300,
        7: 1438,
        8: 988,
        9: 291,
    }
    expected_names = {
        0: "Healthy",
        1: "Hereditary Breast & Ovarian Cancer",
        2: "Breast Cancer",
        3: "Lung Cancer",
        4: "Alzheimer's Disease",
        5: "Parkinson's Disease",
        6: "Leukemia",
        7: "Type 2 Diabetes",
        8: "Ovarian Cancer",
        9: "Colorectal Cancer",
    }

    assert len(LABELS) == 10
    assert LABELS == expected_names
    assert dict(counts) == expected_counts
    assert sum(counts.values()) == 19_984

    fallback = json.loads(FRONTEND_COUNTS.read_text(encoding="utf-8"))
    assert fallback["sample_count"] == sum(counts.values())
    assert fallback["class_counts"] == {str(index): counts[index] for index in range(10)}

    displayed_percentages = [round(counts[index] / sum(counts.values()) * 100, 1) for index in range(10)]
    assert abs(sum(displayed_percentages) - 99.9) < 1e-9
    assert abs(sum(displayed_percentages) - 100.0) <= 0.2
