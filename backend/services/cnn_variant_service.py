"""Genomic Sequence-Context Analysis Service for GenomeAI.

Constructs paired 201-nucleotide reference and alternate DNA sequence windows
around genomic variants and executes inference using the production 10-class CNN.

IMPORTANT SCIENTIFIC & CLINICAL PRINCIPLES:
1. Strict Reference Validation: Every REF allele is verified against the GRCh38
   reference genome assembly before alternate window construction.
2. Exact Window Preservation: Every input sequence is guaranteed to be exactly
   201 nucleotides, matching the CNN's receptive field.
3. Model Integrity: Loads 'best_cnn_model.keras' unchanged (10 classes, IDs 0-9).
   No retraining, no weight modification, no label alterations.
4. Honest Comparison: Output differences (P_alt - P_ref) represent sequence motif
   sensitivity, NOT ACMG clinical classifications or calibrated disease risk.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

logger = logging.getLogger("genomeai.cnn_variant_service")

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GENOME_PATH = (
    PROJECT_ROOT
    / "datasets"
    / "raw"
    / "ncbi"
    / "ncbi_dataset"
    / "ncbi_dataset"
    / "data"
    / "GCF_000001405.40"
    / "GCF_000001405.40_GRCh38.p14_genomic.fna"
)

# Canonical 10-Class Disease Labels
CNN_10_CLASS_LABELS: Dict[int, str] = {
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

# Tokenization Vocabulary (Matches Training Exactly)
TOKEN_MAP: Dict[str, int] = {
    "A": 0,
    "T": 1,
    "G": 2,
    "C": 3,
    "N": 4,
}

EXPECTED_WINDOW_SIZE = 201
MAX_SUPPORTED_INDEL_LEN = 50

EXPLORATORY_DISCLAIMER = (
    "Exploratory CNN sequence-context analysis. The underlying deep learning model "
    "was trained on genomic sequence pattern classification across 10 disease/healthy "
    "classes, NOT specifically for variant pathogenicity effect. Score differences "
    "reflect sequence-level motif sensitivity and do NOT constitute clinical pathogenicity, "
    "ACMG criteria, calibrated disease probabilities, or medical diagnosis."
)


class WindowResult:
    """Encapsulates the constructed reference and alternate 201-nt windows."""

    def __init__(
        self,
        status: str,
        reason: str,
        reference_sequence: Optional[str] = None,
        alternate_sequence: Optional[str] = None,
        window_start: Optional[int] = None,
        window_end: Optional[int] = None,
        variant_type: Optional[str] = None,
        mutation_offset: Optional[int] = None,
        provenance: Optional[Dict[str, Any]] = None,
    ):
        self.status = status
        self.reason = reason
        self.reference_sequence = reference_sequence
        self.alternate_sequence = alternate_sequence
        self.window_start = window_start
        self.window_end = window_end
        self.variant_type = variant_type
        self.mutation_offset = mutation_offset
        self.provenance = provenance or {}

    @property
    def is_eligible(self) -> bool:
        return (
            self.status == "SUCCESS"
            and self.reference_sequence is not None
            and self.alternate_sequence is not None
            and len(self.reference_sequence) == EXPECTED_WINDOW_SIZE
            and len(self.alternate_sequence) == EXPECTED_WINDOW_SIZE
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "reason": self.reason,
            "is_eligible": self.is_eligible,
            "reference_sequence": self.reference_sequence,
            "alternate_sequence": self.alternate_sequence,
            "window_start": self.window_start,
            "window_end": self.window_end,
            "variant_type": self.variant_type,
            "mutation_offset": self.mutation_offset,
            "provenance": self.provenance,
        }


class SequenceWindowBuilder:
    """Extracts reference sequence and constructs alternate sequence windows from GRCh38."""

    CHROMOSOME_MAP: Dict[str, str] = {
        "1": "NC_000001.11",
        "2": "NC_000002.12",
        "3": "NC_000003.12",
        "4": "NC_000004.12",
        "5": "NC_000005.10",
        "6": "NC_000006.12",
        "7": "NC_000007.14",
        "8": "NC_000008.11",
        "9": "NC_000009.12",
        "10": "NC_000010.11",
        "11": "NC_000011.10",
        "12": "NC_000012.12",
        "13": "NC_000013.11",
        "14": "NC_000014.9",
        "15": "NC_000015.10",
        "16": "NC_000016.10",
        "17": "NC_000017.11",
        "18": "NC_000018.10",
        "19": "NC_000019.10",
        "20": "NC_000020.11",
        "21": "NC_000021.9",
        "22": "NC_000022.11",
        "X": "NC_000023.11",
        "Y": "NC_000024.10",
        "MT": "NC_012920.1",
        "M": "NC_012920.1",
    }

    def __init__(
        self,
        genome_path: Optional[Union[str, Path]] = None,
        fasta: Any = None,
    ):
        self.genome_path = Path(genome_path) if genome_path else DEFAULT_GENOME_PATH
        self.fasta = fasta
        self.is_available = fasta is not None
        if not self.is_available:
            self._initialize()

    def _initialize(self) -> None:
        if not self.genome_path.exists():
            logger.info("Reference genome FASTA not found at %s", self.genome_path)
            self.is_available = False
            return

        fai_path = Path(f"{self.genome_path}.fai")
        if not fai_path.exists():
            logger.warning(
                "Reference genome index (.fai) not found at %s. Disabling direct extraction.",
                fai_path,
            )
            self.is_available = False
            return

        try:
            from pyfaidx import Fasta

            self.fasta = Fasta(
                str(self.genome_path),
                sequence_always_upper=True,
                build_index=False,
                rebuild=False,
            )
            self.is_available = True
            logger.info("SequenceWindowBuilder initialized successfully with GRCh38.")
        except Exception as exc:
            logger.warning("Could not initialize pyfaidx Fasta: %s", exc)
            self.is_available = False

    def normalize_chromosome(self, chrom: str) -> str:
        s = str(chrom).strip()
        if s.lower().startswith("chr"):
            s = s[3:]
        return s.upper()

    def get_chrom_key(self, norm_chrom: str) -> Optional[str]:
        if not self.is_available or self.fasta is None:
            return None
        # Check mapping first (e.g. "17" -> "NC_000017.11")
        mapped = self.CHROMOSOME_MAP.get(norm_chrom)
        if mapped and mapped in self.fasta:
            return mapped
        if norm_chrom in self.fasta:
            return norm_chrom
        if f"chr{norm_chrom}" in self.fasta:
            return f"chr{norm_chrom}"
        return None

    def construct_windows(
        self,
        chrom: str,
        pos: int,
        ref: str,
        alt: str,
        variant_type: Optional[str] = None,
    ) -> WindowResult:
        """Constructs verified reference and alternate 201-nt sequence windows."""
        if not self.is_available or self.fasta is None:
            return WindowResult(
                status="GENOME_UNAVAILABLE",
                reason="GRCh38 reference genome data file is not available.",
            )

        norm_chrom = self.normalize_chromosome(chrom)
        chrom_key = self.get_chrom_key(norm_chrom)
        if not chrom_key:
            return WindowResult(
                status="UNSUPPORTED_CHROMOSOME",
                reason=f"Chromosome '{chrom}' could not be resolved in GRCh38 assembly.",
            )

        ref_upper = str(ref).strip().upper()
        alt_upper = str(alt).strip().upper()

        if not ref_upper or not alt_upper:
            return WindowResult(
                status="INVALID_INPUT",
                reason="REF and ALT alleles must be non-empty strings.",
            )

        chrom_len = len(self.fasta[chrom_key])
        if pos < 1 or pos > chrom_len:
            return WindowResult(
                status="OUT_OF_BOUNDS",
                reason=f"Genomic position {pos} is out of bounds for chromosome {norm_chrom} (1 to {chrom_len:,}).",
            )

        len_ref = len(ref_upper)
        len_alt = len(alt_upper)

        # Infer variant type if not provided
        if not variant_type:
            if len_ref == 1 and len_alt == 1:
                variant_type = "SNV"
            elif len_ref == len_alt:
                variant_type = "MNV"
            elif len_ref < len_alt:
                variant_type = "INSERTION"
            else:
                variant_type = "DELETION"

        # Check maximum supported indel size
        if abs(len_alt - len_ref) > MAX_SUPPORTED_INDEL_LEN or max(len_ref, len_alt) > MAX_SUPPORTED_INDEL_LEN:
            return WindowResult(
                status="UNSUPPORTED_INDEL_SIZE",
                reason=(
                    f"Variant length (REF={len_ref}, ALT={len_alt}) exceeds maximum supported "
                    f"receptive field threshold ({MAX_SUPPORTED_INDEL_LEN} bp)."
                ),
                variant_type=variant_type,
            )

        # 1. Validate Reference Allele
        ref_slice_start = pos - 1
        ref_slice_end = ref_slice_start + len_ref
        if ref_slice_end > chrom_len:
            return WindowResult(
                status="OUT_OF_BOUNDS",
                reason="Reference allele extends beyond chromosome end.",
                variant_type=variant_type,
            )

        actual_ref_base = self.fasta[chrom_key][ref_slice_start:ref_slice_end].seq.upper()
        if actual_ref_base != ref_upper:
            return WindowResult(
                status="REF_MISMATCH",
                reason=(
                    f"Reference allele mismatch at chr{norm_chrom}:{pos}. "
                    f"VCF specified '{ref_upper}', but GRCh38 contains '{actual_ref_base}'."
                ),
                variant_type=variant_type,
            )

        # 2. Window Construction by Variant Type
        target_len = EXPECTED_WINDOW_SIZE  # 201

        if variant_type == "SNV":
            # Canonical 100 bp flanking upstream and downstream
            flank_up = 100
            flank_down = 100
            slice_start = pos - 1 - flank_up
            slice_end = pos + flank_down

            pad_left = max(0, -slice_start)
            pad_right = max(0, slice_end - chrom_len)
            actual_start = max(0, slice_start)
            actual_end = min(chrom_len, slice_end)

            raw_ref_seq = self.fasta[chrom_key][actual_start:actual_end].seq.upper()
            ref_seq = ("N" * pad_left) + raw_ref_seq + ("N" * pad_right)

            if len(ref_seq) != target_len:
                return WindowResult(
                    status="EXTRACTION_ERROR",
                    reason=f"Extracted SNV reference sequence length {len(ref_seq)} != {target_len}.",
                    variant_type=variant_type,
                )

            # Alternate sequence replaces the central base at index 100
            mutation_offset = 100
            alt_seq_list = list(ref_seq)
            alt_seq_list[mutation_offset] = alt_upper
            alt_seq = "".join(alt_seq_list)

            provenance = {
                "flank_upstream": flank_up,
                "flank_downstream": flank_down,
                "pad_left": pad_left,
                "pad_right": pad_right,
                "mutation_offset": mutation_offset,
                "variant_length_ref": len_ref,
                "variant_length_alt": len_alt,
            }

            return WindowResult(
                status="SUCCESS",
                reason="Paired 201-nt sequence windows successfully constructed for SNV.",
                reference_sequence=ref_seq,
                alternate_sequence=alt_seq,
                window_start=slice_start + 1,
                window_end=slice_end,
                variant_type="SNV",
                mutation_offset=mutation_offset,
                provenance=provenance,
            )

        elif variant_type == "MNV":
            # Multi-nucleotide substitution of equal length
            flank_up = (target_len - len_ref) // 2
            flank_down = target_len - len_ref - flank_up
            slice_start = pos - 1 - flank_up
            slice_end = pos - 1 + len_ref + flank_down

            pad_left = max(0, -slice_start)
            pad_right = max(0, slice_end - chrom_len)
            actual_start = max(0, slice_start)
            actual_end = min(chrom_len, slice_end)

            raw_ref_seq = self.fasta[chrom_key][actual_start:actual_end].seq.upper()
            ref_seq = ("N" * pad_left) + raw_ref_seq + ("N" * pad_right)

            mutation_offset = flank_up
            alt_seq = (
                ref_seq[:mutation_offset]
                + alt_upper
                + ref_seq[mutation_offset + len_ref :]
            )

            provenance = {
                "flank_upstream": flank_up,
                "flank_downstream": flank_down,
                "pad_left": pad_left,
                "pad_right": pad_right,
                "mutation_offset": mutation_offset,
                "variant_length_ref": len_ref,
                "variant_length_alt": len_alt,
            }

            return WindowResult(
                status="SUCCESS",
                reason="Paired 201-nt sequence windows successfully constructed for MNV.",
                reference_sequence=ref_seq,
                alternate_sequence=alt_seq,
                window_start=slice_start + 1,
                window_end=slice_end,
                variant_type="MNV",
                mutation_offset=mutation_offset,
                provenance=provenance,
            )

        elif variant_type == "INSERTION":
            # Net insertion: len_alt > len_ref.
            # Preserve 100 bp upstream flank; adjust downstream flank on alternate sequence
            # so that alternate sequence contains the full insertion and has exactly 201 bp.
            flank_up = 100
            flank_down_ref = target_len - flank_up - len_ref
            slice_start = pos - 1 - flank_up
            slice_end_ref = pos - 1 + len_ref + flank_down_ref

            pad_left = max(0, -slice_start)
            pad_right_ref = max(0, slice_end_ref - chrom_len)
            actual_start = max(0, slice_start)
            actual_end_ref = min(chrom_len, slice_end_ref)

            raw_ref_seq = self.fasta[chrom_key][actual_start:actual_end_ref].seq.upper()
            ref_seq = ("N" * pad_left) + raw_ref_seq + ("N" * pad_right_ref)

            # Downstream flank needed for alternate to equal exactly 201 bp:
            # flank_up + len_alt + flank_down_alt = 201 => flank_down_alt = 201 - flank_up - len_alt
            flank_down_alt = target_len - flank_up - len_alt
            slice_end_alt = pos - 1 + len_ref + flank_down_alt

            pad_right_alt = max(0, slice_end_alt - chrom_len)
            actual_end_alt = min(chrom_len, slice_end_alt)

            raw_downstream_alt = (
                self.fasta[chrom_key][pos - 1 + len_ref : actual_end_alt].seq.upper()
                if actual_end_alt > pos - 1 + len_ref
                else ""
            )
            downstream_alt = raw_downstream_alt + ("N" * pad_right_alt)

            upstream_seq = ref_seq[:flank_up]
            alt_seq = upstream_seq + alt_upper + downstream_alt

            mutation_offset = flank_up
            provenance = {
                "flank_upstream": flank_up,
                "flank_downstream_ref": flank_down_ref,
                "flank_downstream_alt": flank_down_alt,
                "pad_left": pad_left,
                "pad_right_ref": pad_right_ref,
                "pad_right_alt": pad_right_alt,
                "mutation_offset": mutation_offset,
                "variant_length_ref": len_ref,
                "variant_length_alt": len_alt,
            }

            return WindowResult(
                status="SUCCESS",
                reason="Paired 201-nt sequence windows successfully constructed for insertion.",
                reference_sequence=ref_seq,
                alternate_sequence=alt_seq,
                window_start=slice_start + 1,
                window_end=slice_end_ref,
                variant_type="INSERTION",
                mutation_offset=mutation_offset,
                provenance=provenance,
            )

        elif variant_type == "DELETION":
            # Net deletion: len_ref > len_alt.
            # To preserve 201 bp in alternate sequence without artificial gaps,
            # extend the downstream reference flank by (len_ref - len_alt) bp.
            flank_up = (target_len - len_ref) // 2
            flank_down_ref = target_len - len_ref - flank_up
            slice_start = pos - 1 - flank_up
            slice_end_ref = pos - 1 + len_ref + flank_down_ref

            pad_left = max(0, -slice_start)
            pad_right_ref = max(0, slice_end_ref - chrom_len)
            actual_start = max(0, slice_start)
            actual_end_ref = min(chrom_len, slice_end_ref)

            raw_ref_seq = self.fasta[chrom_key][actual_start:actual_end_ref].seq.upper()
            ref_seq = ("N" * pad_left) + raw_ref_seq + ("N" * pad_right_ref)

            # Alternate sequence needs additional downstream reference bases:
            net_del = len_ref - len_alt
            flank_down_alt = flank_down_ref + net_del
            slice_end_alt = pos - 1 + len_ref + flank_down_alt

            pad_right_alt = max(0, slice_end_alt - chrom_len)
            actual_end_alt = min(chrom_len, slice_end_alt)

            raw_downstream_alt = (
                self.fasta[chrom_key][pos - 1 + len_ref : actual_end_alt].seq.upper()
                if actual_end_alt > pos - 1 + len_ref
                else ""
            )
            downstream_alt = raw_downstream_alt + ("N" * pad_right_alt)

            mutation_offset = flank_up
            alt_seq = ref_seq[:mutation_offset] + alt_upper + downstream_alt

            provenance = {
                "flank_upstream": flank_up,
                "flank_downstream_ref": flank_down_ref,
                "flank_downstream_alt": flank_down_alt,
                "pad_left": pad_left,
                "pad_right_ref": pad_right_ref,
                "pad_right_alt": pad_right_alt,
                "mutation_offset": mutation_offset,
                "variant_length_ref": len_ref,
                "variant_length_alt": len_alt,
            }

            return WindowResult(
                status="SUCCESS",
                reason="Paired 201-nt sequence windows successfully constructed for deletion.",
                reference_sequence=ref_seq,
                alternate_sequence=alt_seq,
                window_start=slice_start + 1,
                window_end=slice_end_ref,
                variant_type="DELETION",
                mutation_offset=mutation_offset,
                provenance=provenance,
            )

        return WindowResult(
            status="UNSUPPORTED_VARIANT",
            reason=f"Variant type '{variant_type}' is not supported for 201-nt sequence window construction.",
            variant_type=variant_type,
        )


class CNNVariantAnalyzer:
    """Executes paired reference vs alternate sequence inference on the production CNN."""

    def __init__(self, model_loader_fn=None):
        self._model_loader_fn = model_loader_fn
        self._model = None
        self._window_builder = SequenceWindowBuilder()

    def get_model(self):
        if self._model is None:
            if self._model_loader_fn:
                self._model = self._model_loader_fn()
            else:
                from backend.services.model_loader import get_cnn_model

                self._model = get_cnn_model()
        return self._model

    @staticmethod
    def tokenize(seq: str) -> np.ndarray:
        """Converts 201-nt DNA sequence into integer tokens matching training (A:0, T:1, G:2, C:3, N:4)."""
        clean = str(seq).strip().upper()
        if len(clean) != EXPECTED_WINDOW_SIZE:
            raise ValueError(
                f"Input sequence must be exactly {EXPECTED_WINDOW_SIZE} nucleotides (got {len(clean)})."
            )
        tokens = [TOKEN_MAP.get(b, TOKEN_MAP["N"]) for b in clean]
        if not all(0 <= t <= 4 for t in tokens):
            raise ValueError("All tokenized values must be integers between 0 and 4.")
        return np.array(tokens, dtype=np.int32)

    def analyze_variant(self, variant: Dict[str, Any]) -> Dict[str, Any]:
        """Convenience helper to analyze a single variant record."""
        batch_res = self.analyze_batch([variant])
        return batch_res[0] if batch_res else {}

    def analyze_batch(self, variants: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Processes a batch of variant records and attaches paired CNN sequence analysis.

        Preserves the exact input order and isolates errors.
        """
        results: List[Dict[str, Any]] = []
        eligible_indices: List[int] = []
        tokens_to_predict: List[np.ndarray] = []

        # 1. Window construction and validation for each variant
        for idx, var in enumerate(variants):
            chrom = str(var.get("chrom") or var.get("chromosome") or "")
            pos_val = var.get("pos") or var.get("position")
            ref = str(var.get("ref") or "")
            alt = str(var.get("alt") or "")
            var_type = var.get("variant_type")
            var_id = var.get("variant_id") or var.get("id")

            var_meta = {
                "variant_id": str(var_id) if var_id else f"variant_{idx + 1}",
                "chrom": chrom,
                "pos": pos_val,
                "ref": ref,
                "alt": alt,
                "variant_type": var_type or "SNV",
            }

            try:
                pos = int(pos_val)
                if pos < 1:
                    results.append({
                        "status": "MALFORMED_POSITION",
                        "error": f"Invalid position '{pos_val}': must be a positive integer (>= 1).",
                        "is_eligible": False,
                        "variant_metadata": var_meta,
                        "disclaimer": EXPLORATORY_DISCLAIMER,
                    })
                    continue
            except (TypeError, ValueError):
                results.append({
                    "status": "MALFORMED_POSITION",
                    "error": f"Invalid position '{pos_val}': must be an integer.",
                    "is_eligible": False,
                    "variant_metadata": var_meta,
                    "disclaimer": EXPLORATORY_DISCLAIMER,
                })
                continue

            # Check if reference & alternate sequences are already provided
            ref_seq = var.get("reference_sequence") or var.get("extracted_sequence")
            alt_seq = var.get("alternate_sequence")

            if ref_seq and alt_seq and len(ref_seq) == EXPECTED_WINDOW_SIZE and len(alt_seq) == EXPECTED_WINDOW_SIZE:
                win_coords = var.get("window_coordinates") or {}
                prov = win_coords.get("provenance") or {}
                mut_off = prov.get("mutation_offset", var.get("mutation_offset", 100))
                w_res = WindowResult(
                    status="SUCCESS",
                    reason="Pre-extracted 201-nt sequence windows provided.",
                    reference_sequence=ref_seq,
                    alternate_sequence=alt_seq,
                    window_start=win_coords.get("start"),
                    window_end=win_coords.get("end"),
                    variant_type=var_type or "SNV",
                    mutation_offset=mut_off,
                    provenance=prov,
                )
            else:
                w_res = self._window_builder.construct_windows(
                    chrom=chrom,
                    pos=pos,
                    ref=ref,
                    alt=alt,
                    variant_type=var_type,
                )

            var_meta["variant_type"] = w_res.variant_type or var_meta["variant_type"]

            if not w_res.is_eligible:
                results.append({
                    "status": w_res.status,
                    "error": w_res.reason,
                    "is_eligible": False,
                    "variant_metadata": var_meta,
                    "window_metadata": w_res.to_dict(),
                    "disclaimer": EXPLORATORY_DISCLAIMER,
                })
                continue

            try:
                ref_tokens = self.tokenize(w_res.reference_sequence)
                alt_tokens = self.tokenize(w_res.alternate_sequence)
            except Exception as tok_err:
                results.append({
                    "status": "TOKENIZATION_ERROR",
                    "error": str(tok_err),
                    "is_eligible": False,
                    "variant_metadata": var_meta,
                    "window_metadata": w_res.to_dict(),
                    "disclaimer": EXPLORATORY_DISCLAIMER,
                })
                continue

            # Queue for batched inference: add ref then alt
            eligible_indices.append(len(results))
            tokens_to_predict.append(ref_tokens)
            tokens_to_predict.append(alt_tokens)

            results.append({
                "status": "PENDING",
                "variant_metadata": var_meta,
                "window_metadata": w_res.to_dict(),
                "disclaimer": EXPLORATORY_DISCLAIMER,
            })

        # 2. Run batched CNN inference if any variants were eligible
        if tokens_to_predict:
            try:
                model = self.get_model()
                if model is None:
                    raise FileNotFoundError("Production CNN model 'best_cnn_model.keras' could not be loaded.")
                batch_array = np.array(tokens_to_predict, dtype=np.int32)
                raw_outputs = model(batch_array, training=False)
                probs = raw_outputs.numpy() if hasattr(raw_outputs, "numpy") else np.array(raw_outputs)

                if probs.ndim != 2 or probs.shape[1] != 10:
                    raise ValueError(f"Expected model output shape (batch, 10), got {probs.shape}")

                if not np.all(np.isfinite(probs)):
                    raise ValueError("Model output contains non-finite values (NaN or Inf).")

                # Pair up ref and alt probabilities
                for pair_idx, res_idx in enumerate(eligible_indices):
                    p_ref = probs[2 * pair_idx]
                    p_alt = probs[2 * pair_idx + 1]

                    ref_class_id = int(np.argmax(p_ref))
                    alt_class_id = int(np.argmax(p_alt))
                    ref_conf = float(np.max(p_ref))
                    alt_conf = float(np.max(p_alt))

                    # Per-class differences: delta = P_alt - P_ref
                    deltas = p_alt - p_ref
                    class_deltas = {
                        CNN_10_CLASS_LABELS[c]: round(float(deltas[c]), 6)
                        for c in range(10)
                    }

                    # Metrics of interest
                    top_class_changed = bool(ref_class_id != alt_class_id)
                    total_div = float(np.sum(np.abs(deltas)))

                    max_pos_idx = int(np.argmax(deltas))
                    max_neg_idx = int(np.argmin(deltas))

                    results[res_idx].update({
                        "status": "SUCCESS",
                        "is_eligible": True,
                        "reference_prediction": {
                            "predicted_class_id": ref_class_id,
                            "predicted_disease": CNN_10_CLASS_LABELS.get(ref_class_id, "Unknown"),
                            "confidence": round(ref_conf, 6),
                            "probabilities": [round(float(p), 6) for p in p_ref],
                        },
                        "alternate_prediction": {
                            "predicted_class_id": alt_class_id,
                            "predicted_disease": CNN_10_CLASS_LABELS.get(alt_class_id, "Unknown"),
                            "confidence": round(alt_conf, 6),
                            "probabilities": [round(float(p), 6) for p in p_alt],
                        },
                        "comparison": {
                            "calculation_method": "delta = P_alt - P_ref (per-class probability difference)",
                            "top_class_changed": top_class_changed,
                            "reference_top_class": CNN_10_CLASS_LABELS.get(ref_class_id, "Unknown"),
                            "alternate_top_class": CNN_10_CLASS_LABELS.get(alt_class_id, "Unknown"),
                            "score_differences": [round(float(d), 6) for d in deltas],
                            "class_deltas": class_deltas,
                            "total_divergence": round(total_div, 6),
                            "max_positive_shift": {
                                "class_id": max_pos_idx,
                                "disease": CNN_10_CLASS_LABELS.get(max_pos_idx, "Unknown"),
                                "delta": round(float(deltas[max_pos_idx]), 6),
                            },
                            "max_negative_shift": {
                                "class_id": max_neg_idx,
                                "disease": CNN_10_CLASS_LABELS.get(max_neg_idx, "Unknown"),
                                "delta": round(float(deltas[max_neg_idx]), 6),
                            },
                        },
                        "model_info": {
                            "model_name": "GenomeAI_Optimized_SE_ResCNN",
                            "checkpoint": "best_cnn_model.keras",
                            "input_length": EXPECTED_WINDOW_SIZE,
                            "num_classes": 10,
                            "version": "2.0.0",
                        },
                    })
            except Exception as inf_err:
                logger.exception("CNN inference execution failed: %s", inf_err)
                for res_idx in eligible_indices:
                    results[res_idx].update({
                        "status": "INFERENCE_FAILED",
                        "error": f"Model inference error: {inf_err}",
                        "is_eligible": False,
                    })

        return results


# Singleton instance
_ANALYZER_INSTANCE: Optional[CNNVariantAnalyzer] = None


def get_cnn_variant_analyzer() -> CNNVariantAnalyzer:
    global _ANALYZER_INSTANCE
    if _ANALYZER_INSTANCE is None:
        _ANALYZER_INSTANCE = CNNVariantAnalyzer()
    return _ANALYZER_INSTANCE
