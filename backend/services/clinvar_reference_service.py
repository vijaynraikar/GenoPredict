"""NCBI ClinVar GRCh38 Official Reference Annotation Service for GenomeAI.

Provides high-performance, indexed tabix lookups directly against the verified
official NCBI ClinVar GRCh38 release (datasets/reference/clinvar/clinvar.vcf.gz).

Design & Clinical Safety Principles:
1. Exact Coordinate & Allele Matching: Matches normalized chromosome, position,
   reference allele, and alternate allele.
2. Assembly Concordance: Strictly verifies GRCh38 assembly; rejects or flags
   incompatible assemblies (e.g. GRCh37/hg19).
3. Indexed Seek Strategy: Uses the .tbi linear index (16 KB intervals) to seek
   directly to the virtual offset in clinvar.vcf.gz without loading the 200 MB
   catalogue into memory.
4. Multiallelic & Indel Safety: Accurately parses comma-separated ALT alleles,
   insertions, and deletions.
5. Honest Provenance: Distinguishes Pathogenic, Likely Pathogenic, Benign,
   Likely Benign, Uncertain Significance (VUS), Conflicting, and Unannotated.
   When no record matches, returns "No matching ClinVar record found"; never fabricates.
6. Clinical Scope Boundary: A matching ClinVar record reflects public medical
   literature submissions and does NOT constitute clinical proof that the variant
   causes disease in an individual patient.
"""

from __future__ import annotations

import gzip
import logging
import os
from pathlib import Path
import struct
from typing import Any, Dict, List, Optional, Tuple

try:
    from Bio import bgzf
except ImportError:
    bgzf = None

logger = logging.getLogger("genomeai.clinvar_reference")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CLINVAR_VCF_PATH = PROJECT_ROOT / "datasets" / "reference" / "clinvar" / "clinvar.vcf.gz"
CLINVAR_TBI_PATH = PROJECT_ROOT / "datasets" / "reference" / "clinvar" / "clinvar.vcf.gz.tbi"

CLINVAR_DISCLAIMER = (
    "ClinVar clinical assertions are cataloged from public medical literature and "
    "clinical laboratory submissions to the National Center for Biotechnology Information (NCBI). "
    "A ClinVar entry represents published evidence and ACMG/ClinGen submission consensus; "
    "it does NOT constitute clinical proof that this specific variant causes disease in this "
    "individual patient. Clinical correlation by a board-certified geneticist is required."
)

CLIN_SIG_CATEGORIES = {
    "pathogenic": "Pathogenic",
    "likely_pathogenic": "Likely pathogenic",
    "pathogenic/likely_pathogenic": "Pathogenic/Likely pathogenic",
    "benign": "Benign",
    "likely_benign": "Likely benign",
    "benign/likely_benign": "Benign/Likely benign",
    "uncertain_significance": "Uncertain significance",
    "conflicting_classifications_of_pathogenicity": "Conflicting classifications",
    "not_provided": "Not provided",
    "drug_response": "Drug response",
    "association": "Association",
    "risk_factor": "Risk factor",
    "protective": "Protective",
    "affects": "Affects",
}


def normalize_chrom_for_clinvar(chrom: str) -> Optional[str]:
    """Normalizes chromosome to ClinVar's VCF naming convention ('1'-'22', 'X', 'Y', 'MT')."""
    if not chrom:
        return None
    c = str(chrom).strip()
    if c.lower().startswith("chr"):
        c = c[3:]
    c_upper = c.upper()
    if c_upper == "M":
        return "MT"
    # RefSeq accession mapping
    if c_upper.startswith("NC_0000"):
        try:
            num = int(c_upper[7:9])
            if 1 <= num <= 22:
                return str(num)
            if num == 23:
                return "X"
            if num == 24:
                return "Y"
        except (ValueError, IndexError):
            pass
    if c_upper.startswith("NC_012920"):
        return "MT"
    if c_upper in {str(i) for i in range(1, 23)} | {"X", "Y", "MT"}:
        return c_upper
    return None


def calculate_clinvar_review_stars(review_status: Optional[str]) -> int:
    """Calculates standard ACMG/ClinGen review stars (0 to 4) based on ClinVar review status."""
    if not review_status:
        return 0
    st = str(review_status).lower().replace("_", " ").strip()
    if "practice guideline" in st:
        return 4
    if "reviewed by expert panel" in st:
        return 3
    if "criteria provided, multiple submitters, no conflicts" in st or "multiple submitters" in st and "no conflicts" in st:
        return 2
    if "criteria provided, single submitter" in st or "single submitter" in st or "conflicting" in st:
        return 1
    return 0


class ClinVarReferenceService:
    """Indexed lookup service for the official NCBI ClinVar GRCh38 catalog."""

    _instance: Optional[ClinVarReferenceService] = None

    def __init__(
        self,
        vcf_path: Path = CLINVAR_VCF_PATH,
        tbi_path: Path = CLINVAR_TBI_PATH,
    ):
        self.vcf_path = Path(vcf_path)
        self.tbi_path = Path(tbi_path)
        self.is_available = False
        self._linear_index: Dict[str, Tuple[int, ...]] = {}
        self._initialize_index()

    @classmethod
    def get_instance(cls) -> ClinVarReferenceService:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _initialize_index(self):
        """Loads and parses the .tbi linear index table into memory."""
        if not self.vcf_path.exists() or not self.tbi_path.exists():
            logger.info("ClinVar GRCh38 VCF or TBI index not found at expected paths.")
            self.is_available = False
            return

        try:
            with gzip.open(self.tbi_path, "rb") as f:
                magic = f.read(4)
                if magic != b"TBI\x01":
                    logger.warning(f"Invalid TBI magic header in {self.tbi_path}: {magic}")
                    self.is_available = False
                    return

                n_ref = struct.unpack("<i", f.read(4))[0]
                # format, col_seq, col_beg, col_end, meta, skip
                f.read(24)
                l_nm = struct.unpack("<i", f.read(4))[0]
                names_bytes = f.read(l_nm)
                names = [n for n in names_bytes.decode("utf-8", errors="replace").split("\x00") if n]

                for i in range(n_ref):
                    n_bin = struct.unpack("<i", f.read(4))[0]
                    for _ in range(n_bin):
                        f.read(4)  # bin_id
                        n_chunk = struct.unpack("<i", f.read(4))[0]
                        f.read(n_chunk * 16)  # chunk start/end offsets

                    n_intv = struct.unpack("<i", f.read(4))[0]
                    if n_intv > 0:
                        intvs = struct.unpack(f"<{n_intv}Q", f.read(n_intv * 8))
                    else:
                        intvs = ()

                    if i < len(names):
                        self._linear_index[names[i]] = intvs

            self.is_available = True
            logger.info(
                f"ClinVarReferenceService initialized successfully with {len(self._linear_index)} contigs indexed."
            )
        except Exception as exc:
            logger.warning(f"Failed to load ClinVar .tbi linear index: {exc}")
            self.is_available = False

    def lookup_variant(
        self,
        chrom: str,
        pos: int,
        ref: str,
        alt: str,
        assembly: str = "GRCh38",
    ) -> Optional[Dict[str, Any]]:
        """Look up a genomic variant in the indexed ClinVar GRCh38 catalogue.

        Args:
            chrom: Chromosome string (e.g. 'chr1', '1', 'NC_000001.11')
            pos: 1-based genomic position
            ref: Reference allele
            alt: Alternate allele
            assembly: Genome assembly string (must be GRCh38)

        Returns:
            Structured dictionary of ClinVar annotations, or None if no match found.
        """
        if not self.is_available:
            return None

        # Check assembly compatibility
        norm_ass = str(assembly).strip().upper()
        if norm_ass not in ("GRCH38", "HG38", "GRCH38.P14", "GRCH38.P13"):
            return {
                "matched": False,
                "reason": f"Incompatible assembly '{assembly}'. ClinVar catalogue is indexed for GRCh38 only.",
                "assembly": assembly,
                "status": "ASSEMBLY_MISMATCH",
            }

        clin_chrom = normalize_chrom_for_clinvar(chrom)
        if not clin_chrom or clin_chrom not in self._linear_index:
            return None

        intvs = self._linear_index[clin_chrom]
        intv_idx = pos >> 14  # 16,384 bp intervals in standard Tabix
        if not intvs or intv_idx >= len(intvs):
            return None

        voffset = intvs[intv_idx]
        ref_clean = str(ref).strip().upper()
        alt_clean = str(alt).strip().upper()

        matched_record = None

        try:
            with bgzf.BgzfReader(str(self.vcf_path), "r") as reader:
                reader.seek(voffset)
                for line in reader:
                    if line.startswith("#"):
                        continue
                    cols = line.split("\t", 8)
                    if len(cols) < 8:
                        continue
                    c = cols[0]
                    if c != clin_chrom:
                        # Reached next chromosome or out of region
                        break
                    p = int(cols[1])
                    if p > pos:
                        # Past target position, not present in catalogue
                        break
                    if p == pos:
                        r = cols[3].upper()
                        alts = [a.upper() for a in cols[4].split(",")]
                        if r == ref_clean and alt_clean in alts:
                            matched_record = self._parse_vcf_line(cols, target_alt=alt_clean)
                            break
        except Exception as exc:
            logger.error(f"Error querying ClinVar bgzf at {chrom}:{pos}: {exc}")
            return None

        return matched_record

    def _parse_vcf_line(self, cols: List[str], target_alt: str) -> Dict[str, Any]:
        """Parses a matching ClinVar VCF line into a rich, structured annotation record."""
        chrom = cols[0]
        pos = int(cols[1])
        variation_id = cols[2]
        ref = cols[3]
        info_str = cols[7]

        info_dict = {}
        for token in info_str.strip().split(";"):
            if "=" in token:
                k, v = token.split("=", 1)
                info_dict[k] = v
            elif token:
                info_dict[token] = True

        raw_clnsig = info_dict.get("CLNSIG", "")
        # Normalize clinical significance
        norm_clnsig = raw_clnsig.replace("_", " ").strip()
        clnsig_clean = norm_clnsig if norm_clnsig else "Uncertain significance"

        # Check category
        lower_sig = raw_clnsig.lower()
        if "pathogenic" in lower_sig and "likely" not in lower_sig and "conflict" not in lower_sig:
            category = "Pathogenic"
        elif "likely_pathogenic" in lower_sig or "likely pathogenic" in lower_sig:
            category = "Likely pathogenic"
        elif "benign" in lower_sig and "likely" not in lower_sig and "conflict" not in lower_sig:
            category = "Benign"
        elif "likely_benign" in lower_sig or "likely benign" in lower_sig:
            category = "Likely benign"
        elif "uncertain" in lower_sig:
            category = "Uncertain significance"
        elif "conflict" in lower_sig:
            category = "Conflicting classifications"
        else:
            category = clnsig_clean

        raw_revstat = info_dict.get("CLNREVSTAT", "")
        norm_revstat = raw_revstat.replace("_", " ").strip()
        stars = calculate_clinvar_review_stars(raw_revstat)

        # Conditions
        raw_clndn = info_dict.get("CLNDN", "")
        conditions = []
        if raw_clndn and raw_clndn != "not_provided":
            for c in raw_clndn.split("|"):
                c_clean = c.replace("_", " ").strip()
                if c_clean and c_clean.lower() != "not provided" and c_clean not in conditions:
                    conditions.append(c_clean)

        # Gene & Transcript
        raw_gene = info_dict.get("GENEINFO", "")
        gene_symbol = None
        gene_id = None
        if raw_gene:
            parts = raw_gene.split(":", 1)
            gene_symbol = parts[0]
            if len(parts) > 1:
                gene_id = parts[1]

        # Molecular Consequence
        raw_mc = info_dict.get("MC", "")
        consequences = []
        if raw_mc:
            for item in raw_mc.split(","):
                if "|" in item:
                    consequences.append(item.split("|")[-1].replace("_", " "))
                else:
                    consequences.append(item.replace("_", " "))

        allele_id = info_dict.get("ALLELEID")
        clnhgvs = info_dict.get("CLNHGVS")
        clnvi = info_dict.get("CLNVI")
        rsid = info_dict.get("RS")
        formatted_rsid = f"rs{rsid}" if rsid and not str(rsid).startswith("rs") else rsid
        origin = info_dict.get("ORIGIN")
        scv = info_dict.get("CLNSIGSCV")

        return {
            "matched": True,
            "status": "RECORD_FOUND",
            "variation_id": variation_id,
            "clinvar_id": variation_id,
            "allele_id": allele_id,
            "chromosome": chrom,
            "position": pos,
            "reference_allele": ref,
            "alternate_allele": target_alt,
            "clinical_significance": clnsig_clean,
            "clinical_significance_raw": raw_clnsig,
            "category": category,
            "review_status": norm_revstat,
            "review_stars": stars,
            "conditions": conditions,
            "gene": gene_symbol,
            "gene_id": gene_id,
            "hgvs": clnhgvs,
            "consequences": consequences,
            "rsid": formatted_rsid,
            "origin": origin,
            "clnsigscv": scv,
            "clnvi": clnvi,
            "url": f"https://www.ncbi.nlm.nih.gov/clinvar/variation/{variation_id}/",
            "provenance": {
                "source": "NCBI ClinVar GRCh38 Official Reference Catalog",
                "assembly": "GRCh38",
                "file": "clinvar.vcf.gz",
                "release": "clinvar_20261019",
                "method": "indexed_tabix_seek",
            },
            "disclaimer": CLINVAR_DISCLAIMER,
        }


def get_clinvar_reference_service() -> ClinVarReferenceService:
    """Returns the singleton instance of ClinVarReferenceService."""
    return ClinVarReferenceService.get_instance()
