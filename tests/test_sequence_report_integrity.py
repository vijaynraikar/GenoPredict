from backend.services import report_generator


class TextCaptureCanvas:
    def __init__(self, *_args, **_kwargs):
        self.drawn_text = []

    def __getattr__(self, name):
        def capture(*args, **_kwargs):
            if name in {"drawString", "drawRightString"} and len(args) > 2:
                self.drawn_text.append(str(args[2]))
        return capture


def _build_report_text(monkeypatch, sequence, result, patient=None):
    canvas = TextCaptureCanvas()
    class FakeReportLab:
        Canvas = staticmethod(lambda *_args, **_kwargs: canvas)

    monkeypatch.setattr(
        report_generator,
        "_get_reportlab",
        lambda: (FakeReportLab, (612, 792), lambda color: color, lambda text, _font, size: len(text) * size / 2),
    )
    report_generator.ReportBuilder(sequence, result, patient).generate()
    return "\n".join(canvas.drawn_text)


def test_report_uses_analysis_fields_and_shows_unavailable_reference(monkeypatch):
    text = _build_report_text(
        monkeypatch,
        "ATGC" * 51,
        {
            "analysis_id": "ANL-TEST",
            "predicted_disease": "Healthy",
            "confidence": 65.45,
            "model": "CNN",
            "all_predictions": [{"disease": "Healthy", "probability": 65.45}],
            "uploaded_filename": "patient-sequence.fasta",
            "sequence_reference_status": {"available": False, "reason": "No verified locus"},
        },
        {"patient_id": "PAT-TEST-1", "full_name": "Test Patient"},
    )
    assert "patient-sequence.fasta" in text
    assert "Test Patient" in text and "PAT-TEST-1" in text
    assert "Healthy" in text and "65.45%" in text
    assert "Reference comparison unavailable" in text
    assert "No verified locus" in text
    assert "Anonymous Patient" not in text


def test_report_lists_only_verified_reference_differences(monkeypatch):
    text = _build_report_text(
        monkeypatch,
        "ATGC" * 51,
        {
            "predicted_disease": "Healthy",
            "confidence": 65,
            "model": "CNN",
            "all_predictions": [],
            "sequence_reference": {
                "verified": True,
                "alignment_verified": True,
                "source": "Local GRCh38 reference test fixture",
                "sequence": "ATGC" * 51,
                "assembly": "GRCh38.p14",
                "chromosome": "chr1",
                "start_position": 100,
                "end_position": 303,
                "strand": "+",
                "identity_percent": 99.5,
                "query_coverage_percent": 100,
                "verified_variants": [{"position": 150, "reference": "A", "alternate": "G"}],
            },
        },
    )
    assert "Local GRCh38 reference test fixture" in text
    assert "chr1:150  A → G" in text
    assert "Sequence differences alone do not establish disease causation." in text


def test_report_generates_a_real_pdf():
    pdf = report_generator.generate_prediction_report_pdf(
        "ATGC" * 51,
        {
            "predicted_disease": "Healthy",
            "confidence": 65.45,
            "model": "CNN",
            "all_predictions": [{"disease": "Healthy", "probability": 65.45}],
            "uploaded_filename": "uploaded-sequence.fasta",
            "sequence_reference_status": {"available": False, "reason": "No verified match"},
        },
        {"patient_id": "PAT-TEST-1", "full_name": "Test Patient"},
    )
    assert pdf.startswith(b"%PDF-")
    assert len(pdf) > 1000
