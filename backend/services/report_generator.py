"""Concise PDF reports for GenomeAI DNA sequence predictions."""

from __future__ import annotations

from io import BytesIO
import math
import logging

logger = logging.getLogger(__name__)


def _get_reportlab():
    try:
        from reportlab.lib.colors import HexColor
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfbase.pdfmetrics import stringWidth
        from reportlab.pdfgen import canvas

        return canvas, letter, HexColor, stringWidth
    except ImportError:
        logger.error("ReportLab is not installed.")
        raise


def _safe_probability(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and 0 <= number <= 100 else None


class ReportBuilder:
    """Build a compact report using only data present in the prediction result."""

    def __init__(
        self,
        sequence: str,
        result: dict,
        patient_details: dict | None = None,
    ):
        self.sequence = str(sequence or "").strip().upper()
        self.result = result if isinstance(result, dict) else {}
        self.patient_details = patient_details if isinstance(patient_details, dict) else {}

        self.canvas_module, self.page_size, self.HexColor, self.stringWidth = _get_reportlab()
        self.buffer = BytesIO()
        self.pdf = self.canvas_module.Canvas(self.buffer, pagesize=self.page_size)
        self.page_width, self.page_height = self.page_size
        self.margin = 48
        self.y = self.page_height - 50
        self.page_num = 1
        self.primary = self.HexColor("#0F4C81")
        self.accent = self.HexColor("#0D9488")
        self.text = self.HexColor("#0F172A")
        self.muted = self.HexColor("#64748B")
        self.line = self.HexColor("#CBD5E1")
        self.pale = self.HexColor("#F1F5F9")

    def _new_page(self):
        self._footer()
        self.pdf.showPage()
        self.page_num += 1
        self.y = self.page_height - 50

    def _ensure(self, height):
        if self.y - height < 55:
            if self.page_num < 2:
                self._new_page()
            else:
                return False
        return True

    def _header(self):
        self.pdf.setFillColor(self.primary)
        self.pdf.setFont("Helvetica-Bold", 19)
        self.pdf.drawString(self.margin, self.page_height - 43, "GenomeAI")
        self.pdf.setFillColor(self.muted)
        self.pdf.setFont("Helvetica", 9)
        self.pdf.drawString(self.margin, self.page_height - 58, "DNA Sequence Prediction Report")
        self.pdf.setStrokeColor(self.line)
        self.pdf.line(self.margin, self.page_height - 68, self.page_width - self.margin, self.page_height - 68)

    def _footer(self):
        self.pdf.setStrokeColor(self.line)
        self.pdf.line(self.margin, 40, self.page_width - self.margin, 40)
        self.pdf.setFillColor(self.muted)
        self.pdf.setFont("Helvetica", 7.5)
        self.pdf.drawString(self.margin, 28, "GenomeAI | Model confidence is not clinical disease probability")
        self.pdf.drawRightString(self.page_width - self.margin, 28, f"Page {self.page_num}")

    def _section(self, title):
        if not self._ensure(26):
            return False
        self.pdf.setFillColor(self.primary)
        self.pdf.setFont("Helvetica-Bold", 10)
        self.pdf.drawString(self.margin, self.y, title.upper())
        self.y -= 6
        self.pdf.setStrokeColor(self.accent)
        self.pdf.setLineWidth(1)
        self.pdf.line(self.margin, self.y, self.page_width - self.margin, self.y)
        self.y -= 15
        return True

    def _wrap(self, value, width, font="Helvetica", size=8.5):
        value = " ".join(str(value).split())
        words = value.split(" ") if value else []
        lines, current = [], ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if self.stringWidth(candidate, font, size) <= width:
                current = candidate
            elif current:
                lines.append(current)
                current = word
            else:
                lines.append(word)
        if current:
            lines.append(current)
        return lines

    def _text_block(self, value, max_lines=4, size=8.5, color=None, line_height=11):
        lines = self._wrap(value, self.page_width - 2 * self.margin, size=size)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            while lines[-1] and self.stringWidth(lines[-1] + "...", "Helvetica", size) > self.page_width - 2 * self.margin:
                lines[-1] = lines[-1][:-1]
            lines[-1] += "..."
        height = len(lines) * line_height
        if not self._ensure(height):
            return
        self.pdf.setFillColor(color or self.text)
        self.pdf.setFont("Helvetica", size)
        for line in lines:
            self.pdf.drawString(self.margin, self.y, line)
            self.y -= line_height

    def _info_row(self, label, value):
        self.pdf.setFont("Helvetica-Bold", 8.5)
        self.pdf.setFillColor(self.muted)
        self.pdf.drawString(self.margin, self.y, label)
        self.pdf.setFont("Helvetica", 8.5)
        self.pdf.setFillColor(self.text)
        self.pdf.drawString(self.margin + 112, self.y, str(value))

    @staticmethod
    def _report_date(value):
        if value is None:
            return None
        if hasattr(value, "strftime"):
            return value.strftime("%Y-%m-%d")
        value = str(value).strip()
        return value or None

    def _render_reference_comparison(self):
        status = self.result.get("sequence_reference_status")
        if isinstance(status, dict) and status.get("available") is False:
            if self._section("Sequence Reference Comparison"):
                self._text_block("Reference comparison unavailable", max_lines=1)
                reason = status.get("reason")
                if reason:
                    self._text_block(str(reason), max_lines=3)

        reference = self.result.get("sequence_reference")
        if not isinstance(reference, dict):
            return
        if not (reference.get("verified") or reference.get("alignment_verified") or reference.get("source")):
            return
        if not self._section("Sequence Reference Comparison"):
            return

        source = reference.get("source")
        if source:
            self._info_row("Reference source", str(source)[:90])
            self.y -= 14
        assembly = reference.get("assembly")
        if assembly:
            self._info_row("Assembly", str(assembly))
            self.y -= 14
        chromosome = reference.get("chromosome")
        start = reference.get("start_position")
        end = reference.get("end_position")
        locus = ""
        if chromosome and start is not None and end is not None:
            locus = f"{chromosome}:{start}-{end}"
        elif chromosome and start is not None:
            locus = f"{chromosome}:{start}"
        if locus:
            self._info_row("Reference locus", locus)
            self.y -= 14
        identity = _safe_probability(reference.get("identity_percent"))
        if identity is not None:
            self._info_row("Alignment identity", f"{identity:.2f}%")
            self.y -= 14
        coverage = _safe_probability(reference.get("query_coverage_percent"))
        if coverage is not None:
            self._info_row("Query coverage", f"{coverage:.2f}%")
            self.y -= 14

        verified_variants = reference.get("verified_variants")
        if isinstance(verified_variants, list) and verified_variants:
            self._text_block("Verified sequence differences:", max_lines=1)
            for item in verified_variants[:10]:
                if not isinstance(item, dict):
                    continue
                position = item.get("position")
                ref = item.get("reference")
                alt = item.get("alternate")
                if position is not None and ref and alt:
                    item_locus = f"{chromosome}:{position}" if chromosome else str(position)
                    if not self._ensure(11):
                        break
                    self.pdf.setFillColor(self.text)
                    self.pdf.setFont("Helvetica", 8.5)
                    self.pdf.drawString(self.margin, self.y, f"{item_locus}  {ref} \u2192 {alt}")
                    self.y -= 11

        self._text_block(
            "Sequence differences alone do not establish disease causation.",
            max_lines=2,
            size=8,
        )

    def _render_evidence(self):
        evidence = self.result.get("evidence")
        if not isinstance(evidence, dict) or not evidence:
            return
        if not self._section("Genomic Evidence"):
            return
        for label, key in (
            ("Gene", "gene"),
            ("Variant", "variant"),
            ("Clinical significance", "clinical_significance"),
            ("Review status", "review_status"),
            ("Evidence score", "evidence_score"),
        ):
            value = evidence.get(key)
            if value is not None and str(value).strip():
                if not self._ensure(14):
                    break
                self._info_row(label, str(value)[:90])
                self.y -= 14

    def generate(self):
        self._header()
        self.y -= 24

        if self._section("Report / Sample Information"):
            report_identifier = self.result.get("report_id")
            analysis_identifier = self.result.get("analysis_id")
            if report_identifier is not None and str(report_identifier).strip():
                info = [("Report ID", str(report_identifier).strip())]
            elif analysis_identifier is not None and str(analysis_identifier).strip():
                info = [("Report / Analysis ID", str(analysis_identifier).strip())]
            else:
                info = []

            analysis_date = self._report_date(
                self.result.get("analysis_date") or self.result.get("analysis_timestamp")
            )
            if analysis_date:
                info.append(("Analysis date", analysis_date))
            for label, key in (("Patient ID", "patient_id"), ("Patient name", "full_name")):
                value = self.patient_details.get(key) or self.result.get(key)
                if value is not None and str(value).strip():
                    info.append((label, str(value).strip()))
            sample_id = self.patient_details.get("sample_id") or self.result.get("sample_id")
            if sample_id is not None and str(sample_id).strip():
                info.append(("Sample ID", str(sample_id).strip()))
            specimen_type = self.patient_details.get("specimen_type") or self.result.get("specimen_type")
            if specimen_type is not None and str(specimen_type).strip():
                info.append(("Specimen type", str(specimen_type).strip()))
            uploaded_filename = self.result.get("uploaded_filename") or self.patient_details.get("uploaded_filename")
            if uploaded_filename is not None and str(uploaded_filename).strip():
                info.append(("Uploaded file", str(uploaded_filename).strip()))
            info.append(("Sequence length", f"{len(self.sequence)} bases"))
            for label, value in info:
                if self._ensure(14):
                    self._info_row(label, value)
                    self.y -= 14
            self.y -= 3

        predicted = str(self.result.get("predicted_disease") or "Not provided")
        confidence = _safe_probability(self.result.get("confidence"))
        model = str(self.result.get("model") or "Not provided")
        if self._section("Prediction Summary") and self._ensure(62):
            top = self.y
            self.pdf.setFillColor(self.pale)
            self.pdf.roundRect(self.margin, top - 54, self.page_width - 2 * self.margin, 54, 4, fill=1, stroke=0)
            self.pdf.setFillColor(self.primary)
            self.pdf.setFont("Helvetica-Bold", 12)
            self.pdf.drawString(self.margin + 12, top - 17, predicted[:70])
            self.pdf.setFillColor(self.text)
            self.pdf.setFont("Helvetica", 8.5)
            confidence_text = f"{confidence:.2f}% model confidence score" if confidence is not None else "Model confidence score: Not provided"
            self.pdf.drawString(self.margin + 12, top - 32, confidence_text)
            self.pdf.drawString(self.margin + 12, top - 46, f"Model: {model[:45]}")
            self.pdf.setFillColor(self.muted)
            self.pdf.setFont("Helvetica", 7.5)
            self.pdf.drawRightString(
                self.page_width - self.margin - 12,
                top - 46,
                "AI-generated research prediction; not a diagnosis.",
            )
            self.y = top - 65

        predictions = self.result.get("all_predictions")
        valid_predictions = []
        if isinstance(predictions, list):
            for item in predictions:
                if not isinstance(item, dict) or not item.get("disease"):
                    continue
                score = _safe_probability(item.get("probability"))
                if score is not None:
                    valid_predictions.append((str(item["disease"]), score))
        valid_predictions.sort(key=lambda item: item[1], reverse=True)
        if self._section("Top Predictions"):
            self.pdf.setFillColor(self.muted)
            self.pdf.setFont("Helvetica-Bold", 8)
            self.pdf.drawString(self.margin, self.y, "RANK")
            self.pdf.drawString(self.margin + 36, self.y, "CLASS")
            self.pdf.drawRightString(self.page_width - self.margin, self.y, "MODEL CONFIDENCE")
            self.y -= 14
            if valid_predictions:
                for index, (name, score) in enumerate(valid_predictions[:4], 1):
                    if not self._ensure(13):
                        break
                    self.pdf.setFillColor(self.text)
                    self.pdf.setFont("Helvetica", 8.5)
                    self.pdf.drawString(self.margin, self.y, str(index))
                    self.pdf.drawString(self.margin + 36, self.y, name[:75])
                    self.pdf.drawRightString(self.page_width - self.margin, self.y, f"{score:.2f}%")
                    self.y -= 13
            else:
                self._text_block("Class confidence scores: Not provided.", max_lines=1)
            self.y -= 5

        self._render_reference_comparison()
        self._render_evidence()

        self._footer()
        self.pdf.save()
        self.buffer.seek(0)
        return self.buffer.getvalue()


def generate_prediction_report_pdf(
    sequence: str,
    prediction_result: dict,
    patient_details: dict | None = None,
    patient_name: str | None = None,
    patient_id: str | None = None,
) -> bytes:
    details = dict(patient_details) if isinstance(patient_details, dict) else {}
    if patient_name is not None and str(patient_name).strip():
        details["full_name"] = str(patient_name).strip()
    if patient_id is not None and str(patient_id).strip():
        details["patient_id"] = str(patient_id).strip()
    return ReportBuilder(sequence, prediction_result, details).generate()
