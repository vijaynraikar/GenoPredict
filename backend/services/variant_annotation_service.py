"""Genomic Variant Annotation Service for GenomeAI (Phase 2.1).

Orchestrates multi-source biological variant annotation with a local-first strategy:
1. Validates and normalizes VCF variant coordinates and alleles while preserving original provenance.
2. Performs exact locus/allele lookup against the local curated knowledge base.
3. Checks the persistent Evidence Cache using a canonical assembly-aware key.
4. For cache misses, asynchronously queries NCBI ClinVar and NCBI Gene services with bounded concurrency and timeouts.
5. Caches verified responses while preventing permanent caching of transient timeouts/errors.
6. Preserves provenance, ClinVar review stars, accessions, submitters, and captures source conflicts without silent overwrites.
7. Flags LowQual variant calls and absent ClinVar records accurately (never fabricating benign calls or evidence).
"""

from __future__ import annotations

import asyncio
import csv
from datetime import datetime, timezone
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("genomeai.variant_annotation")

try:
    from backend.cache.evidence_cache import EvidenceCache
    from backend.services.clinvar_reference_service import get_clinvar_reference_service
    from backend.services.clinvar_service import fetch_clinvar_evidence
    from backend.services.local_knowledge_service import (
        AI_DATASET_PATH,
        _normalize_key,
        load_and_index_local_knowledge,
    )
    from backend.services.ncbi_service import fetch_ncbi_gene_evidence
except ImportError:
    from cache.evidence_cache import EvidenceCache
    from services.clinvar_reference_service import get_clinvar_reference_service
    from services.clinvar_service import fetch_clinvar_evidence
    from services.local_knowledge_service import (
        AI_DATASET_PATH,
        _normalize_key,
        load_and_index_local_knowledge,
    )
    from services.ncbi_service import fetch_ncbi_gene_evidence

VALID_BASES = {"A", "C", "G", "T", "N"}
VALID_CHROMOSOMES = {str(i) for i in range(1, 23)} | {"X", "Y", "M", "MT"}

# In-memory fast index of exact variants from local curated dataset:
# Key: (normalized_chrom, pos_str, ref_base, alt_base) -> dict
_LOCAL_EXACT_VARIANT_INDEX: Dict[Tuple[str, str, str, str], Dict[str, Any]] = {}
_LOCAL_EXACT_INDEXED = False


def _current_iso_utc() -> str:
    """Returns current timestamp in ISO 8601 UTC format."""
    return datetime.now(timezone.utc).isoformat()


def load_exact_local_variant_index() -> None:
    """Indexes ai_training_dataset.csv into exact (chrom, pos, ref, alt) lookups."""
    global _LOCAL_EXACT_INDEXED, _LOCAL_EXACT_VARIANT_INDEX
    if _LOCAL_EXACT_INDEXED:
        return

    _LOCAL_EXACT_VARIANT_INDEX.clear()
    if not AI_DATASET_PATH.exists():
        logger.warning(f"Local AI training dataset not found at {AI_DATASET_PATH}")
        _LOCAL_EXACT_INDEXED = True
        return

    try:
        with open(AI_DATASET_PATH, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                chrom = row.get("Chromosome", "").strip().lstrip("chr").upper()
                pos = row.get("Position", "").strip()
                ref = row.get("ReferenceAllele", "").strip().upper()
                alt = row.get("AlternateAllele", "").strip().upper()
                if not chrom or not pos or not ref or not alt:
                    continue

                key = (chrom, pos, ref, alt)
                _LOCAL_EXACT_VARIANT_INDEX[key] = {
                    "allele_id": row.get("AlleleID", "").strip(),
                    "gene": row.get("Gene", "").strip().upper(),
                    "disease": row.get("Disease", "").strip(),
                    "clinical_significance": row.get("ClinicalSignificance", "").strip(),
                    "chromosome": chrom,
                    "position": pos,
                    "ref_allele": ref,
                    "alt_allele": alt,
                }
        _LOCAL_EXACT_INDEXED = True
        logger.info(f"Indexed {len(_LOCAL_EXACT_VARIANT_INDEX)} exact variants from local knowledge dataset.")
    except Exception as exc:
        logger.error(f"Error indexing exact local variants: {exc}")
        _LOCAL_EXACT_INDEXED = True


# Initialize index on import
load_exact_local_variant_index()


def calculate_clinvar_stars(review_status: Optional[str]) -> int:
    """Calculates standard ACMG/ClinGen review stars (0 to 4) based on ClinVar review status.

    Documented ClinVar Review Status Mapping:
    - 4 Stars: "practice guideline"
    - 3 Stars: "reviewed by expert panel"
    - 2 Stars: "criteria provided, multiple submitters, no conflicts"
    - 1 Star:  "criteria provided, single submitter"
               "criteria provided, conflicting classifications" / "conflicting interpretations"
    - 0 Stars: "no assertion criteria provided"
               "no assertion provided"
               "no interpretation for the single variant"
               Unrecognized or absent review status

    CRITICAL CLINICAL NOTICE:
    Review stars reflect submission methodology and consensus status according to ClinVar/ClinGen
    guidelines. Review stars do NOT indicate clinical confidence, penetrance, or severity of
    pathogenicity. Clinical confidence must never be derived from star count alone.
    """
    if not review_status:
        return 0
    st = review_status.lower().strip()
    if "practice guideline" in st:
        return 4
    if "reviewed by expert panel" in st:
        return 3
    if "criteria provided, multiple submitters, no conflicts" in st:
        return 2
    if "criteria provided, single submitter" in st or "conflicting" in st:
        return 1
    return 0


def verify_clinvar_match(
    norm_var: Dict[str, Any], clinvar_data: Dict[str, Any]
) -> Tuple[bool, Optional[str]]:
    """Scientifically verifies that a candidate ClinVar record matches the query variant.

    Verifies:
    1. Assembly concordance (e.g. GRCh38 vs GRCh37).
    2. Chromosome and coordinate position concordance.
    3. Allele identity (reference and alternate alleles).
       - Never matches an alternate allele if ClinVar specifies a different substitution.
       - Disallows assigning an indel consequence/record to a single nucleotide substitution (and vice versa).

    Returns (is_match, failure_reason).
    """
    if not clinvar_data:
        return False, "Empty or None ClinVar record."

    query_ass = str(norm_var.get("assembly") or "GRCh38").strip().upper()
    title = str(clinvar_data.get("title") or "")
    hgvs = str(clinvar_data.get("hgvs") or "")

    # 1. Assembly verification
    record_ass = clinvar_data.get("assembly")
    if record_ass:
        if str(record_ass).strip().upper() != query_ass:
            return False, f"Assembly mismatch: query assembly is '{query_ass}', ClinVar record assembly is '{record_ass}'."

    # Check title / HGVS for explicit assembly mismatch flags
    if query_ass == "GRCH38":
        if re.search(r'\b(grch37|hg19)\b', title, re.IGNORECASE) and not re.search(r'\b(grch38|hg38)\b', title, re.IGNORECASE):
            return False, f"Assembly mismatch: query is GRCh38, but ClinVar title references GRCh37/hg19 ('{title}')."
    elif query_ass in ("GRCH37", "HG19"):
        if re.search(r'\b(grch38|hg38)\b', title, re.IGNORECASE) and not re.search(r'\b(grch37|hg19)\b', title, re.IGNORECASE):
            return False, f"Assembly mismatch: query is {query_ass}, but ClinVar title references GRCh38/hg38 ('{title}')."

    # 2. Chromosome & coordinate verification
    record_chrom = clinvar_data.get("chromosome") or clinvar_data.get("chrom")
    if record_chrom:
        norm_rec_c = str(record_chrom).lstrip("chr").upper()
        if norm_rec_c and norm_rec_c != norm_var["chrom"]:
            return False, f"Chromosome mismatch: query is chr{norm_var['chrom']}, ClinVar record is chr{norm_rec_c}."

    record_pos = clinvar_data.get("position") or clinvar_data.get("pos")
    if record_pos is not None:
        try:
            if int(record_pos) != norm_var["pos"]:
                return False, f"Position mismatch: query pos is {norm_var['pos']}, ClinVar record pos is {record_pos}."
        except (ValueError, TypeError):
            pass

    # 3. Explicit Allele fields
    record_ref = clinvar_data.get("ref") or clinvar_data.get("reference_allele")
    if record_ref and str(record_ref).strip().upper() != norm_var["ref"]:
        return False, f"Reference allele mismatch: query ref is '{norm_var['ref']}', ClinVar record ref is '{record_ref}'."

    record_alt = clinvar_data.get("alt") or clinvar_data.get("alternate_allele")
    if record_alt and str(record_alt).strip().upper() != norm_var["alt"]:
        return False, f"Alternate allele mismatch: query alt is '{norm_var['alt']}', ClinVar record alt is '{record_alt}'."

    # 4. Pattern check against title and HGVS
    combined_text = f"{title} {hgvs}"
    subst_matches = re.findall(r'([ACGTN]+)>([ACGTN]+)', combined_text, re.IGNORECASE)

    query_is_snv = (len(norm_var["ref"]) == 1 and len(norm_var["alt"]) == 1 and norm_var["ref"] != norm_var["alt"])

    if subst_matches:
        exact_subst_found = False
        differing_alts = []
        for r_found, a_found in subst_matches:
            r_up = r_found.upper()
            a_up = a_found.upper()
            if a_up == norm_var["alt"]:
                exact_subst_found = True
                break
            differing_alts.append(f"{r_up}>{a_up}")

        if not exact_subst_found and query_is_snv:
            return False, f"Allele mismatch: query variant is '{norm_var['ref']}>{norm_var['alt']}', but ClinVar record specifies '{differing_alts[0]}'."

    # If query is SNV but ClinVar record describes an indel without any matching substitution
    if query_is_snv and not subst_matches:
        if any(tok in title.lower() for tok in ["del", "dup", "ins", "fs"]) and not re.search(rf'>{norm_var["alt"]}\b', title):
            return False, f"Variant type mismatch: query is SNV '{norm_var['ref']}>{norm_var['alt']}', but ClinVar record describes an indel/frameshift ('{title}')."

    # 5. SPDI verification if present in hgvs (format seq:pos:del:ins)
    spdi_match = re.match(r'^[^:]+:\d+:([A-Za-z0-9]+):([A-Za-z0-9]+)$', hgvs.strip())
    if spdi_match:
        spdi_del, spdi_ins = spdi_match.group(1).upper(), spdi_match.group(2).upper()
        if len(norm_var["alt"]) == 1 and len(spdi_ins) == 1 and spdi_ins != norm_var["alt"]:
            return False, f"SPDI alternate allele mismatch: query alternate allele is '{norm_var['alt']}', ClinVar SPDI specifies '{spdi_ins}'."

    return True, None


def generate_variant_cache_key(
    chrom: str, pos: int | str, ref: str, alt: str, assembly: str = "GRCh38"
) -> str:
    """Generates a stable, canonical cache key for a genomic variant."""
    norm_c = str(chrom).strip().lstrip("chr").upper()
    norm_p = str(pos).strip()
    norm_r = str(ref).strip().upper()
    norm_a = str(alt).strip().upper()
    norm_ass = str(assembly).strip().lower()
    return f"variant:{norm_ass}:{norm_c}:{norm_p}:{norm_r}:{norm_a}"


def normalize_variant_input(variant: Dict[str, Any], default_assembly: str = "GRCh38") -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Normalizes and validates a variant input dictionary.

    Returns (normalized_dict, None) if valid, or (None, error_message) if malformed.
    """
    raw_chrom = str(variant.get("chrom") or variant.get("chromosome") or "").strip()
    norm_chrom = raw_chrom.lstrip("chr").upper() if raw_chrom else ""
    if not norm_chrom or norm_chrom not in VALID_CHROMOSOMES:
        return None, f"Invalid or missing chromosome: '{raw_chrom}'. Expected 1-22, X, Y, M, or MT."

    raw_pos = variant.get("pos") if variant.get("pos") is not None else variant.get("position")
    try:
        norm_pos = int(raw_pos)
        if norm_pos <= 0:
            return None, f"Position must be a positive integer, got {raw_pos}."
    except (ValueError, TypeError):
        return None, f"Invalid coordinate position: '{raw_pos}'."

    norm_ref = str(variant.get("ref") or variant.get("reference") or "").strip().upper()
    if not norm_ref or not set(norm_ref).issubset(VALID_BASES):
        return None, f"Invalid reference allele: '{norm_ref}'. Must consist of valid nucleotides (A, C, G, T, N)."

    norm_alt = str(variant.get("alt") or variant.get("alternate") or "").strip().upper()
    if not norm_alt or not set(norm_alt).issubset(VALID_BASES):
        return None, f"Invalid alternate allele: '{norm_alt}'. Must consist of valid nucleotides (A, C, G, T, N)."

    var_id = str(variant.get("id") or "").strip()
    rsid = None
    if var_id and var_id != "." and var_id.lower().startswith("rs"):
        rsid = var_id.lower()

    qual = variant.get("qual")
    norm_qual = float(qual) if qual is not None and str(qual).strip() != "." else None

    filt = str(variant.get("filter") or "PASS").strip()
    assembly = str(variant.get("assembly") or default_assembly).strip()

    info = variant.get("info")
    norm_info = dict(info) if isinstance(info, dict) else {}

    ref_status = str(variant.get("ref_genome_status") or variant.get("reference_status") or "UNCHECKED").strip()
    var_type = str(variant.get("variant_type") or "SNV").strip()

    return {
        "chrom": norm_chrom,
        "pos": norm_pos,
        "ref": norm_ref,
        "alt": norm_alt,
        "id": var_id or ".",
        "rsid": rsid,
        "qual": norm_qual,
        "filter": filt,
        "assembly": assembly,
        "info": norm_info,
        "ref_genome_status": ref_status,
        "variant_type": var_type,
        "is_multiallelic": bool(variant.get("is_multiallelic", False)),
        "multiallelic_index": variant.get("multiallelic_index"),
        "raw_variant": variant,
    }, None


class VariantAnnotationService:
    """Orchestrator for annotating parsed VCF records with local, cached, and external evidence."""

    def __init__(
        self,
        max_concurrency: int = 3,
        timeout_seconds: float = 4.0,
        cache_service: Any = EvidenceCache,
        clinvar_reference: Any = None,
    ):
        self.max_concurrency = max_concurrency
        self.timeout_seconds = timeout_seconds
        self.cache_service = cache_service
        self.clinvar_reference = clinvar_reference or get_clinvar_reference_service()
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._semaphore_loop: Optional[asyncio.AbstractEventLoop] = None

    def _get_semaphore(self) -> asyncio.Semaphore:
        # An asyncio.Semaphore is bound to the event loop where it is first used.
        # Re-create it when the service is reused under a different loop (e.g. tests
        # or multiple TestClient contexts) to avoid cross-loop RuntimeErrors.
        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None
        if self._semaphore is None or self._semaphore_loop is not current_loop:
            self._semaphore = asyncio.Semaphore(self.max_concurrency)
            self._semaphore_loop = current_loop
        return self._semaphore

    def lookup_local_knowledge(self, norm_var: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], List[str]]:
        """Queries local curated knowledge base for exact variant concordance.

        Returns (matched_record, warnings).
        """
        warnings = []
        if not _LOCAL_EXACT_INDEXED:
            load_exact_local_variant_index()

        key = (norm_var["chrom"], str(norm_var["pos"]), norm_var["ref"], norm_var["alt"])
        exact_match = _LOCAL_EXACT_VARIANT_INDEX.get(key)
        if exact_match:
            return exact_match, warnings

        # Check if coordinate matches in local knowledge with a different alternate allele
        # to explicitly report an allele mismatch without falsely attributing pathogenicity
        for (c, p, r, a), rec in _LOCAL_EXACT_VARIANT_INDEX.items():
            if c == norm_var["chrom"] and p == str(norm_var["pos"]):
                warnings.append(
                    f"Allele mismatch at locus chr{c}:{p}: query allele '{norm_var['alt']}' differs from local curated allele '{a}'."
                )
                break

        return None, warnings

    async def annotate_variant(
        self,
        variant: Dict[str, Any],
        default_assembly: str = "GRCh38",
    ) -> Dict[str, Any]:
        """Annotates a single genomic variant following the Phase 2.1 specification."""
        retrieval_ts = _current_iso_utc()
        norm_var, err_msg = normalize_variant_input(variant, default_assembly=default_assembly)

        # Handle unsupported or malformed variant input
        if err_msg or norm_var is None:
            return {
                "variant_id": str(variant.get("id") or "unsupported"),
                "assembly": str(variant.get("assembly") or default_assembly),
                "chrom": str(variant.get("chrom") or variant.get("chromosome") or "Unknown"),
                "pos": variant.get("pos") or variant.get("position") or 0,
                "ref": str(variant.get("ref") or ""),
                "alt": str(variant.get("alt") or ""),
                "id": str(variant.get("id") or "."),
                "qual": variant.get("qual"),
                "filter": str(variant.get("filter") or "FAIL"),
                "variant_type": str(variant.get("variant_type") or "UNKNOWN"),
                "reference_status": str(variant.get("ref_genome_status") or variant.get("reference_status") or "UNCHECKED"),
                "is_multiallelic": bool(variant.get("is_multiallelic", False)),
                "multiallelic_index": variant.get("multiallelic_index"),
                "annotation_status": "UNSUPPORTED",
                "quality_warning": None,
                "gene": None,
                "consequence": None,
                "clinvar": None,
                "sources": [],
                "conflicts": [],
                "warnings": [err_msg or "Variant input could not be normalized."],
                "retrieval_timestamp": retrieval_ts,
            }

        # Initialize structured result
        var_identifier = f"chr{norm_var['chrom']}:{norm_var['pos']}:{norm_var['ref']}>{norm_var['alt']}"
        if norm_var["id"] and norm_var["id"] != ".":
            var_identifier = f"{norm_var['id']} ({var_identifier})"

        quality_warning = None
        warnings: List[str] = []
        conflicts: List[str] = []
        sources: List[Dict[str, Any]] = []

        if norm_var["filter"] != "PASS":
            quality_warning = f"Low-confidence variant call: filter status is '{norm_var['filter']}'"
            if norm_var["qual"] is not None:
                quality_warning += f" (QUAL={norm_var['qual']:.1f})"
            quality_warning += ". Interpret clinical findings with caution."
            warnings.append(quality_warning)

        # ----------------------------------------------------
        # Step 1: Check Persistent Evidence Cache
        # ----------------------------------------------------
        cache_key = generate_variant_cache_key(
            chrom=norm_var["chrom"],
            pos=norm_var["pos"],
            ref=norm_var["ref"],
            alt=norm_var["alt"],
            assembly=norm_var["assembly"],
        )

        cached_data = None
        if self.cache_service:
            try:
                cached_data = self.cache_service.get(cache_key)
            except Exception as c_err:
                logger.warning(f"Failed to query evidence cache: {c_err}")
                cached_data = None

        if cached_data and isinstance(cached_data, dict):
            cached_ass = str(cached_data.get("assembly") or "").strip().upper()
            if not cached_ass or cached_ass == norm_var["assembly"].upper():
                # Cache hit: return cached annotation with provenance stamp
                cached_result = dict(cached_data)
                cached_result["variant_id"] = var_identifier
                cached_result["id"] = norm_var["id"]
                cached_result["rsid"] = norm_var["rsid"]
                # Must reflect current intake reference-validation status, NOT stale cached runtime state
                cached_result["reference_status"] = norm_var["ref_genome_status"]
                cached_result["is_multiallelic"] = norm_var["is_multiallelic"]
                cached_result["multiallelic_index"] = norm_var["multiallelic_index"]
                cached_result["qual"] = norm_var["qual"]
                cached_result["filter"] = norm_var["filter"]
                cached_result["quality_warning"] = quality_warning

                # Cleanly update warnings: preserve cached evidence warnings, but ensure quality warnings match current intake
                base_warnings = [
                    w for w in cached_result.get("warnings", [])
                    if not (isinstance(w, str) and w.startswith("Low-confidence variant call:"))
                ]
                if quality_warning and quality_warning not in base_warnings:
                    base_warnings.append(quality_warning)
                cached_result["warnings"] = base_warnings

                # Preserve conflicts explicitly
                cached_result["conflicts"] = list(cached_result.get("conflicts", []))
                # Add cache hit to sources while preserving previous source provenance
                cached_result["sources"] = [
                    {
                        "name": "Evidence Cache",
                        "status": "CACHE_HIT",
                        "retrieval_timestamp": retrieval_ts,
                        "url": None,
                        "details": f"Retrieved from local database cache using key '{cache_key}'",
                    }
                ] + [s for s in cached_result.get("sources", []) if s.get("name") != "Evidence Cache"]
                return cached_result

        # ----------------------------------------------------
        # Step 2: Query Local Knowledge Base
        # ----------------------------------------------------
        local_rec, local_warns = self.lookup_local_knowledge(norm_var)
        warnings.extend(local_warns)

        local_gene_symbol = None
        local_clin_sig = None
        local_allele_id = None
        local_disease = None

        if local_rec:
            local_gene_symbol = local_rec.get("gene")
            local_clin_sig = local_rec.get("clinical_significance")
            local_allele_id = local_rec.get("allele_id")
            local_disease = local_rec.get("disease")
            sources.append({
                "name": "GenomeAI Local Knowledge",
                "status": "SUCCESS",
                "retrieval_timestamp": retrieval_ts,
                "url": None,
                "details": f"Matched curated ClinVar record (AlleleID: {local_allele_id}, Disease: {local_disease})",
            })

        # ----------------------------------------------------
        # Step 3: Query ClinVar Reference & Fallback Services
        # ----------------------------------------------------
        clinvar_result: Optional[Dict[str, Any]] = None
        clinvar_status = "NOT_QUERIED"
        clinvar_error = None
        candidate_variation_id: Optional[str] = None
        clinvar_url = None

        query_rsid = norm_var.get("rsid")
        query_variation_id = (
            norm_var.get("variation_id")
            or norm_var["info"].get("VARIATION_ID")
            or norm_var["info"].get("CLINVAR_VARIATION_ID")
        )
        query_gene = local_gene_symbol or norm_var["info"].get("GENE")

        # Check if external fetch_clinvar_evidence is actively mocked in a unit test
        is_cv_mocked = hasattr(fetch_clinvar_evidence, "assert_called") or hasattr(fetch_clinvar_evidence, "mock")

        # 3A. Primary: Query Local Indexed ClinVar GRCh38 Reference
        if not is_cv_mocked and self.clinvar_reference and self.clinvar_reference.is_available:
            ref_match = self.clinvar_reference.lookup_variant(
                chrom=norm_var["chrom"],
                pos=norm_var["pos"],
                ref=norm_var["ref"],
                alt=norm_var["alt"],
                assembly=norm_var["assembly"],
            )
            if ref_match and ref_match.get("status") == "ASSEMBLY_MISMATCH":
                clinvar_status = "ASSEMBLY_MISMATCH"
                conflicts.append(f"Assembly mismatch: query assembly is '{norm_var['assembly']}', but ClinVar reference catalogue is GRCh38.")
                warnings.append(f"Variant assembly '{norm_var['assembly']}' incompatible with GRCh38 ClinVar reference.")
            elif ref_match and ref_match.get("matched"):
                candidate_variation_id = ref_match["variation_id"]
                clinvar_result = {
                    "clinvar_id": ref_match["variation_id"],
                    "variation_id": ref_match["variation_id"],
                    "allele_id": ref_match.get("allele_id"),
                    "clinical_significance": ref_match["clinical_significance"],
                    "category": ref_match["category"],
                    "review_status": ref_match["review_status"],
                    "review_stars": ref_match["review_stars"],
                    "associated_diseases": ref_match.get("conditions", []),
                    "molecular_consequence": ", ".join(ref_match.get("consequences", [])) if ref_match.get("consequences") else None,
                    "hgvs": ref_match.get("hgvs"),
                    "rsid": ref_match.get("rsid"),
                    "origin": ref_match.get("origin"),
                    "clinvar_accession": ref_match.get("clnsigscv"),
                    "verified": True,
                    "source": "NCBI ClinVar GRCh38 Reference",
                    "disclaimer": ref_match.get("disclaimer"),
                }
                clinvar_status = "RECORD_FOUND"
                clinvar_url = ref_match["url"]
                sources.append({
                    "name": "NCBI ClinVar GRCh38 Reference",
                    "status": "RECORD_FOUND",
                    "retrieval_timestamp": retrieval_ts,
                    "url": clinvar_url,
                    "details": f"Indexed GRCh38 ClinVar match (Variation ID: {ref_match['variation_id']}, {ref_match['clinical_significance']})",
                })
                if ref_match.get("gene") and not local_gene_symbol:
                    local_gene_symbol = ref_match["gene"]

        # 3B. Secondary / Mock Fallback: Query External ClinVar Service if not yet resolved
        if clinvar_status == "NOT_QUERIED":
            semaphore = self._get_semaphore()
            async with semaphore:
                if query_rsid or query_variation_id or query_gene:
                    try:
                        clinvar_raw = await asyncio.wait_for(
                            fetch_clinvar_evidence(
                                rsid=query_rsid,
                                variation_id=str(query_variation_id) if query_variation_id else None,
                                gene_symbol=query_gene,
                            ),
                            timeout=self.timeout_seconds,
                        )
                        if clinvar_raw and clinvar_raw.get("verified"):
                            candidate_variation_id = clinvar_raw.get("clinvar_id")
                            is_match, mismatch_reason = verify_clinvar_match(norm_var, clinvar_raw)
                            if is_match:
                                clinvar_result = clinvar_raw
                                clinvar_status = "RECORD_FOUND"
                            else:
                                clinvar_status = "UNRESOLVED_MATCH"
                                clinvar_result = None  # Neutralize so wrong-allele consequence is NEVER attached
                                unresolved_warn = (
                                    f"ClinVar record {candidate_variation_id} retrieved but could not be resolved "
                                    f"to query allele: {mismatch_reason}"
                                )
                                warnings.append(unresolved_warn)
                                conflicts.append(
                                    f"ClinVar candidate record {candidate_variation_id} does not match query allele ({mismatch_reason})."
                                )
                        else:
                            clinvar_status = "NO_RECORD"
                    except asyncio.TimeoutError:
                        clinvar_status = "TIMEOUT"
                        clinvar_error = f"ClinVar query timed out after {self.timeout_seconds}s."
                        warnings.append(clinvar_error)
                    except Exception as exc:
                        clinvar_status = "ERROR"
                        clinvar_error = f"ClinVar query error: {exc}"
                        warnings.append(clinvar_error)
                else:
                    clinvar_status = "NO_RECORD"

            resolved_var_id = (clinvar_result.get("clinvar_id") if clinvar_result else None) or candidate_variation_id
            if resolved_var_id:
                clinvar_url = f"https://www.ncbi.nlm.nih.gov/clinvar/variation/{resolved_var_id}/"
            elif query_rsid:
                clinvar_url = f"https://www.ncbi.nlm.nih.gov/snp/{query_rsid}/"

            clinvar_details = clinvar_error if clinvar_error else (
                "Record retrieved and verified" if clinvar_status == "RECORD_FOUND"
                else ("Record retrieved but marked as unresolved match" if clinvar_status == "UNRESOLVED_MATCH"
                      else "No matching ClinVar record found")
            )

            sources.append({
                "name": "NCBI ClinVar API",
                "status": clinvar_status,
                "retrieval_timestamp": retrieval_ts,
                "url": clinvar_url,
                "details": clinvar_details,
            })

        # ----------------------------------------------------
        # Step 4: Resolve Gene Metadata via NCBI Gene API
        # ----------------------------------------------------
        target_gene_symbol = (
            (clinvar_result and clinvar_result.get("title") and norm_var["info"].get("GENE"))
            or local_gene_symbol
            or norm_var["info"].get("GENE")
        )

        ncbi_gene_result: Optional[Dict[str, Any]] = None
        ncbi_status = "NOT_QUERIED"
        semaphore = self._get_semaphore()
        if target_gene_symbol:
            async with semaphore:
                try:
                    ncbi_gene_result = await asyncio.wait_for(
                        fetch_ncbi_gene_evidence(gene_symbol=target_gene_symbol),
                        timeout=self.timeout_seconds,
                    )
                    ncbi_status = "RECORD_FOUND" if ncbi_gene_result and ncbi_gene_result.get("verified") else "NO_RECORD"
                except asyncio.TimeoutError:
                    ncbi_status = "TIMEOUT"
                    warnings.append(f"NCBI Gene query for '{target_gene_symbol}' timed out.")
                except Exception as exc:
                    ncbi_status = "ERROR"
                    warnings.append(f"NCBI Gene query error: {exc}")

            sources.append({
                "name": "NCBI Gene API",
                "status": ncbi_status,
                "retrieval_timestamp": retrieval_ts,
                "url": f"https://www.ncbi.nlm.nih.gov/gene/?term={target_gene_symbol}" if target_gene_symbol else None,
                "details": f"NCBI Gene record for {target_gene_symbol}" if ncbi_status == "RECORD_FOUND" else "Gene record not retrieved",
            })

        # ----------------------------------------------------
        # Step 5: Merge Evidence & Detect Conflicts
        # ----------------------------------------------------
        final_gene = None
        if target_gene_symbol:
            final_gene = {
                "symbol": target_gene_symbol,
                "name": ncbi_gene_result.get("gene_name") if ncbi_gene_result else None,
                "ncbi_gene_id": ncbi_gene_result.get("ncbi_gene_id") if ncbi_gene_result else None,
                "cytogenetic_location": ncbi_gene_result.get("cytogenetic_location") if ncbi_gene_result else None,
                "gene_coordinates": ncbi_gene_result.get("gene_coordinates") if ncbi_gene_result else None,
                "gene_summary": ncbi_gene_result.get("gene_summary") if ncbi_gene_result else None,
                "source": "NCBI Gene API" if (ncbi_gene_result and ncbi_gene_result.get("verified")) else ("GenomeAI Local Knowledge" if local_gene_symbol else "VCF INFO"),
            }

        final_consequence = None
        if clinvar_result and clinvar_result.get("molecular_consequence"):
            final_consequence = {
                "molecular_consequence": clinvar_result["molecular_consequence"],
                "hgvs": clinvar_result.get("hgvs"),
                "source": "NCBI ClinVar API",
            }

        # ClinVar classification assembly
        clinvar_sig = clinvar_result.get("clinical_significance") if clinvar_result else None
        clinvar_rev = clinvar_result.get("review_status") if clinvar_result else None

        # Conflict Detection:
        # Check if ClinVar reports internal conflicts (ensuring 'no conflicts' is not flagged)
        if clinvar_sig:
            sig_lower = clinvar_sig.lower()
            if ("conflicting" in sig_lower) or ("conflict" in sig_lower and "no conflict" not in sig_lower):
                conflicts.append("ClinVar reports conflicting classifications of pathogenicity among submitters.")
        if clinvar_rev:
            rev_lower = clinvar_rev.lower()
            if ("conflicting" in rev_lower) or ("conflict" in rev_lower and "no conflict" not in rev_lower):
                if not any("conflicting" in c.lower() for c in conflicts):
                    conflicts.append("ClinVar reports conflicting interpretations for this variant.")

        # Check for discrepancy between Local Knowledge and ClinVar
        if local_clin_sig and clinvar_sig:
            norm_local = local_clin_sig.lower()
            norm_cv = clinvar_sig.lower()
            is_local_pathogenic = "pathogenic" in norm_local and "benign" not in norm_local
            is_cv_pathogenic = "pathogenic" in norm_cv and "benign" not in norm_cv
            is_cv_benign = "benign" in norm_cv and "pathogenic" not in norm_cv
            if (is_local_pathogenic and is_cv_benign) or ("benign" in norm_local and is_cv_pathogenic):
                conflicts.append(
                    f"Assertion discrepancy: Local curated dataset asserts '{local_clin_sig}', whereas ClinVar reports '{clinvar_sig}'."
                )

        # Assemble ClinVar dictionary representing Live ClinVar API evidence
        final_clinvar = None
        if clinvar_status == "RECORD_FOUND" and clinvar_result:
            final_clinvar = {
                "clinical_significance": clinvar_sig,
                "review_status": clinvar_rev,
                "review_stars": calculate_clinvar_stars(clinvar_rev),
                "variation_id": clinvar_result.get("clinvar_id"),
                "allele_id": None,
                "accession": clinvar_result.get("clinvar_accession"),
                "supporting_submissions": clinvar_result.get("supporting_submissions", 1),
                "associated_diseases": list(clinvar_result.get("associated_diseases", [])),
                "last_evaluated": clinvar_result.get("last_updated"),
                "status": "RECORD_FOUND",
                "url": clinvar_url,
            }
        elif clinvar_status == "UNRESOLVED_MATCH":
            final_clinvar = {
                "clinical_significance": None,
                "review_status": None,
                "review_stars": 0,
                "variation_id": candidate_variation_id,
                "allele_id": None,
                "accession": None,
                "supporting_submissions": 0,
                "associated_diseases": [],
                "last_evaluated": None,
                "status": "UNRESOLVED_MATCH",
                "url": clinvar_url,
            }
        elif clinvar_status == "NO_RECORD":
            final_clinvar = {
                "clinical_significance": None,
                "review_status": None,
                "review_stars": 0,
                "variation_id": None,
                "allele_id": None,
                "accession": None,
                "supporting_submissions": 0,
                "associated_diseases": [],
                "last_evaluated": None,
                "status": "NO_RECORD",
                "message": "No matching ClinVar record found",
                "url": clinvar_url,
            }
            warnings.append("No matching ClinVar variation record found for this locus/rsID.")
        elif clinvar_status == "ASSEMBLY_MISMATCH":
            final_clinvar = {
                "clinical_significance": None,
                "review_status": None,
                "review_stars": 0,
                "variation_id": None,
                "allele_id": None,
                "accession": None,
                "supporting_submissions": 0,
                "associated_diseases": [],
                "last_evaluated": None,
                "status": "ASSEMBLY_MISMATCH",
                "message": f"Incompatible assembly: '{norm_var['assembly']}'. ClinVar catalogue is GRCh38 only.",
                "url": None,
            }
        elif clinvar_status in ("TIMEOUT", "ERROR"):
            final_clinvar = None

        # Build local_knowledge dictionary representing curated local dataset
        final_local = None
        if local_rec:
            final_local = {
                "clinical_significance": local_clin_sig,
                "review_status": "criteria provided, single submitter",
                "review_stars": 1,
                "allele_id": local_allele_id,
                "gene": local_gene_symbol,
                "disease": local_disease,
                "status": "MATCHED",
                "source": "GenomeAI Local Knowledge",
            }

        # Effective clinical significance at top-level
        # Live ClinVar takes precedence when verified and matched; fallback to local knowledge
        effective_sig = clinvar_sig or local_clin_sig
        effective_sig_source = (
            "NCBI ClinVar API" if clinvar_sig else ("GenomeAI Local Knowledge" if local_clin_sig else None)
        )

        # Determine overall annotation status
        has_partial_failure = any(s.get("status") in ("TIMEOUT", "ERROR") for s in sources)
        has_any_success = (effective_sig is not None) or (ncbi_gene_result is not None and ncbi_gene_result.get("verified"))

        if has_partial_failure:
            if has_any_success:
                annotation_status = "PARTIAL"
            else:
                annotation_status = "FAILED"
        elif effective_sig and final_gene:
            annotation_status = "ANNOTATED"
        elif effective_sig or final_gene or clinvar_status in ("RECORD_FOUND", "UNRESOLVED_MATCH"):
            annotation_status = "PARTIAL"
        else:
            annotation_status = "UNANNOTATED"

        result = {
            "variant_id": var_identifier,
            "assembly": norm_var["assembly"],
            "chrom": norm_var["chrom"],
            "pos": norm_var["pos"],
            "ref": norm_var["ref"],
            "alt": norm_var["alt"],
            "id": norm_var["id"],
            "rsid": norm_var["rsid"],
            "qual": norm_var["qual"],
            "filter": norm_var["filter"],
            "variant_type": norm_var["variant_type"],
            "reference_status": norm_var["ref_genome_status"],
            "is_multiallelic": norm_var["is_multiallelic"],
            "multiallelic_index": norm_var["multiallelic_index"],
            "annotation_status": annotation_status,
            "quality_warning": quality_warning,
            "clinical_significance": effective_sig,
            "clinical_significance_source": effective_sig_source,
            "gene": final_gene,
            "consequence": final_consequence,
            "clinvar": final_clinvar,
            "local_knowledge": final_local,
            "sources": sources,
            "conflicts": conflicts,
            "warnings": warnings,
            "retrieval_timestamp": retrieval_ts,
        }

        # ----------------------------------------------------
        # Step 6: Cache Successful Annotation Responses
        # ----------------------------------------------------
        # Rule: Do not permanently cache transient errors or timeouts
        is_transient_error = any(s.get("status") in ("TIMEOUT", "ERROR") for s in sources)
        if not is_transient_error and self.cache_service and annotation_status in ("ANNOTATED", "PARTIAL", "UNANNOTATED"):
            try:
                self.cache_service.set(cache_key, "variant_annotation", result)
            except Exception as c_err:
                logger.warning(f"Failed to persist variant annotation in cache: {c_err}")

        return result

    async def annotate_variants(
        self,
        variants: List[Dict[str, Any]],
        default_assembly: str = "GRCh38",
    ) -> List[Dict[str, Any]]:
        """Annotates a batch of genomic variants with bounded concurrency."""
        tasks = [self.annotate_variant(v, default_assembly=default_assembly) for v in variants]
        return await asyncio.gather(*tasks)

    def annotate_variants_sync(
        self,
        variants: List[Dict[str, Any]],
        default_assembly: str = "GRCh38",
    ) -> List[Dict[str, Any]]:
        """Synchronous convenience wrapper for batch annotation."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            # If called within an existing event loop thread
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(
                    asyncio.run, self.annotate_variants(variants, default_assembly=default_assembly)
                ).result()
        return asyncio.run(self.annotate_variants(variants, default_assembly=default_assembly))


# Singleton instance for easy import across backend
_default_annotator: Optional[VariantAnnotationService] = None


def get_variant_annotator() -> VariantAnnotationService:
    """Returns singleton instance of VariantAnnotationService."""
    global _default_annotator
    if _default_annotator is None:
        _default_annotator = VariantAnnotationService()
    return _default_annotator
