"""Professional clinical genomic analysis report generator for GenomeAI."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
import json
from pathlib import Path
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


def _draw_wrapped_text(
    pdf_canvas, text, x, y, max_width, line_height, font_name="Helvetica", font_size=10
):
    _, _, _, string_width = _get_reportlab()
    pdf_canvas.setFont(font_name, font_size)

    lines = []
    for paragraph in text.splitlines() or [text]:
        if not paragraph.strip():
            lines.append("")
            continue

        current_line = ""
        for word in paragraph.split():
            candidate = f"{current_line} {word}".strip()
            if string_width(candidate, font_name, font_size) <= max_width:
                current_line = candidate
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word

        if current_line:
            lines.append(current_line)

    for line in lines:
        pdf_canvas.drawString(x, y, line)
        y -= line_height

    return y


class ReportBuilder:
    def __init__(self, sequence: str, result: dict, patient_name: str | None = None):
        self.sequence = str(sequence).strip().upper()
        self.result = result or {}
        self.patient_name = patient_name or "Anonymous Patient"
        self.timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.report_id = "GAI-" + datetime.now().strftime("%Y%m%d%H%M%S")
        
        self.canvas_module, self.page_size, self.HexColor, self.stringWidth = _get_reportlab()
        self.buffer = BytesIO()
        self.pdf = self.canvas_module.Canvas(self.buffer, pagesize=self.page_size)
        self.page_width, self.page_height = self.page_size
        
        self.margin = 48
        self.y = self.page_height - self.margin
        self.page_num = 1
        
        self.primary_color = self.HexColor("#0F4C81")  # Navy blue
        self.secondary_color = self.HexColor("#334155")
        self.text_color = self.HexColor("#0F172A")
        self.light_text = self.HexColor("#64748B")
        self.accent_color = self.HexColor("#0D9488") # Teal
        self.border_color = self.HexColor("#E2E8F0")
        self.bg_color = self.HexColor("#F8FAFC")
        self.success_color = self.HexColor("#166534")
        self.danger_color = self.HexColor("#991B1B")

    def check_page_break(self, required_space: int):
        if self.y - required_space < self.margin + 40: # 40 for footer
            self.draw_footer()
            self.pdf.showPage()
            self.page_num += 1
            self.y = self.page_height - self.margin
            self.draw_header()
            self.y -= 45

    def draw_header(self):
        # 1. REPORT HEADER
        self.pdf.setFillColor(self.primary_color)
        self.pdf.setFont("Helvetica-Bold", 20)
        self.pdf.drawString(self.margin, self.page_height - self.margin, "GenomeAI")
        
        self.pdf.setFont("Helvetica", 9)
        self.pdf.setFillColor(self.light_text)
        self.pdf.drawString(self.margin, self.page_height - self.margin - 16, "Clinical Genomic Analysis Platform")
        
        self.pdf.setFillColor(self.primary_color)
        self.pdf.setFont("Helvetica-Bold", 12)
        self.pdf.drawRightString(self.page_width - self.margin, self.page_height - self.margin, "AI-Assisted Genomic Analysis Report")
        
        self.pdf.setFont("Helvetica", 8)
        self.pdf.setFillColor(self.light_text)
        self.pdf.drawRightString(self.page_width - self.margin, self.page_height - self.margin - 12, f"Report ID: {self.report_id}")
        self.pdf.drawRightString(self.page_width - self.margin, self.page_height - self.margin - 24, f"Generated: {self.timestamp}")
        
        # Line separator
        self.pdf.setStrokeColor(self.border_color)
        self.pdf.setLineWidth(1)
        self.pdf.line(self.margin, self.page_height - self.margin - 34, self.page_width - self.margin, self.page_height - self.margin - 34)

    def draw_footer(self):
        # 19. REPORT FOOTER
        self.pdf.setStrokeColor(self.border_color)
        self.pdf.setLineWidth(0.5)
        self.pdf.line(self.margin, 40, self.page_width - self.margin, 40)
        
        self.pdf.setFont("Helvetica", 7)
        self.pdf.setFillColor(self.light_text)
        self.pdf.drawString(self.margin, 30, f"GenomeAI | AI-Assisted Genomic Analysis")
        self.pdf.drawCentredString(self.page_width / 2, 30, f"Report ID: {self.report_id} | Generated: {self.timestamp}")
        self.pdf.drawRightString(self.page_width - self.margin, 30, f"Page {self.page_num}")

    def draw_section_title(self, title: str):
        self.check_page_break(30)
        self.pdf.setFillColor(self.primary_color)
        self.pdf.setFont("Helvetica-Bold", 11)
        self.pdf.drawString(self.margin, self.y, title.upper())
        self.y -= 5
        self.pdf.setStrokeColor(self.accent_color)
        self.pdf.setLineWidth(0.5)
        self.pdf.line(self.margin, self.y, self.page_width - self.margin, self.y)
        self.y -= 15

    def draw_grid(self, data: list[tuple[str, str]], columns=2, start_x=None, row_height=16):
        if not start_x:
            start_x = self.margin
            
        col_width = (self.page_width - (2 * self.margin)) / columns
        
        rows = [data[i:i + columns] for i in range(0, len(data), columns)]
        for row in rows:
            self.check_page_break(row_height)
            current_x = start_x
            for label, value in row:
                self.pdf.setFont("Helvetica-Bold", 8.5)
                self.pdf.setFillColor(self.secondary_color)
                self.pdf.drawString(current_x, self.y, str(label))
                
                self.pdf.setFont("Helvetica", 8.5)
                self.pdf.setFillColor(self.text_color)
                # Offset value based on label width roughly or fixed offset
                self.pdf.drawString(current_x + 90, self.y, str(value)[:65])
                
                current_x += col_width
            self.y -= row_height
        self.y -= 5

    def generate(self) -> bytes:
        self.draw_header()
        self.y -= 55
        
        # 2. PATIENT / SAMPLE INFORMATION
        self.draw_section_title("Patient / Sample Information")
        self.draw_grid([
            ("Patient ID:", "Not provided"),
            ("Patient Name:", self.patient_name),
            ("Sample ID:", self.report_id),
            ("Specimen Type:", "DNA / FASTA"),
            ("Collection Date:", "Not provided"),
            ("Received Date:", self.timestamp.split(" ")[0]),
            ("Analysis Date:", self.timestamp.split(" ")[0]),
            ("Referring Phys:", "Not provided"),
            ("Laboratory:", "GenomeAI LIS"),
            ("Operator:", "Automated Pipeline"),
        ])
        
        # 3. TEST INFORMATION
        self.draw_section_title("Test Information")
        self.draw_grid([
            ("Test:", "AI-Assisted Genomic Disease Classification"),
            ("Input Type:", "DNA sequence / FASTA"),
            ("Sequence Length:", f"{len(self.sequence)} bp"),
            ("Model:", str(self.result.get("model", "Unknown"))),
            ("Model Version:", "v2.0 (Current)"),
            ("Analysis Type:", "Disease classification / genomic sequence analysis"),
            ("Reference Data:", "Local DB / Synthetic"),
        ])
        
        # 4. EXECUTIVE RESULT SUMMARY
        self.check_page_break(110)
        self.draw_section_title("Executive Result Summary")
        
        box_y = self.y
        box_h = 75
        self.pdf.setFillColor(self.bg_color)
        self.pdf.setStrokeColor(self.border_color)
        self.pdf.roundRect(self.margin, box_y - box_h, self.page_width - (2*self.margin), box_h, 4, fill=1, stroke=1)
        
        conf = self.result.get("confidence", 0.0)
        pred = str(self.result.get("predicted_disease", "Unknown"))
        lvl = str(self.result.get("confidence_level", "Not available"))
        mod = str(self.result.get("model", "Unknown"))
        
        self.pdf.setFillColor(self.primary_color)
        self.pdf.setFont("Helvetica-Bold", 10)
        self.pdf.drawString(self.margin + 15, box_y - 20, "PRIMARY PREDICTION")
        self.pdf.setFont("Helvetica-Bold", 14)
        self.pdf.drawString(self.margin + 15, box_y - 38, pred)
        
        # Additional summary metrics
        self.pdf.setFont("Helvetica-Bold", 8)
        self.pdf.setFillColor(self.light_text)
        self.pdf.drawString(self.margin + 300, box_y - 20, "CONFIDENCE")
        self.pdf.setFont("Helvetica-Bold", 12)
        self.pdf.setFillColor(self.text_color)
        self.pdf.drawString(self.margin + 300, box_y - 35, f"{conf}%")
        
        self.pdf.setFont("Helvetica-Bold", 8)
        self.pdf.setFillColor(self.light_text)
        self.pdf.drawString(self.margin + 400, box_y - 20, "CATEGORY")
        self.pdf.setFont("Helvetica", 10)
        self.pdf.setFillColor(self.text_color)
        self.pdf.drawString(self.margin + 400, box_y - 35, lvl)
        
        self.pdf.setFont("Helvetica-Bold", 8)
        self.pdf.setFillColor(self.light_text)
        self.pdf.drawString(self.margin + 15, box_y - 60, f"MODEL: {mod} | SEQUENCE LENGTH: {len(self.sequence)} bp | REPORT STATUS: Completed")
        
        self.y = box_y - box_h - 20

        # 5. DNA SEQUENCE QUALITY / QC
        self.draw_section_title("DNA Sequence Quality / QC")
        
        valid_chars = set("ATGC")
        a_count = self.sequence.count("A")
        t_count = self.sequence.count("T")
        g_count = self.sequence.count("G")
        c_count = self.sequence.count("C")
        n_count = self.sequence.count("N")
        total = len(self.sequence)
        invalid = sum(1 for char in self.sequence if char not in valid_chars and char != "N")
        gc = round(((g_count + c_count) / max(1, total)) * 100, 1)
        status = "Pass" if invalid == 0 and total >= 201 else "Fail"

        self.draw_grid([
            ("Sequence Length:", f"{total} bp"),
            ("Valid Nucleotides:", str(total - invalid)),
            ("Invalid Nucleotides:", str(invalid)),
            ("A count:", str(a_count)),
            ("T count:", str(t_count)),
            ("G count:", str(g_count)),
            ("C count:", str(c_count)),
            ("N count:", str(n_count)),
            ("GC percentage:", f"{gc}%"),
            ("Validation Status:", status),
        ])

        # 6. AI MODEL ANALYSIS
        self.draw_section_title("AI Model Analysis")
        self.draw_grid([
            ("Model Name:", mod),
            ("Architecture:", "Deep Neural Network"),
            ("Model Version:", "v2.0"),
            ("Input Sequence:", f"{total} bp"),
            ("Number of Classes:", "9"),
            ("Inference Latency:", f"{self.result.get('inference_time_ms', 'Not available')} ms"),
        ])
        
        # 7. PREDICTION RESULTS & 8. TOP PREDICTIONS
        self.draw_section_title("Prediction Results & Top Predictions")
        all_preds = self.result.get("all_predictions", [])
        if not all_preds:
            self.pdf.setFont("Helvetica-Oblique", 9)
            self.pdf.setFillColor(self.text_color)
            self.pdf.drawString(self.margin, self.y, "Prediction probabilities not available.")
            self.y -= 15
        else:
            self.pdf.setFont("Helvetica-Bold", 8)
            self.pdf.setFillColor(self.light_text)
            self.pdf.drawString(self.margin, self.y, "RANK")
            self.pdf.drawString(self.margin + 40, self.y, "CLASSIFICATION")
            self.pdf.drawString(self.margin + 300, self.y, "PROBABILITY")
            self.y -= 12
            
            for i, p in enumerate(all_preds[:5], 1):
                self.check_page_break(20)
                dis = str(p.get("disease", "Unknown"))
                prob = float(p.get("probability", 0.0))
                
                self.pdf.setFont("Helvetica", 9)
                self.pdf.setFillColor(self.text_color)
                self.pdf.drawString(self.margin, self.y, str(i))
                self.pdf.drawString(self.margin + 40, self.y, dis)
                self.pdf.drawString(self.margin + 300, self.y, f"{prob}%")
                
                # Progress bar
                bar_x = self.margin + 360
                bar_w = 100
                bar_h = 6
                self.pdf.setFillColor(self.bg_color)
                self.pdf.rect(bar_x, self.y + 1, bar_w, bar_h, fill=1, stroke=0)
                self.pdf.setFillColor(self.accent_color if i == 1 else self.light_text)
                self.pdf.rect(bar_x, self.y + 1, bar_w * (prob / 100.0), bar_h, fill=1, stroke=0)
                
                self.y -= 16
        self.y -= 10

        # 9. MUTATION / VARIANT INFORMATION
        self.draw_section_title("Mutation / Variant Information")
        mut = self.result.get("mutation_summary")
        self.pdf.setFont("Helvetica", 9)
        self.pdf.setFillColor(self.text_color)
        if mut:
            self.y = _draw_wrapped_text(self.pdf, mut, self.margin, self.y, self.page_width - (2*self.margin), 12, "Helvetica", 9)
        else:
            self.pdf.drawString(self.margin, self.y, "No reportable variant information was identified by the current analysis pipeline.")
            self.y -= 12
        self.y -= 10

        # 10. BLAST / SEQUENCE SIMILARITY
        self.draw_section_title("Sequence Similarity Analysis (BLAST)")
        blast = self.result.get("blast")
        if blast:
            b_status = blast.get("status", "unknown")
            if b_status == "completed" and "top_hit" in blast:
                hit = blast["top_hit"]
                self.draw_grid([
                    ("BLAST Status:", "Completed"),
                    ("Program:", "blastn"),
                    ("Database:", "nt (NCBI Nucleotide)"),
                    ("Best Match:", str(hit.get("gene", "N/A"))),
                    ("E-value:", str(hit.get("evalue", "N/A"))),
                    ("Identity:", f"{hit.get('identity', 0)}%"),
                    ("Accession:", str(hit.get("accession", "N/A"))),
                    ("Alignment Length:", f"{hit.get('alignment_length', 0)} bp"),
                ])
                if "description" in hit:
                    self.y = _draw_wrapped_text(self.pdf, f"Description: {hit['description']}", self.margin, self.y, self.page_width - (2*self.margin), 12, "Helvetica", 9)
            else:
                self.pdf.setFont("Helvetica-Bold", 9)
                self.pdf.setFillColor(self.danger_color)
                self.pdf.drawString(self.margin, self.y, "BLAST analysis was not completed.")
                self.y -= 12
                self.pdf.setFont("Helvetica", 9)
                self.pdf.setFillColor(self.text_color)
                err = blast.get("error", "An unknown error occurred during BLAST alignment.")
                self.y = _draw_wrapped_text(self.pdf, f"Reason: {err}", self.margin, self.y, self.page_width - (2*self.margin), 12, "Helvetica", 9)
        else:
            self.pdf.setFont("Helvetica", 9)
            self.pdf.setFillColor(self.text_color)
            self.pdf.drawString(self.margin, self.y, "BLAST analysis was not completed.")
            self.y -= 12
            self.y = _draw_wrapped_text(self.pdf, "Reason: BLAST data not available in prediction result.", self.margin, self.y, self.page_width - (2*self.margin), 12, "Helvetica", 9)
        self.y -= 10

        # 11. EXPLAINABILITY
        shap = self.result.get("shap_explanation")
        if shap:
            self.draw_section_title("AI Explainability (Model feature contribution)")
            self.pdf.setFont("Helvetica", 9)
            self.pdf.setFillColor(self.text_color)
            self.y = _draw_wrapped_text(self.pdf, shap, self.margin, self.y, self.page_width - (2*self.margin), 12, "Helvetica", 9)
            self.y -= 10

        # 12. GENOMIC EVIDENCE
        self.draw_section_title("Genomic Evidence")
        evi = self.result.get("evidence")
        if evi:
            self.draw_grid([
                ("Source:", ", ".join(evi.get("sources", ["Local DB"]))),
                ("Gene:", str(evi.get("gene", "N/A"))),
                ("Variant:", str(evi.get("variant", "N/A"))),
                ("Clinical Significance:", str(evi.get("clinical_significance", "N/A"))),
            ])
            if "evidence_summary" in evi:
                self.y = _draw_wrapped_text(self.pdf, f"Description: {evi['evidence_summary']}", self.margin, self.y, self.page_width - (2*self.margin), 12, "Helvetica", 9)
        else:
            self.pdf.setFont("Helvetica", 9)
            self.pdf.setFillColor(self.text_color)
            self.pdf.drawString(self.margin, self.y, "No supporting external evidence was retrieved.")
            self.y -= 12
        self.y -= 10

        # 13. INTERPRETATION
        self.draw_section_title("AI Interpretation")
        interp = (
            f"The submitted DNA sequence was analyzed using the GenomeAI AI classification pipeline. "
            f"The model classified the sequence as {pred} with a confidence of {conf}%. "
            f"This result should not be interpreted as a definitive clinical diagnosis. "
            f"It is a computationally derived prediction based on deep learning pattern recognition."
        )
        self.pdf.setFont("Helvetica", 9)
        self.pdf.setFillColor(self.text_color)
        self.y = _draw_wrapped_text(self.pdf, interp, self.margin, self.y, self.page_width - (2*self.margin), 12, "Helvetica", 9)
        self.y -= 10

        # 14. LIMITATIONS
        self.draw_section_title("Limitations")
        limitations = [
            "- AI prediction is model-dependent and does not establish clinical diagnosis.",
            "- Sequence quality, length, and sequencing artifacts directly affect results.",
            "- Model training data may not represent all genomic populations or novel variants.",
            "- External database availability may affect BLAST and evidence retrieval.",
            "- AI predictions require independent clinical and genetic confirmation.",
            "- Results should be interpreted by qualified clinical professionals."
        ]
        self.pdf.setFont("Helvetica", 9)
        self.pdf.setFillColor(self.text_color)
        for lim in limitations:
            self.check_page_break(15)
            self.pdf.drawString(self.margin + 10, self.y, lim)
            self.y -= 14
        self.y -= 10

        # 15. TECHNICAL DETAILS
        self.draw_section_title("Technical Details")
        self.draw_grid([
            ("Preprocessing:", "K-mer Tokenizer (k=3)"),
            ("Sequence Length:", f"{total} bp"),
            ("Model Architecture:", mod),
            ("Inference Time:", f"{self.result.get('inference_time_ms', 'Not available')} ms"),
            ("Software Version:", "GenomeAI v2.0-core"),
            ("API Version:", "v1.0"),
        ])

        # 16. QUALITY / VALIDATION INFORMATION
        self.draw_section_title("Quality / Validation Information")
        
        metrics_path = Path(__file__).resolve().parents[2] / "trained_models" / "model_metrics.json"
        acc = "Not available"
        f1 = "Not available"
        train = "Not available"
        
        if metrics_path.exists():
            try:
                with open(metrics_path, "r") as f:
                    metrics = json.load(f)
                    acc = f"{round(metrics.get('test_accuracy', 0)*100, 2)}%"
                    f1 = str(round(metrics.get("macro_f1", 0), 4))
                    train = str(metrics.get("dataset_size", "Unknown"))
            except Exception:
                pass

        self.pdf.setFont("Helvetica-Oblique", 8.5)
        self.pdf.setFillColor(self.light_text)
        self.pdf.drawString(self.margin, self.y, "Note: These metrics represent global model performance, not individual sample confidence.")
        self.y -= 12
        self.draw_grid([
            ("Model Accuracy:", acc),
            ("Macro F1-Score:", f1),
            ("Training Size:", train),
        ])

        # 17. FINAL REPORT STATUS
        self.check_page_break(100)
        self.draw_section_title("Final Report Status")
        
        b_s = "Not Available"
        if blast:
            b_s = "Completed" if blast.get("status") == "completed" else "Failed / Timeout"
            
        e_s = "Retrieved" if evi else "Not Available"
        s_s = "Completed" if shap else "Not Available"

        self.draw_grid([
            ("Analysis Status:", "Completed"),
            ("AI Prediction:", "Completed"),
            ("SHAP:", s_s),
            ("BLAST:", b_s),
            ("Evidence:", e_s),
            ("PDF:", "Generated"),
        ])

        # 18. DISCLAIMER
        self.check_page_break(80)
        self.pdf.setStrokeColor(self.border_color)
        self.pdf.setLineWidth(1)
        self.pdf.line(self.margin, self.y, self.page_width - self.margin, self.y)
        self.y -= 15
        
        self.pdf.setFont("Helvetica-Bold", 8)
        self.pdf.setFillColor(self.light_text)
        self.pdf.drawString(self.margin, self.y, "DISCLAIMER")
        self.y -= 12
        
        disclaimer_text = (
            "GenomeAI is an AI-assisted genomic research and decision-support platform. This report is "
            "generated from computational analysis of the submitted sequence and is not, by itself, a medical diagnosis "
            "or a substitute for professional clinical, genetic, or laboratory evaluation. Results should be reviewed and "
            "independently confirmed by appropriately qualified professionals before being used for clinical decision-making."
        )
        self.pdf.setFont("Helvetica", 7.5)
        self.pdf.setFillColor(self.light_text)
        self.y = _draw_wrapped_text(self.pdf, disclaimer_text, self.margin, self.y, self.page_width - (2*self.margin), 10, "Helvetica", 7.5)

        self.draw_footer()
        self.pdf.showPage()
        self.pdf.save()
        self.buffer.seek(0)
        return self.buffer.getvalue()


def generate_prediction_report_pdf(
    sequence: str,
    prediction_result: dict,
    patient_name: str | None = None,
) -> bytes:
    builder = ReportBuilder(sequence, prediction_result, patient_name)
    return builder.generate()
