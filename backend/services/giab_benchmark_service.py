"""GIAB HG002 Benchmark Evaluation & Pipeline Testing Service for GenomeAI.

Integrates the official NIST Genome in a Bottle (GIAB) HG002 GRCh38 benchmark dataset
(datasets/test_samples/giab_hg002/HG002_GRCh38_v5.0q_smvar.vcf.gz and
HG002_GRCh38_v5.0q_smvar.benchmark.bed) into the GenomeAI validation suite.

SCIENTIFIC & BENCHMARK INTEGRITY PRINCIPLES:
1. Analytical Benchmarking: HG002 (NA24385) is an Ashkenazi Jewish individual sequenced
   by the GIAB Consortium as a high-confidence truth standard for sequencing platform
   accuracy and variant calling sensitivity/specificity.
2. Clinical Separation: Benchmark truth data is strictly isolated from patient records
   and clinical database tables. No real patient records or clinical diagnostic reports
   are ever created for HG002 automatically.
3. High-Confidence Region Filter: Uses the official NIST v5.0q benchmark BED file
   to verify whether variants reside within characterized high-confidence genomic intervals.
4. Reference Concordance: Verifies that HG002 coordinates and REF alleles strictly
   agree with the project's GRCh38 human reference assembly.
5. Honest Limitations: Parsing, validating, and annotating benchmark variants demonstrates
   software and data ingestion integrity; it does NOT constitute clinical diagnostic accuracy.
"""

from __future__ import annotations

import bisect
import gzip
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("genomeai.giab_benchmark")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GIAB_DIR = PROJECT_ROOT / "datasets" / "test_samples" / "giab_hg002"
GIAB_VCF_PATH = GIAB_DIR / "HG002_GRCh38_v5.0q_smvar.vcf.gz"
GIAB_TBI_PATH = GIAB_DIR / "HG002_GRCh38_v5.0q_smvar.vcf.gz.tbi"
GIAB_BED_PATH = GIAB_DIR / "HG002_GRCh38_v5.0q_smvar.benchmark.bed"

GIAB_BENCHMARK_DISCLAIMER = (
    "Genome in a Bottle (GIAB) HG002 benchmark assessment. HG002 is an official NIST reference "
    "material (NA24385) used for technical validation of variant calling and pipeline integrity. "
    "Concordance with the high-confidence benchmark demonstrates analytical software validity "
    "and does not constitute medical diagnosis or clinical risk prediction."
)


def normalize_chrom(chrom: str) -> str:
    """Normalizes chromosome string to 'chr'-prefixed format (e.g. '1' -> 'chr1', 'chr1' -> 'chr1')."""
    c = str(chrom).strip()
    if not c.lower().startswith("chr"):
        c = f"chr{c}"
    if c.lower() == "chrmt":
        return "chrM"
    return c


class GIABBenchmarkService:
    """Service for validating GenomeAI's VCF pipeline against the NIST GIAB HG002 benchmark."""

    _instance: Optional[GIABBenchmarkService] = None

    def __init__(
        self,
        vcf_path: Path = GIAB_VCF_PATH,
        bed_path: Path = GIAB_BED_PATH,
    ):
        self.vcf_path = Path(vcf_path)
        self.bed_path = Path(bed_path)
        self.is_available = False
        self._bed_intervals: Dict[str, List[Tuple[int, int]]] = {}
        self._initialize_bed()

    @classmethod
    def get_instance(cls) -> GIABBenchmarkService:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _initialize_bed(self):
        """Loads and parses the high-confidence BED intervals into memory."""
        if not self.bed_path.exists():
            logger.info("GIAB benchmark BED file not found at %s", self.bed_path)
            self.is_available = self.vcf_path.exists()
            return

        try:
            total_intervals = 0
            with open(self.bed_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    parts = line.split("\t")
                    if len(parts) >= 3:
                        chrom = parts[0].strip()
                        try:
                            start = int(parts[1])
                            end = int(parts[2])
                            if chrom not in self._bed_intervals:
                                self._bed_intervals[chrom] = []
                            self._bed_intervals[chrom].append((start, end))
                            total_intervals += 1
                        except ValueError:
                            continue

            # Sort intervals per chromosome for binary search
            for chrom in self._bed_intervals:
                self._bed_intervals[chrom].sort(key=lambda x: x[0])

            self.is_available = True
            logger.info(
                "GIABBenchmarkService initialized with %d high-confidence BED intervals across %d chromosomes.",
                total_intervals,
                len(self._bed_intervals),
            )
        except Exception as exc:
            logger.warning("Failed to parse GIAB benchmark BED intervals: %s", exc)
            self.is_available = self.vcf_path.exists()

    def is_in_high_confidence_region(self, chrom: str, pos: int) -> bool:
        """Determines whether a 1-based genomic position falls within a high-confidence benchmark interval."""
        c = normalize_chrom(chrom)
        intervals = self._bed_intervals.get(c)
        if not intervals:
            # Try without 'chr'
            c_nochr = c.lstrip("chr")
            intervals = self._bed_intervals.get(c_nochr)
            if not intervals:
                return False

        # 0-based coordinate for BED comparison
        pos_0based = pos - 1

        # Binary search for interval with start <= pos_0based
        idx = bisect.bisect_right(intervals, (pos_0based, float("inf"))) - 1
        if idx >= 0:
            start, end = intervals[idx]
            if start <= pos_0based < end:
                return True

        return False

    def generate_benchmark_test_vcf(
        self,
        max_variants: int = 100,
        only_high_confidence: bool = True,
    ) -> Dict[str, Any]:
        """Extracts a valid, bounded sample VCF string from HG002 for pipeline intake testing.

        Safely stays within the 1,000 record / 10 MB intake limits of GenomeAI.
        """
        if not self.vcf_path.exists():
            return {
                "success": False,
                "error": f"GIAB HG002 benchmark VCF not found at {self.vcf_path}",
                "content": None,
            }

        headers: List[str] = []
        variant_lines: List[str] = []
        included_count = 0
        total_scanned = 0

        with gzip.open(self.vcf_path, "rt", encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.startswith("#"):
                    headers.append(line)
                    continue

                total_scanned += 1
                cols = line.strip().split("\t")
                chrom = cols[0]
                pos = int(cols[1])

                if only_high_confidence and not self.is_in_high_confidence_region(chrom, pos):
                    continue

                variant_lines.append(line)
                included_count += 1
                if included_count >= max_variants:
                    break

        vcf_content = "".join(headers) + "".join(variant_lines)
        return {
            "success": True,
            "filename": f"HG002_GRCh38_benchmark_sample_{included_count}vars.vcf",
            "variant_count": included_count,
            "total_scanned": total_scanned,
            "sample_name": "HG002",
            "assembly": "GRCh38",
            "high_confidence_filtered": only_high_confidence,
            "vcf_content": vcf_content,
        }

    def evaluate_hg002_against_pipeline(
        self,
        max_records: int = 50,
        only_high_confidence: bool = True,
    ) -> Dict[str, Any]:
        """Runs the HG002 benchmark variants through VCF parsing and reference validation.

        Verifies:
        1. VCF format and header extraction.
        2. Reference allele agreement against GRCh38 FASTA.
        3. High-confidence BED interval coverage.
        4. Variant type distributions (SNVs, Insertions, Deletions).
        5. ClinVar catalogue lookup concordance.
        6. CNN sequence window extraction suitability.
        """
        from backend.preprocessing.vcf_parser import get_vcf_parser
        from backend.services.clinvar_reference_service import get_clinvar_reference_service

        gen_res = self.generate_benchmark_test_vcf(max_variants=max_records, only_high_confidence=only_high_confidence)
        if not gen_res["success"]:
            return gen_res

        import io
        vcf_content = gen_res["vcf_content"]
        vcf_bytes = io.BytesIO(vcf_content.encode("utf-8"))
        parser = get_vcf_parser()
        parse_res = parser.parse_stream(vcf_bytes, filename=gen_res["filename"], check_reference=True)

        clinvar_svc = get_clinvar_reference_service()

        snv_count = 0
        ins_count = 0
        del_count = 0
        in_bed_count = 0
        ref_matched_count = 0
        cnn_eligible_count = 0
        clinvar_annotated_count = 0
        clinvar_samples: List[Dict[str, Any]] = []

        for rec in parse_res.records:
            chrom = rec["chrom"]
            pos = rec["pos"]
            ref = rec["ref"]
            alt = rec["alt"]
            v_type = rec["variant_type"]

            if v_type == "SNV":
                snv_count += 1
            elif v_type == "INSERTION":
                ins_count += 1
            elif v_type == "DELETION":
                del_count += 1

            if self.is_in_high_confidence_region(chrom, pos):
                in_bed_count += 1

            if rec.get("ref_genome_status") == "MATCH":
                ref_matched_count += 1

            if rec.get("cnn_suitable"):
                cnn_eligible_count += 1

            # ClinVar check
            if clinvar_svc.is_available:
                c_hit = clinvar_svc.lookup_variant(chrom, pos, ref, alt)
                if c_hit and c_hit.get("matched"):
                    clinvar_annotated_count += 1
                    if len(clinvar_samples) < 3:
                        clinvar_samples.append({
                            "variant": f"chr{chrom}:{pos}:{ref}>{alt}",
                            "variation_id": c_hit["variation_id"],
                            "clinical_significance": c_hit["clinical_significance"],
                            "gene": c_hit.get("gene"),
                        })

        total = len(parse_res.records)
        ref_match_pct = (ref_matched_count / total * 100) if total else 0
        bed_pct = (in_bed_count / total * 100) if total else 0

        return {
            "success": True,
            "sample_identity": "HG002 (NA24385, Ashkenazim Son)",
            "assembly": "GRCh38",
            "release": "NIST GIAB v5.0q",
            "total_variants_evaluated": total,
            "variant_type_breakdown": {
                "snv": snv_count,
                "insertion": ins_count,
                "deletion": del_count,
            },
            "reference_validation": {
                "matched_ref_alleles": ref_matched_count,
                "total_checked": total,
                "concordance_percentage": round(ref_match_pct, 2),
                "assembly": "GRCh38",
            },
            "benchmark_intervals": {
                "inside_high_confidence_bed": in_bed_count,
                "total_checked": total,
                "high_confidence_percentage": round(bed_pct, 2),
                "bed_file": str(self.bed_path.name),
            },
            "cnn_window_suitability": {
                "eligible_201bp_windows": cnn_eligible_count,
                "total_checked": total,
            },
            "clinvar_annotation": {
                "matched_in_clinvar": clinvar_annotated_count,
                "uncataloged_germline_variants": total - clinvar_annotated_count,
                "examples": clinvar_samples,
            },
            "database_isolation": {
                "patient_records_created": 0,
                "clinical_reports_created": 0,
                "status": "COMPLETELY_ISOLATED",
            },
            "disclaimer": GIAB_BENCHMARK_DISCLAIMER,
        }


def get_giab_benchmark_service() -> GIABBenchmarkService:
    """Returns the singleton instance of GIABBenchmarkService."""
    return GIABBenchmarkService.get_instance()
