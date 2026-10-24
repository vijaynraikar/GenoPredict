import gzip
import random
from pathlib import Path

from backend.services.sequence_reference_mapper import (
    REFERENCE_FASTA,
    _read_fai,
    map_blast_alignments_to_grch38,
    read_reference_interval,
)


def test_clinvar_grch38_variant_is_verified_and_mapped_to_local_reference():
    clinvar = Path(__file__).resolve().parents[1] / "datasets/reference/clinvar/clinvar.vcf.gz"
    clinvar_variant = None
    with gzip.open(clinvar, "rt", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("#"):
                continue
            columns = line.rstrip("\n").split("\t")
            chromosome, position, variant_id, ref, alt = columns[:5]
            if chromosome == "1" and len(ref) == len(alt) == 1 and ref in "ACGT" and alt in "ACGT" and ref != alt:
                clinvar_variant = (int(position), variant_id, ref, alt)
                break

    assert clinvar_variant is not None
    position, variant_id, ref, alt = clinvar_variant
    index = _read_fai(REFERENCE_FASTA)
    start, end = position - 20, position + 20
    reference_sequence = read_reference_interval(REFERENCE_FASTA, index, "NC_000001.11", start, end)
    variant_offset = position - start
    assert reference_sequence[variant_offset] == ref, f"ClinVar {variant_id} REF disagrees with local GRCh38"

    observed_sequence = reference_sequence[:variant_offset] + alt + reference_sequence[variant_offset + 1:]
    result = map_blast_alignments_to_grch38(observed_sequence, [{
        "title": "ref|NC_000001.11| Homo sapiens chromosome 1, GRCh38.p14",
        "accession": "NC_000001.11",
        "query_start": 1,
        "query_end": len(observed_sequence),
        "subject_start": start,
        "subject_end": end,
        "query_alignment": observed_sequence,
        "subject_alignment": reference_sequence,
        "identity_percent": 100 * (len(observed_sequence) - 1) / len(observed_sequence),
    }])

    assert result["reference"] is not None
    assert result["reference"]["assembly"] == "GRCh38.p14"
    assert result["reference"]["verified"] and result["reference"]["alignment_verified"]
    assert result["reference"]["verified_variants"] == [{
        "sequence_position": variant_offset + 1,
        "position": position,
        "reference": ref,
        "alternate": alt,
    }]


def test_partial_alignment_is_not_reported_as_a_verified_comparison():
    sequence = "ACGTACGT"
    result = map_blast_alignments_to_grch38(sequence, [{
        "title": "ref|NC_000001.11| Homo sapiens chromosome 1, GRCh38.p14",
        "accession": "NC_000001.11",
        "query_start": 2,
        "query_end": 7,
        "subject_start": 100,
        "subject_end": 105,
        "query_alignment": "CGTACG",
        "subject_alignment": "CGTACG",
        "identity_percent": 100,
    }])
    assert result["reference"] is None
    assert result["reason"]


def _write_indexed_fasta(path, records):
    index_rows = []
    with path.open("wb") as handle:
        for name, sequence in records:
            handle.write(f">{name}\n".encode("ascii"))
            offset = handle.tell()
            line_bases = 60
            line_width = 61
            for start in range(0, len(sequence), line_bases):
                handle.write(sequence[start:start + line_bases].encode("ascii") + b"\n")
            index_rows.append(f"{name}\t{len(sequence)}\t{offset}\t{line_bases}\t{line_width}\n")
    Path(f"{path}.fai").write_text("".join(index_rows), encoding="ascii")


def _alignment(accession, observed, subject, start, end, identity):
    return {
        "title": f"ref|{accession}| GRCh38 test sequence",
        "accession": accession,
        "query_start": 1,
        "query_end": len(observed),
        "subject_start": start,
        "subject_end": end,
        "query_alignment": observed,
        "subject_alignment": subject,
        "identity_percent": identity,
    }


def test_reverse_strand_difference_is_reported_on_grch38_forward_strand(tmp_path):
    from backend.services.sequence_reference_mapper import reverse_complement

    rng = random.Random(2026)
    chromosome = "".join(rng.choice("ACGT") for _ in range(600))
    fasta = tmp_path / "reference.fna"
    _write_indexed_fasta(fasta, [("NC_000001.11", chromosome)])
    genomic_start, genomic_end = 101, 300
    reference_forward = chromosome[genomic_start - 1:genomic_end]
    changed_offset = 89
    reference_base = reference_forward[changed_offset]
    alternate_base = next(base for base in "ACGT" if base != reference_base)
    changed_forward = reference_forward[:changed_offset] + alternate_base + reference_forward[changed_offset + 1:]
    observed = reverse_complement(changed_forward)
    reference_in_alignment_orientation = reverse_complement(reference_forward)

    result = map_blast_alignments_to_grch38(observed, [_alignment(
        "NC_000001.11", observed, reference_in_alignment_orientation,
        genomic_end, genomic_start, 99.5,
    )], fasta_path=fasta)

    assert result["reference"] is not None
    assert result["reference"]["strand"] == "-"
    assert result["reference"]["verified_variants"] == [{
        "sequence_position": len(observed) - changed_offset,
        "position": genomic_start + changed_offset,
        "reference": reference_base,
        "alternate": alternate_base,
    }]


def test_identical_hits_on_two_contigs_are_rejected_as_ambiguous(tmp_path):
    rng = random.Random(19)
    repeated_locus = "".join(rng.choice("ACGT") for _ in range(600))
    fasta = tmp_path / "reference.fna"
    _write_indexed_fasta(fasta, [("NC_000001.11", repeated_locus), ("NC_000002.12", repeated_locus)])
    query = repeated_locus[99:299]
    hits = [
        _alignment("NC_000001.11", query, query, 100, 299, 100),
        _alignment("NC_000002.12", query, query, 100, 299, 100),
    ]

    result = map_blast_alignments_to_grch38(query, hits, fasta_path=fasta)
    assert result["reference"] is None
    assert "multiple GRCh38 loci" in result["reason"]


def test_unmapped_sequence_returns_an_explanation(tmp_path):
    fasta = tmp_path / "reference.fna"
    _write_indexed_fasta(fasta, [("NC_000001.11", "A" * 600)])
    result = map_blast_alignments_to_grch38("ACGT" * 50, None, fasta_path=fasta)
    assert result["reference"] is None
    assert "unique genomic locus" in result["reason"]


def test_gapped_alignment_is_not_mislabeled_as_a_substitution(tmp_path):
    fasta = tmp_path / "reference.fna"
    _write_indexed_fasta(fasta, [("NC_000001.11", "ACGT" * 150)])
    hit = _alignment("NC_000001.11", "ACGTA", "AC-GTA", 100, 104, 80)
    result = map_blast_alignments_to_grch38("ACGTA", [hit], fasta_path=fasta)
    assert result["reference"] is None
    assert "insertion/deletion comparison is unavailable" in result["reason"]
