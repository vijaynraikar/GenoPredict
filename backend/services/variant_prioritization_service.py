"""Genomic Variant Prioritization Service for GenomeAI (Phase 2.2).

Deterministic, explainable rule engine that categorizes annotated genomic variants
into neutral clinical research review queues:
- REVIEW_HIGH: Verified evidence warrants earlier expert review.
- REVIEW_STANDARD: Review warranted, but available evidence does not justify higher priority.
- REVIEW_UNCERTAIN: Evidence is conflicting, low quality, discordant, or insufficient.
- REVIEW_UNANNOTATED: No usable clinical or gene annotation available.

CRITICAL CLINICAL SAFETY PRINCIPLES:
1. Workflow triage only: Prioritization is an operational research-review triage aid,
   NOT a clinical diagnosis, prognostic determination, or formal ACMG/AMP classification.
2. Every result mandates manual review: `requires_manual_review = True` is unconditionally
   enforced across all variants and categories.
3. Strict Precedence: Technical barriers, retrieval failures, unresolved alleles,
   conflicting assertions, reference genome mismatches, and sequencing quality defects
   are evaluated BEFORE any pathogenic or benign promotion rules.
4. No false benign inferences: Missing evidence, external API timeouts, novel variants,
   or unannotated loci are NEVER treated as benign.
5. No gene-only actionability: A well-known disease gene (e.g., BRCA1, TP53) without
   verified pathogenic evidence does not trigger high review priority.
6. Local vs Live transparency: Curated local knowledge is explicitly distinguished from
   live NCBI ClinVar assertions in rationale and evidence completeness.
"""

from __future__ import annotations

import copy
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger("genomeai.variant_prioritization")

RULE_VERSION = "2.2.0"
QUALITY_SCORE_HEURISTIC_THRESHOLD = 30.0


class VariantPrioritizationService:
    """Deterministic, explainable rule orchestrator for variant research prioritization."""

    def __init__(self, quality_threshold: float = QUALITY_SCORE_HEURISTIC_THRESHOLD):
        self.quality_threshold = quality_threshold

    def prioritize_variant(self, annotated_variant: Dict[str, Any]) -> Dict[str, Any]:
        """Prioritizes a single annotated genomic variant using deterministic waterfall rules.

        Preserves the input annotation strictly intact inside `annotated_variant`.
        Enforces `requires_manual_review = True` for all outputs.
        """
        # Deep copy to guarantee input annotation immutability
        preserved_annotation = copy.deepcopy(annotated_variant)

        var_id = str(annotated_variant.get("variant_id") or "Unknown")
        ref = str(annotated_variant.get("ref") or "")
        alt = str(annotated_variant.get("alt") or "")
        qual = annotated_variant.get("qual")
        filt = str(annotated_variant.get("filter") or "PASS").strip()
        ann_status = str(annotated_variant.get("annotation_status") or "UNANNOTATED").strip().upper()
        ref_status = str(
            annotated_variant.get("reference_status") or annotated_variant.get("ref_genome_status") or "UNCHECKED"
        ).strip().upper()

        clinvar = annotated_variant.get("clinvar") if isinstance(annotated_variant.get("clinvar"), dict) else {}
        local_k = (
            annotated_variant.get("local_knowledge")
            if isinstance(annotated_variant.get("local_knowledge"), dict)
            else {}
        )
        gene = annotated_variant.get("gene") if isinstance(annotated_variant.get("gene"), dict) else {}
        consequence = (
            annotated_variant.get("consequence") if isinstance(annotated_variant.get("consequence"), dict) else {}
        )
        existing_conflicts = list(annotated_variant.get("conflicts") or [])
        quality_warning = annotated_variant.get("quality_warning")
        warnings = list(annotated_variant.get("warnings") or [])
        sources = list(annotated_variant.get("sources") or [])
        is_multiallelic = bool(annotated_variant.get("is_multiallelic", False))
        multiallelic_index = annotated_variant.get("multiallelic_index")

        # Clinical significance fields
        clinvar_sig = clinvar.get("clinical_significance")
        clinvar_rev = clinvar.get("review_status")
        clinvar_stars = clinvar.get("review_stars", 0)
        clinvar_status = clinvar.get("status")

        local_sig = local_k.get("clinical_significance")
        effective_sig = annotated_variant.get("clinical_significance") or clinvar_sig or local_sig
        sig_source = annotated_variant.get("clinical_significance_source")

        # Initialize structured evidence & diagnostic containers
        priority_reasons: List[str] = []
        supporting_evidence: List[Dict[str, Any]] = []
        conflicting_evidence: List[str] = list(existing_conflicts)
        quality_warnings: List[str] = []
        limitations: List[str] = []

        if quality_warning and quality_warning not in quality_warnings:
            quality_warnings.append(quality_warning)

        # Record explicit limitations for multiallelic and unchecked reference states
        if is_multiallelic:
            limitations.append(
                f"Variant call is multiallelic (index: {multiallelic_index}); prioritization evaluates this specific alternate allele '{alt}'."
            )

        if ref_status in ("UNCHECKED", "UNAVAILABLE", ""):
            limitations.append(
                f"Reference genome concordance status is '{ref_status}'; reference allele could not be independently validated against assembly FASTA. Evidence completeness cannot be confirmed as COMPLETE."
            )

        # Detect internal ClinVar conflicts (ensuring 'no conflicts' is not treated as a conflict)
        if clinvar_sig:
            sig_lower = str(clinvar_sig).lower()
            if "conflicting" in sig_lower or ("conflict" in sig_lower and "no conflict" not in sig_lower):
                if "ClinVar reports conflicting classifications of pathogenicity among submitters." not in conflicting_evidence:
                    conflicting_evidence.append("ClinVar reports conflicting classifications of pathogenicity among submitters.")
        if clinvar_rev:
            rev_lower = str(clinvar_rev).lower()
            if "conflicting" in rev_lower or ("conflict" in rev_lower and "no conflict" not in rev_lower):
                if not any("conflicting" in c.lower() for c in conflicting_evidence):
                    conflicting_evidence.append("ClinVar reports conflicting interpretations for this variant.")

        # Detect local vs live assertion discrepancies
        if local_sig and clinvar_sig:
            norm_local = str(local_sig).lower()
            norm_cv = str(clinvar_sig).lower()
            is_local_pathogenic = "pathogenic" in norm_local and "benign" not in norm_local
            is_cv_pathogenic = "pathogenic" in norm_cv and "benign" not in norm_cv
            is_local_benign = "benign" in norm_local and "pathogenic" not in norm_local
            is_cv_benign = "benign" in norm_cv and "pathogenic" not in norm_cv
            if (is_local_pathogenic and is_cv_benign) or (is_local_benign and is_cv_pathogenic):
                disc_msg = f"Assertion discrepancy: Local curated dataset asserts '{local_sig}', whereas ClinVar reports '{clinvar_sig}'."
                if disc_msg not in conflicting_evidence:
                    conflicting_evidence.append(disc_msg)

        # ----------------------------------------------------
        # Waterfall Rule Evaluation (Strict Precedence R1 -> R10)
        # ----------------------------------------------------

        # Rule 1 (R1): Malformed or Unsupported Variant Input
        if ann_status == "UNSUPPORTED" or not ref or not alt:
            priority_category = "REVIEW_UNANNOTATED"
            priority_label = "Unannotated Variant (Unsupported Input)"
            evidence_completeness = "INSUFFICIENT"
            priority_reasons.append(
                "Variant coordinates or alleles could not be normalized into standard genomic representation."
            )
            for w in warnings:
                if w not in priority_reasons:
                    priority_reasons.append(w)
            limitations.append("Malformed or unsupported variant record cannot be clinically triaged.")

            return self._format_result(
                var_id=var_id,
                category=priority_category,
                label=priority_label,
                reasons=priority_reasons,
                supporting=supporting_evidence,
                conflicting=conflicting_evidence,
                quality_warnings=quality_warnings,
                completeness=evidence_completeness,
                limitations=limitations,
                preserved_annotation=preserved_annotation,
            )

        # Rule 2 (R2): Total Upstream Retrieval Failure (Timeouts / Network Errors)
        if ann_status == "FAILED" or (
            any(s.get("status") in ("TIMEOUT", "ERROR") for s in sources)
            and not effective_sig
            and not (gene and gene.get("symbol"))
        ):
            priority_category = "REVIEW_UNANNOTATED"
            priority_label = "Unannotated Variant (Annotation Retrieval Failure)"
            evidence_completeness = "INSUFFICIENT"
            priority_reasons.append(
                "External evidence retrieval failed due to network timeout or API exception; no clinical data obtained."
            )
            for w in warnings:
                if ("timed out" in w.lower() or "error" in w.lower()) and w not in priority_reasons:
                    priority_reasons.append(w)
            limitations.append(
                "Missing external evidence cannot be assumed benign; manual database lookup or re-query is required."
            )

            return self._format_result(
                var_id=var_id,
                category=priority_category,
                label=priority_label,
                reasons=priority_reasons,
                supporting=supporting_evidence,
                conflicting=conflicting_evidence,
                quality_warnings=quality_warnings,
                completeness=evidence_completeness,
                limitations=limitations,
                preserved_annotation=preserved_annotation,
            )

        # Rule 3 (R3): Unresolved Allele Match
        is_unresolved_match = (
            clinvar_status == "UNRESOLVED_MATCH"
            or annotated_variant.get("allele_match_status") == "UNRESOLVED"
            or any(s.get("status") == "UNRESOLVED_MATCH" for s in sources)
            or any("does not match query allele" in str(c).lower() for c in conflicting_evidence)
            or any("unresolved" in str(w).lower() and "allele" in str(w).lower() for w in warnings)
        )
        if is_unresolved_match:
            priority_category = "REVIEW_UNCERTAIN"
            priority_label = "Uncertain Review Priority (Unresolved Allele Match)"
            evidence_completeness = "PARTIAL"
            priority_reasons.append(
                "ClinVar returned a candidate record, but coordinate, assembly, or alternate allele concordance could not be verified."
            )
            for w in warnings:
                if ("unresolved" in w.lower() or "allele mismatch" in w.lower() or "variant type mismatch" in w.lower()) and w not in priority_reasons:
                    priority_reasons.append(w)
            limitations.append(
                "Consequence and clinical significance from mismatched candidate records are strictly suppressed to avoid false attribution."
            )

            return self._format_result(
                var_id=var_id,
                category=priority_category,
                label=priority_label,
                reasons=priority_reasons,
                supporting=supporting_evidence,
                conflicting=conflicting_evidence,
                quality_warnings=quality_warnings,
                completeness=evidence_completeness,
                limitations=limitations,
                preserved_annotation=preserved_annotation,
            )

        # Rule 4 (R4): Conflicting Assertions (Internal ClinVar or Local vs Live Discrepancy)
        if conflicting_evidence:
            priority_category = "REVIEW_UNCERTAIN"
            priority_label = "Uncertain Review Priority (Conflicting Evidence)"
            evidence_completeness = "CONFLICTING"
            priority_reasons.append(
                "Conflicting clinical interpretations reported among submitters or between evidence sources."
            )
            for c in conflicting_evidence:
                if c not in priority_reasons:
                    priority_reasons.append(c)
            limitations.append(
                "Conflicting assertions cannot be resolved by automation; expert multidisciplinary case review is required."
            )

            return self._format_result(
                var_id=var_id,
                category=priority_category,
                label=priority_label,
                reasons=priority_reasons,
                supporting=supporting_evidence,
                conflicting=conflicting_evidence,
                quality_warnings=quality_warnings,
                completeness=evidence_completeness,
                limitations=limitations,
                preserved_annotation=preserved_annotation,
            )

        # Rule 5 (R5): Reference Genome Discordance
        if ref_status in ("MISMATCH", "INDEL_COORDINATE_WARNING", "DISCORDANT", "REFERENCE_MISMATCH") or "MISMATCH" in ref_status:
            priority_category = "REVIEW_UNCERTAIN"
            priority_label = "Uncertain Review Priority (Reference Genome Mismatch)"
            evidence_completeness = "PARTIAL"
            priority_reasons.append(
                f"Reference allele '{ref}' does not match reference genome assembly at this coordinate ({ref_status})."
            )
            limitations.append(
                "Locus discordance indicates possible liftover artifact, alignment error, or reverse-complement strand discrepancy."
            )

            return self._format_result(
                var_id=var_id,
                category=priority_category,
                label=priority_label,
                reasons=priority_reasons,
                supporting=supporting_evidence,
                conflicting=conflicting_evidence,
                quality_warnings=quality_warnings,
                completeness=evidence_completeness,
                limitations=limitations,
                preserved_annotation=preserved_annotation,
            )

        # Rule 6 (R6): Low-Quality Call / Quality Filtering Barriers
        is_low_quality = (filt != "PASS") or (qual is not None and qual < self.quality_threshold)
        norm_sig = str(effective_sig or "").lower()
        is_pathogenic_claim = "pathogenic" in norm_sig and "benign" not in norm_sig

        if is_low_quality:
            qual_str = f"{qual:.1f}" if isinstance(qual, (int, float)) else str(qual)
            msg = f"Variant call quality is low (FILTER='{filt}', QUAL={qual_str})."
            if msg not in quality_warnings:
                quality_warnings.append(msg)

            # If clinical assertion would otherwise be Pathogenic, demote to REVIEW_UNCERTAIN
            if is_pathogenic_claim:
                priority_category = "REVIEW_UNCERTAIN"
                priority_label = "Uncertain Review Priority (Low-Quality Variant Call)"
                evidence_completeness = "PARTIAL"
                priority_reasons.append(
                    f"Variant carries a potential pathogenic assertion, but sequencing quality is low (FILTER='{filt}', QUAL={qual_str})."
                )
                priority_reasons.append("High priority is withheld until sequencing call is visually verified.")
                limitations.append(
                    f"Quality threshold (QUAL < {self.quality_threshold} or non-PASS filter) is a workflow heuristic; manual BAM/CRAM review required."
                )

                return self._format_result(
                    var_id=var_id,
                    category=priority_category,
                    label=priority_label,
                    reasons=priority_reasons,
                    supporting=supporting_evidence,
                    conflicting=conflicting_evidence,
                    quality_warnings=quality_warnings,
                    completeness=evidence_completeness,
                    limitations=limitations,
                    preserved_annotation=preserved_annotation,
                )

        # Rule 7 (R7): Variant of Uncertain Significance (VUS)
        if "uncertain significance" in norm_sig or "vus" in norm_sig:
            priority_category = "REVIEW_UNCERTAIN"
            priority_label = "Uncertain Review Priority (Variant of Uncertain Significance)"
            evidence_completeness = (
                "COMPLETE" if (clinvar.get("variation_id") and gene.get("symbol") and ref_status == "MATCH") else "PARTIAL"
            )
            priority_reasons.append("ClinVar or clinical assertion classifies variant as Variant of Uncertain Significance (VUS).")
            if clinvar.get("variation_id"):
                supporting_evidence.append({
                    "source": "NCBI ClinVar API",
                    "variation_id": clinvar.get("variation_id"),
                    "accession": clinvar.get("accession"),
                    "review_stars": clinvar_stars,
                })
            limitations.append("Current clinical evidence is insufficient to classify variant as definitively pathogenic or benign.")

            return self._format_result(
                var_id=var_id,
                category=priority_category,
                label=priority_label,
                reasons=priority_reasons,
                supporting=supporting_evidence,
                conflicting=conflicting_evidence,
                quality_warnings=quality_warnings,
                completeness=evidence_completeness,
                limitations=limitations,
                preserved_annotation=preserved_annotation,
            )

        # Rule 8 (R8): Verified Pathogenic / Likely Pathogenic
        if is_pathogenic_claim:
            priority_category = "REVIEW_HIGH"
            is_live_clinvar = clinvar_status == "RECORD_FOUND" and clinvar.get("variation_id")

            if is_live_clinvar:
                priority_label = f"High Review Priority (Live ClinVar {clinvar.get('clinical_significance')})"
                evidence_completeness = "COMPLETE" if (gene.get("symbol") and ref_status == "MATCH") else "PARTIAL"
                priority_reasons.append(
                    f"Live ClinVar reports '{clinvar.get('clinical_significance')}' with {clinvar_stars} review stars ({clinvar_rev or 'Status unstated'})."
                )
                priority_reasons.append(
                    f"ClinVar Variation ID: {clinvar.get('variation_id')}, Accession: {clinvar.get('accession')} ({clinvar.get('supporting_submissions', 1)} submissions)."
                )
                if clinvar.get("associated_diseases"):
                    priority_reasons.append(f"Associated disease(s): {', '.join(clinvar.get('associated_diseases'))}")

                supporting_evidence.append({
                    "source": "NCBI ClinVar API",
                    "variation_id": clinvar.get("variation_id"),
                    "accession": clinvar.get("accession"),
                    "clinical_significance": clinvar.get("clinical_significance"),
                    "review_stars": clinvar_stars,
                    "review_status": clinvar_rev,
                    "associated_diseases": clinvar.get("associated_diseases", []),
                })
            else:
                # Sourced strictly from GenomeAI local knowledge
                priority_label = f"High Review Priority (GenomeAI Local Knowledge {local_sig})"
                evidence_completeness = "PARTIAL"
                priority_reasons.append(
                    f"GenomeAI curated knowledge asserts '{local_sig}' (AlleleID: {local_k.get('allele_id')})."
                )
                priority_reasons.append("Live NCBI ClinVar API returned no record for this variant locus.")
                if local_k.get("disease"):
                    priority_reasons.append(f"Associated disease: {local_k.get('disease')}")

                supporting_evidence.append({
                    "source": "GenomeAI Local Knowledge",
                    "allele_id": local_k.get("allele_id"),
                    "clinical_significance": local_sig,
                    "disease": local_k.get("disease"),
                })
                limitations.append(
                    "Evidence originates from internal curated training dataset; lack of live ClinVar record warrants manual verification."
                )

            if consequence.get("molecular_consequence"):
                supporting_evidence.append({
                    "source": consequence.get("source") or "Consequence Annotator",
                    "molecular_consequence": consequence.get("molecular_consequence"),
                    "hgvs": consequence.get("hgvs"),
                })

            limitations.append(
                "High review priority indicates urgency of review in research workflows, NOT a clinical diagnosis or ACMG/AMP classification."
            )

            return self._format_result(
                var_id=var_id,
                category=priority_category,
                label=priority_label,
                reasons=priority_reasons,
                supporting=supporting_evidence,
                conflicting=conflicting_evidence,
                quality_warnings=quality_warnings,
                completeness=evidence_completeness,
                limitations=limitations,
                preserved_annotation=preserved_annotation,
            )

        # Rule 9 (R9): Verified Benign / Likely Benign
        is_benign_claim = "benign" in norm_sig and "pathogenic" not in norm_sig
        if is_benign_claim:
            priority_category = "REVIEW_STANDARD"
            priority_label = f"Standard Review Priority ({effective_sig})"
            evidence_completeness = (
                "COMPLETE" if (gene.get("symbol") and clinvar.get("variation_id") and ref_status == "MATCH") else "PARTIAL"
            )
            priority_reasons.append(
                f"Clinical assertion reports '{effective_sig}' ({sig_source or 'Clinical assertion'}). Available evidence does not warrant earlier review."
            )
            if clinvar.get("variation_id"):
                priority_reasons.append(
                    f"ClinVar Variation ID: {clinvar.get('variation_id')}, Accession: {clinvar.get('accession')} ({clinvar_stars} stars)."
                )
                supporting_evidence.append({
                    "source": "NCBI ClinVar API",
                    "variation_id": clinvar.get("variation_id"),
                    "accession": clinvar.get("accession"),
                    "clinical_significance": clinvar.get("clinical_significance"),
                    "review_stars": clinvar_stars,
                })
            limitations.append(
                "Standard review priority indicates available evidence does not warrant earlier review; this does NOT claim or guarantee that all disease associations, secondary phenotypes, or low-penetrance risks are excluded."
            )
            limitations.append(
                "Standard priority variants remain documented in laboratory records; benign status does not preclude reporting if phenotypically indicated."
            )

            return self._format_result(
                var_id=var_id,
                category=priority_category,
                label=priority_label,
                reasons=priority_reasons,
                supporting=supporting_evidence,
                conflicting=conflicting_evidence,
                quality_warnings=quality_warnings,
                completeness=evidence_completeness,
                limitations=limitations,
                preserved_annotation=preserved_annotation,
            )

        # Rule 10 (R10): Partial Annotation / Gene Only / Ambiguous Consequence / Novel
        gene_symbol = gene.get("symbol") if gene else None
        if gene_symbol:
            priority_category = "REVIEW_UNCERTAIN"
            priority_label = f"Uncertain Review Priority (Uncharacterized Variant in {gene_symbol})"
            evidence_completeness = "PARTIAL"
            priority_reasons.append(
                f"Gene locus identified as '{gene_symbol}', but no clinical assertions found in ClinVar or local curated knowledge."
            )
            if consequence.get("molecular_consequence"):
                priority_reasons.append(f"Predicted molecular consequence: {consequence.get('molecular_consequence')}.")
                supporting_evidence.append({
                    "source": consequence.get("source") or "Consequence Annotator",
                    "molecular_consequence": consequence.get("molecular_consequence"),
                    "hgvs": consequence.get("hgvs"),
                })
            else:
                priority_reasons.append("Molecular consequence is uncharacterized or ambiguous.")
                limitations.append("Consequence prediction is missing; cannot infer functional severity from gene name alone.")

            limitations.append(
                f"Gene identity ('{gene_symbol}') alone does not indicate clinical actionability or pathogenicity."
            )

            return self._format_result(
                var_id=var_id,
                category=priority_category,
                label=priority_label,
                reasons=priority_reasons,
                supporting=supporting_evidence,
                conflicting=conflicting_evidence,
                quality_warnings=quality_warnings,
                completeness=evidence_completeness,
                limitations=limitations,
                preserved_annotation=preserved_annotation,
            )

        # Completely Unannotated Variant
        priority_category = "REVIEW_UNANNOTATED"
        priority_label = "Unannotated Variant (No Records Found)"
        evidence_completeness = "INSUFFICIENT"
        priority_reasons.append(
            "No clinical, consequence, or gene records retrieved for this genomic coordinate."
        )
        for w in warnings:
            if w not in priority_reasons:
                priority_reasons.append(w)
        limitations.append(
            "Absence of database records does NOT indicate benignity; variant may be novel, rare, or uncharacterized."
        )

        return self._format_result(
            var_id=var_id,
            category=priority_category,
            label=priority_label,
            reasons=priority_reasons,
            supporting=supporting_evidence,
            conflicting=conflicting_evidence,
            quality_warnings=quality_warnings,
            completeness=evidence_completeness,
            limitations=limitations,
            preserved_annotation=preserved_annotation,
        )

    def _format_result(
        self,
        var_id: str,
        category: str,
        label: str,
        reasons: List[str],
        supporting: List[Dict[str, Any]],
        conflicting: List[str],
        quality_warnings: List[str],
        completeness: str,
        limitations: List[str],
        preserved_annotation: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Assembles the final validated prioritization payload."""
        return {
            "variant_id": var_id,
            "priority_category": category,
            "priority_label": label,
            "priority_reasons": reasons,
            "supporting_evidence": supporting,
            "conflicting_evidence": conflicting,
            "quality_warnings": quality_warnings,
            "evidence_completeness": completeness,
            "requires_manual_review": True,  # Mandatory: ALWAYS True for every result
            "limitations": limitations,
            "rule_version": RULE_VERSION,
            "annotated_variant": preserved_annotation,  # Input annotation strictly preserved
        }

    def prioritize_variants(self, annotated_variants: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Prioritizes a batch of annotated variants deterministically."""
        return [self.prioritize_variant(v) for v in annotated_variants]


# Global singleton instance
_default_prioritizer: Optional[VariantPrioritizationService] = None


def get_variant_prioritizer() -> VariantPrioritizationService:
    """Returns singleton instance of VariantPrioritizationService."""
    global _default_prioritizer
    if _default_prioritizer is None:
        _default_prioritizer = VariantPrioritizationService()
    return _default_prioritizer


def prioritize_variant(annotated_variant: Dict[str, Any]) -> Dict[str, Any]:
    """Convenience helper to prioritize a single variant."""
    return get_variant_prioritizer().prioritize_variant(annotated_variant)


def prioritize_variants(annotated_variants: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Convenience helper to prioritize a batch of variants."""
    return get_variant_prioritizer().prioritize_variants(annotated_variants)
