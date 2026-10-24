"""Verify full-length BLAST sequence alignments against the local GRCh38 FASTA."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any


REFERENCE_FASTA = (
    Path(__file__).resolve().parents[2]
    / "datasets"
    / "raw"
    / "ncbi"
    / "ncbi_dataset"
    / "ncbi_dataset"
    / "data"
    / "GCF_000001405.40"
    / "GCF_000001405.40_GRCh38.p14_genomic.fna"
)
MIN_ALIGNMENT_IDENTITY = 90.0


def reverse_complement(sequence: str) -> str:
    return sequence.upper().translate(str.maketrans("ACGTN", "TGCAN"))[::-1]


def _read_fai(fasta_path: Path) -> dict[str, tuple[int, int, int, int]]:
    index_path = Path(f"{fasta_path}.fai")
    if not fasta_path.is_file() or not index_path.is_file():
        raise FileNotFoundError("The indexed local GRCh38 reference FASTA is unavailable.")
    index: dict[str, tuple[int, int, int, int]] = {}
    with index_path.open("r", encoding="ascii") as handle:
        for line in handle:
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 5:
                continue
            name = fields[0]
            index[name] = tuple(map(int, fields[1:5]))
    return index


def read_reference_interval(
    fasta_path: Path,
    index: dict[str, tuple[int, int, int, int]],
    accession: str,
    start: int,
    end: int,
) -> str:
    """Read a 1-based inclusive interval from a standard .fai-indexed FASTA."""
    if accession not in index:
        raise KeyError(accession)
    length, sequence_offset, line_bases, line_width = index[accession]
    if start < 1 or end < start or end > length or line_bases <= 0 or line_width < line_bases:
        raise ValueError("Requested coordinates fall outside the local reference sequence.")

    remaining = end - start + 1
    position = start - 1
    chunks: list[bytes] = []
    with Path(fasta_path).open("rb") as handle:
        while remaining:
            line_index, column = divmod(position, line_bases)
            chunk_length = min(remaining, line_bases - column)
            file_offset = sequence_offset + line_index * line_width + column
            handle.seek(file_offset)
            chunk = handle.read(chunk_length)
            if len(chunk) != chunk_length:
                raise OSError("Could not read the requested local GRCh38 bases.")
            chunks.append(chunk)
            position += chunk_length
            remaining -= chunk_length
    return b"".join(chunks).decode("ascii").upper()


def _canonical_accession(alignment: dict[str, Any], index: dict[str, tuple[int, int, int, int]]) -> str | None:
    title = str(alignment.get("title") or "")
    match = re.search(r"\b(?:NC|NT|NW|NZ|NG)_\d+(?:\.\d+)?\b", title)
    accession = match.group(0) if match else str(alignment.get("accession") or "")
    if accession in index:
        return accession
    # Biopython sometimes removes the version suffix from its accession value.
    matches = [candidate for candidate in index if candidate.split(".", 1)[0] == accession]
    return matches[0] if len(matches) == 1 else None


def _chromosome_label(accession: str) -> str:
    primary = {
        "NC_000001.11": "chr1", "NC_000002.12": "chr2", "NC_000003.12": "chr3",
        "NC_000004.12": "chr4", "NC_000005.10": "chr5", "NC_000006.12": "chr6",
        "NC_000007.14": "chr7", "NC_000008.11": "chr8", "NC_000009.12": "chr9",
        "NC_000010.11": "chr10", "NC_000011.10": "chr11", "NC_000012.12": "chr12",
        "NC_000013.11": "chr13", "NC_000014.9": "chr14", "NC_000015.10": "chr15",
        "NC_000016.10": "chr16", "NC_000017.11": "chr17", "NC_000018.10": "chr18",
        "NC_000019.10": "chr19", "NC_000020.11": "chr20", "NC_000021.9": "chr21",
        "NC_000022.11": "chr22", "NC_000023.11": "chrX", "NC_000024.10": "chrY",
        "NC_012920.1": "chrM",
    }
    return primary.get(accession, accession)


def map_blast_alignments_to_grch38(
    observed_sequence: str,
    alignments: list[dict[str, Any]] | None,
    fasta_path: Path = REFERENCE_FASTA,
) -> dict[str, Any]:
    """Return a reference comparison only for a unique, full-length, locally verified hit."""
    observed = re.sub(r"\s+", "", str(observed_sequence or "")).upper()
    if not observed or not re.fullmatch(r"[ACGTN]+", observed):
        return {"reference": None, "reason": "The uploaded sequence is empty or contains unsupported bases."}
    if not alignments:
        return {
            "reference": None,
            "reason": "No usable full-length sequence alignment was returned. A unique genomic locus or a longer sequence with unique flanking bases is needed.",
        }

    try:
        index = _read_fai(Path(fasta_path))
    except (OSError, ValueError) as exc:
        return {"reference": None, "reason": str(exc)}

    matches: dict[tuple[str, int, int, str], dict[str, Any]] = {}
    saw_local_accession = False
    saw_partial_alignment = False
    saw_gapped_alignment = False
    for alignment in alignments:
        accession = _canonical_accession(alignment, index)
        if not accession:
            continue
        saw_local_accession = True
        try:
            query_start = int(alignment.get("query_start") or 0)
            query_end = int(alignment.get("query_end") or 0)
            subject_start = int(alignment.get("subject_start") or 0)
            subject_end = int(alignment.get("subject_end") or 0)
            query_alignment = str(alignment.get("query_alignment") or "").upper()
            subject_alignment = str(alignment.get("subject_alignment") or "").upper()
            identity = float(alignment.get("identity_percent") or 0)
        except (TypeError, ValueError):
            continue

        if "-" in query_alignment or "-" in subject_alignment:
            saw_gapped_alignment = True
            continue
        if (
            query_start != 1 or query_end != len(observed) or
            len(query_alignment) != len(observed) or len(subject_alignment) != len(observed)
        ):
            saw_partial_alignment = True
            continue
        if identity < MIN_ALIGNMENT_IDENTITY:
            continue
        subject_is_forward = subject_start <= subject_end
        reference_start = min(subject_start, subject_end)
        reference_end = max(subject_start, subject_end)
        if reference_end - reference_start + 1 != len(observed):
            continue
        try:
            forward_reference = read_reference_interval(Path(fasta_path), index, accession, reference_start, reference_end)
        except (KeyError, OSError, ValueError):
            continue
        subject_from_local = forward_reference if subject_is_forward else reverse_complement(forward_reference)
        if subject_from_local != subject_alignment:
            continue

        if query_alignment == observed:
            reference_in_upload_orientation = subject_alignment
            reverse_normalized = False
        elif query_alignment == reverse_complement(observed):
            reference_in_upload_orientation = reverse_complement(subject_alignment)
            reverse_normalized = True
        else:
            continue

        upload_strand_is_forward = subject_is_forward != reverse_normalized
        first_genomic_position = subject_start if not reverse_normalized else subject_end
        last_genomic_position = first_genomic_position + (len(observed) - 1 if upload_strand_is_forward else -(len(observed) - 1))
        variants = []
        for offset, (ref_base, alt_base) in enumerate(zip(reference_in_upload_orientation, observed)):
            if ref_base == alt_base or "N" in (ref_base, alt_base):
                continue
            genomic_position = first_genomic_position + offset if upload_strand_is_forward else first_genomic_position - offset
            if upload_strand_is_forward:
                genomic_ref, genomic_alt = ref_base, alt_base
            else:
                genomic_ref, genomic_alt = reverse_complement(ref_base), reverse_complement(alt_base)
            variants.append({
                "sequence_position": offset + 1,
                "position": genomic_position,
                "reference": genomic_ref,
                "alternate": genomic_alt,
            })

        key = (accession, reference_start, reference_end, "+" if upload_strand_is_forward else "-")
        matches[key] = {
            "sequence": reference_in_upload_orientation,
            "verified_variants": variants,
            "accession": accession,
            "chromosome": _chromosome_label(accession),
            "start_position": first_genomic_position,
            "end_position": last_genomic_position,
            "strand": "+" if upload_strand_is_forward else "-",
            "identity_percent": identity,
            "query_coverage_percent": 100.0,
        }

    if len(matches) > 1:
        return {
            "reference": None,
            "reason": "The uploaded sequence matches multiple GRCh38 loci, so its variants cannot be assigned unambiguously. Provide a genomic coordinate or longer unique flanking sequence.",
        }
    if not matches:
        if saw_gapped_alignment:
            reason = "The candidate alignment contains gaps, so an insertion/deletion comparison is unavailable in this substitution-only viewer. No mutation result was reported."
        elif saw_local_accession and saw_partial_alignment:
            reason = "The GRCh38 hit did not align end-to-end across the uploaded sequence. Provide the full locus-spanning sequence or genomic coordinates."
        elif not saw_local_accession:
            reason = "No matching hit could be verified against the local GRCh38 assembly. A GRCh38 genomic coordinate or a longer unique flanking sequence is needed."
        else:
            reason = "The alignment could not be confirmed against the local GRCh38 bases. Provide a GRCh38 genomic coordinate or sequence known to span a unique locus."
        return {"reference": None, "reason": reason}

    match = next(iter(matches.values()))
    reference = {
        **match,
        "verified": True,
        "alignment_verified": True,
        "source": "Local GRCh38.p14 FASTA, confirmed by full-length NCBI BLAST alignment",
        "assembly": "GRCh38.p14",
        "reading_frame": None,
    }
    return {"reference": reference, "reason": None}
