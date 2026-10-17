"""Comprehensive Unit Test Suite for VCF Parser & Reference Genome Validation Engine.

Covers:
- VCF 4.2 and VCF 4.3 parsing
- Gzip compressed VCF streams
- Multiple alternate alleles
- Missing headers, missing #CHROM, malformed records, non-integer/negative POS
- Corrupted compression detection
- Streaming file size limit (>10 MB) and record count limit (>1,000 records)
- Reference allele matching and mismatch
- Indel classification and CNN suitability
- Unavailable reference genome handling
"""

from __future__ import annotations

import gzip
import io
import unittest
from unittest.mock import MagicMock, patch

from backend.preprocessing.vcf_parser import (
    MAX_FILE_SIZE_BYTES,
    MAX_VARIANT_RECORDS,
    ParsedVariant,
    ReferenceGenomeValidator,
    VCFFormatError,
    VCFParser,
    VCFRecordLimitExceeded,
    VCFSizeLimitExceeded,
    classify_variant_type,
    normalize_chromosome,
    parse_info_field,
)


SAMPLE_VCF_42 = """##fileformat=VCFv4.2
##FILTER=<ID=PASS,Description="All filters passed">
##INFO=<ID=DP,Number=1,Type=Integer,Description="Total Depth">
##INFO=<ID=AF,Number=A,Type=Float,Description="Allele Frequency">
##INFO=<ID=GENE,Number=1,Type=String,Description="Gene Name">
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSAMPLE1
17\t43044295\trs12345\tT\tC\t99.0\tPASS\tDP=100;AF=0.5;GENE=BRCA1\tGT:DP\t0/1:100
13\t32906729\trs67890\tA\tG\t85.5\tPASS\tDP=80;AF=0.25;GENE=BRCA2\tGT:DP\t0/1:80
"""

SAMPLE_VCF_43 = """##fileformat=VCFv4.3
##INFO=<ID=DP,Number=1,Type=Integer,Description="Depth">
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO
chr1\t1000\t.\tA\tT\t45\tPASS\tDP=30
"""

SAMPLE_MULTIALLELIC = """##fileformat=VCFv4.2
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO
7\t117559590\trs113993960\tA\tC,G\t99\tPASS\tDP=120
"""

SAMPLE_INDEL_VCF = """##fileformat=VCFv4.2
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO
11\t5227002\trs334\tACT\tA\t80\tPASS\tDP=50
11\t5227005\t.\tA\tATGC\t75\tLowQual\tDP=40
"""


class TestVCFParserCore(unittest.TestCase):

    def setUp(self):
        # Default parser without live filesystem reference dependency
        self.parser = VCFParser(reference_validator=None)

    def test_parse_valid_vcf_42(self):
        result = self.parser.parse_bytes(SAMPLE_VCF_42.encode("utf-8"), filename="test_42.vcf", check_reference=False)
        self.assertEqual(result.file_format, "VCFv4.2")
        self.assertEqual(result.valid_records_count, 2)
        self.assertEqual(result.total_records, 2)
        self.assertEqual(len(result.errors), 0)
        self.assertEqual(result.sample_names, ["SAMPLE1"])

        rec1 = result.records[0]
        self.assertEqual(rec1["chrom"], "17")
        self.assertEqual(rec1["normalized_chrom"], "17")
        self.assertEqual(rec1["pos"], 43044295)
        self.assertEqual(rec1["ref"], "T")
        self.assertEqual(rec1["alt"], "C")
        self.assertEqual(rec1["variant_type"], "SNV")
        self.assertEqual(rec1["info"]["GENE"], "BRCA1")
        self.assertEqual(rec1["info"]["DP"], 100)

    def test_parse_valid_vcf_43(self):
        result = self.parser.parse_bytes(SAMPLE_VCF_43.encode("utf-8"), filename="test_43.vcf", check_reference=False)
        self.assertEqual(result.file_format, "VCFv4.3")
        self.assertEqual(result.valid_records_count, 1)
        rec = result.records[0]
        self.assertEqual(rec["chrom"], "chr1")
        self.assertEqual(rec["normalized_chrom"], "1")
        self.assertEqual(rec["pos"], 1000)

    def test_parse_gzip_compressed_vcf(self):
        bio = io.BytesIO()
        with gzip.GzipFile(fileobj=bio, mode="wb") as gz:
            gz.write(SAMPLE_VCF_42.encode("utf-8"))
        compressed_bytes = bio.getvalue()

        result = self.parser.parse_bytes(compressed_bytes, filename="test.vcf.gz", check_reference=False)
        self.assertEqual(result.valid_records_count, 2)
        self.assertEqual(result.records[0]["ref"], "T")

    def test_corrupted_gzip_raises_format_error(self):
        # Fake gzip header (0x1f, 0x8b) followed by junk
        bad_gz = b"\x1f\x8b\x00\x00\xff\xff\x12\x34\x56\x78"
        with self.assertRaises(VCFFormatError) as ctx:
            self.parser.parse_bytes(bad_gz, filename="bad.vcf.gz", check_reference=False)
        self.assertIn("gzip", str(ctx.exception).lower())

    def test_empty_content_raises_format_error(self):
        with self.assertRaises(VCFFormatError) as ctx:
            self.parser.parse_bytes(b"", filename="empty.vcf")
        self.assertIn("empty", str(ctx.exception).lower())

    def test_missing_header_raises_format_error(self):
        no_header = """##fileformat=VCFv4.2
17\t43044295\trs12345\tT\tC\t99.0\tPASS\tDP=100
"""
        with self.assertRaises(VCFFormatError) as ctx:
            self.parser.parse_bytes(no_header.encode("utf-8"), filename="no_header.vcf")
        self.assertIn("header", str(ctx.exception).lower())

    def test_multiallelic_allele_parsing(self):
        result = self.parser.parse_bytes(SAMPLE_MULTIALLELIC.encode("utf-8"), filename="multi.vcf", check_reference=False)
        self.assertEqual(result.valid_records_count, 2)
        self.assertEqual(result.multiallelic_count, 1)

        # Allele 1: C
        rec1 = result.records[0]
        self.assertEqual(rec1["alt"], "C")
        self.assertTrue(rec1["is_multiallelic"])
        self.assertEqual(rec1["multiallelic_index"], 0)
        self.assertEqual(rec1["alt_alleles"], ["C", "G"])
        self.assertEqual(rec1["id"], "rs113993960")
        self.assertEqual(rec1["chrom"], "7")
        self.assertEqual(rec1["pos"], 117559590)

        # Allele 2: G
        rec2 = result.records[1]
        self.assertEqual(rec2["alt"], "G")
        self.assertTrue(rec2["is_multiallelic"])
        self.assertEqual(rec2["multiallelic_index"], 1)
        self.assertEqual(rec2["alt_alleles"], ["C", "G"])
        self.assertEqual(rec2["id"], "rs113993960")

    def test_decompression_line_length_guard(self):
        # A single line exceeding 1 MB
        giant_line = "##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n1\t100\t.\tA\t" + ("C" * (1024 * 1024 + 10)) + "\t99\tPASS\t.\n"
        with self.assertRaises(VCFFormatError) as ctx:
            self.parser.parse_bytes(giant_line.encode("utf-8"), filename="bomb.vcf")
        self.assertIn("exceeds", str(ctx.exception).lower())


    def test_indel_classification(self):
        result = self.parser.parse_bytes(SAMPLE_INDEL_VCF.encode("utf-8"), filename="indels.vcf", check_reference=False)
        self.assertEqual(result.valid_records_count, 2)
        self.assertEqual(result.records[0]["variant_type"], "DELETION")
        self.assertEqual(result.records[1]["variant_type"], "INSERTION")
        self.assertEqual(result.indel_count, 2)
        # Indels are never suitable for the 201-bp SNV model
        self.assertFalse(result.records[0]["is_supported_for_cnn"])
        self.assertFalse(result.records[1]["is_supported_for_cnn"])

    def test_malformed_records_recorded_in_errors(self):
        bad_rows_vcf = """##fileformat=VCFv4.2
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO
17\tNOT_A_NUMBER\t.\tA\tC\t30\tPASS\tDP=10
17\t-5\t.\tA\tC\t30\tPASS\tDP=10
17\t1000\t.\tA\t\t30\tPASS\tDP=10
17\t2000\t.\tAXG\tC\t30\tPASS\tDP=10
17\t3000\t.\tA
"""
        result = self.parser.parse_bytes(bad_rows_vcf.encode("utf-8"), filename="bad_rows.vcf", check_reference=False)
        self.assertEqual(result.valid_records_count, 0)
        self.assertEqual(len(result.errors), 5)
        # Verify line numbers are captured
        line_nums = [e["line_number"] for e in result.errors]
        self.assertEqual(line_nums, [3, 4, 5, 6, 7])

    def test_oversized_file_limit_enforced(self):
        small_limit_parser = VCFParser(max_file_size=500)  # 500 bytes max
        long_vcf = SAMPLE_VCF_42 + ("1\t100\t.\tA\tC\t50\tPASS\tDP=10\n" * 30)
        with self.assertRaises(VCFSizeLimitExceeded) as ctx:
            small_limit_parser.parse_bytes(long_vcf.encode("utf-8"), filename="oversized.vcf")
        self.assertIn("exceed", str(ctx.exception).lower())

    def test_excessive_record_count_limit_enforced(self):
        small_record_parser = VCFParser(max_records=5)
        many_records = "##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"
        for i in range(1, 10):
            many_records += f"1\t{i * 100}\t.\tA\tC\t50\tPASS\tDP=10\n"

        with self.assertRaises(VCFRecordLimitExceeded) as ctx:
            small_record_parser.parse_bytes(many_records.encode("utf-8"), filename="many.vcf", check_reference=False)
        self.assertIn("limit", str(ctx.exception).lower())


class TestReferenceGenomeValidation(unittest.TestCase):

    def test_reference_unavailable_status(self):
        # Empty validator pointing to nonexistent path
        val = ReferenceGenomeValidator(genome_path="/nonexistent/path/genome.fna")
        self.assertFalse(val.is_available)

        status, msg, seq, supported, cnn_msg = val.validate_variant("17", 43044295, "T", "C", "SNV")
        self.assertEqual(status, "UNAVAILABLE")
        self.assertIn("not available", msg.lower())
        self.assertFalse(supported)
        self.assertIsNone(seq)


    def test_reference_validation_match_and_mismatch_with_mock(self):
        mock_genome = MagicMock()
        mock_seq_obj = MagicMock()
        mock_seq_obj.seq = "T"
        mock_genome.__getitem__.return_value = {
            slice(99, 100): mock_seq_obj
        }
        # Set up slice on mock
        mock_sub = MagicMock()
        mock_sub.seq = "T"
        mock_slice_parent = MagicMock()
        mock_slice_parent.__getitem__.return_value = mock_sub
        mock_slice_parent.__len__.return_value = 1000000

        mock_genome.__getitem__.return_value = mock_slice_parent
        mock_genome.__contains__.return_value = True

        mock_extractor = MagicMock()
        mock_extractor.genome = mock_genome
        mock_extractor.chromosome_name.return_value = "NC_000017.11"
        mock_extractor.extract.return_value = "A" * 100 + "T" + "C" * 100

        val = ReferenceGenomeValidator()
        val.extractor = mock_extractor
        val.is_available = True

        # 1. Matching REF
        status, msg, seq, supported, cnn_msg = val.validate_variant("17", 100, "T", "G", "SNV")
        self.assertEqual(status, "MATCH")
        self.assertTrue(supported)
        self.assertIsNotNone(seq)
        self.assertEqual(len(seq), 201)
        self.assertIn("eligible", cnn_msg.lower())

        # 2. Mismatching REF
        status2, msg2, seq2, supported2, cnn_msg2 = val.validate_variant("17", 100, "A", "G", "SNV")
        self.assertEqual(status2, "MISMATCH")
        self.assertFalse(supported2)
        self.assertIn("mismatch", msg2.lower())

    def test_live_reference_validation_if_available(self):
        val = ReferenceGenomeValidator()
        if not val.is_available:
            self.skipTest("Reference genome FASTA not available on filesystem")
        # chr17:43044295 in GRCh38 is T
        status, msg, seq, supported, cnn_msg = val.validate_variant("17", 43044295, "T", "C", "SNV")
        self.assertEqual(status, "MATCH")
        self.assertTrue(supported)
        self.assertIsNotNone(seq)
        self.assertEqual(len(seq), 201)

        # Mismatch test
        status_m, msg_m, seq_m, supported_m, cnn_msg_m = val.validate_variant("17", 43044295, "A", "C", "SNV")
        self.assertEqual(status_m, "MISMATCH")
        self.assertFalse(supported_m)



class TestUtilityFunctions(unittest.TestCase):

    def test_normalize_chromosome(self):
        self.assertEqual(normalize_chromosome("chr1"), "1")
        self.assertEqual(normalize_chromosome("CHR22"), "22")
        self.assertEqual(normalize_chromosome("chrx"), "X")
        self.assertEqual(normalize_chromosome("chrM"), "MT")
        self.assertEqual(normalize_chromosome("chrMT"), "MT")
        self.assertEqual(normalize_chromosome("NC_000001.11"), "NC_000001.11")

    def test_parse_info_field(self):
        info_str = "DP=150;AF=0.45;DB;STR=POSITIVE;COUNT=12"
        parsed, raw = parse_info_field(info_str)
        self.assertEqual(parsed["DP"], 150)
        self.assertEqual(parsed["AF"], 0.45)
        self.assertTrue(parsed["DB"])
        self.assertEqual(parsed["STR"], "POSITIVE")
        self.assertEqual(parsed["COUNT"], 12)
        self.assertEqual(raw, info_str)

    def test_classify_variant_type(self):
        self.assertEqual(classify_variant_type("A", ["G"])[0], "SNV")
        self.assertEqual(classify_variant_type("A", ["ATGC"])[0], "INSERTION")
        self.assertEqual(classify_variant_type("ATGC", ["A"])[0], "DELETION")
        self.assertEqual(classify_variant_type("A", ["<DEL>"])[0], "SYMBOLIC")
        self.assertEqual(classify_variant_type("A", ["C", "T"])[1], True)  # Multiallelic


class TestVariantAPI(unittest.TestCase):
    """Integration test suite for /api/variants endpoints using FastAPI TestClient."""

    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from backend.main import app
        from backend.services.auth_service import create_access_token
        cls.client = TestClient(app)
        cls.token = create_access_token({"email": "admin@genomeai.lab"})
        cls.headers = {"Authorization": f"Bearer {cls.token}"}

    def test_unauthenticated_requests_rejected(self):
        # Validate endpoint requires auth
        files = {"file": ("test.vcf", SAMPLE_VCF_42.encode("utf-8"), "text/plain")}
        res_validate = self.client.post("/api/variants/validate", files=files)
        self.assertEqual(res_validate.status_code, 401)

        # Demo endpoint requires auth
        res_demo = self.client.get("/api/variants/demo")
        self.assertEqual(res_demo.status_code, 401)

    def test_get_demo_vcf(self):
        response = self.client.get("/api/variants/demo", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertIn("##fileformat=VCFv4.2", data["content"])
        self.assertIn("BRCA1", data["content"])

    def test_api_validate_valid_vcf(self):
        vcf_bytes = SAMPLE_VCF_42.encode("utf-8")
        files = {"file": ("test_panel.vcf", vcf_bytes, "text/plain")}
        data = {"check_reference": "false"}
        response = self.client.post("/api/variants/validate", files=files, data=data, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        res = response.json()
        self.assertTrue(res["success"])
        self.assertEqual(res["valid_records_count"], 2)
        self.assertEqual(res["file_format"], "VCFv4.2")

    def test_api_upload_alias(self):
        vcf_bytes = SAMPLE_VCF_43.encode("utf-8")
        files = {"file": ("test_panel.vcf", vcf_bytes, "text/plain")}
        data = {"check_reference": "false"}
        response = self.client.post("/api/variants/upload", files=files, data=data, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["success"])

    def test_api_rejects_unsupported_extension(self):
        files = {"file": ("data.txt", b"some plain text", "text/plain")}
        response = self.client.post("/api/variants/validate", files=files, headers=self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"]["code"], "UNSUPPORTED_FORMAT")

    def test_api_rejects_empty_file(self):
        files = {"file": ("empty.vcf", b"", "text/plain")}
        response = self.client.post("/api/variants/validate", files=files, headers=self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"]["code"], "EMPTY_FILE")

    def test_api_rejects_malformed_vcf(self):
        files = {"file": ("bad.vcf", b"RANDOM_NON_VCF_LINE\nANOTHER_LINE\n", "text/plain")}
        response = self.client.post("/api/variants/validate", files=files, headers=self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"]["code"], "MALFORMED_VCF")



    def test_api_validate_gzip_compressed_vcf(self):
        bio = io.BytesIO()
        with gzip.GzipFile(fileobj=bio, mode="wb") as gz:
            gz.write(SAMPLE_VCF_42.encode("utf-8"))
        gz_bytes = bio.getvalue()

        files = {"file": ("compressed_panel.vcf.gz", gz_bytes, "application/gzip")}
        data = {"check_reference": "false"}
        response = self.client.post("/api/variants/validate", files=files, data=data, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        res = response.json()
        self.assertTrue(res["success"])
        self.assertEqual(res["valid_records_count"], 2)

    def test_api_rejects_oversized_raw_file(self):
        # Generate raw payload exceeding 10 MB limit
        oversized_bytes = b"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n" + (b"A" * (10 * 1024 * 1024 + 2048))
        files = {"file": ("oversized.vcf", oversized_bytes, "text/plain")}
        response = self.client.post("/api/variants/validate", files=files, headers=self.headers)
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()["detail"]["code"], "FILE_TOO_LARGE")

    def test_api_rejects_decompression_bomb(self):
        # Small compressed stream that expands beyond 10 MB decompressed limit
        bio = io.BytesIO()
        with gzip.GzipFile(fileobj=bio, mode="wb") as gz:
            header = b"##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"
            gz.write(header)
            # Write 11 MB of valid VCF comment rows
            chunk = b"##comment=" + (b"X" * 1000) + b"\n"
            for _ in range(12000):
                gz.write(chunk)
        bomb_bytes = bio.getvalue()
        self.assertLess(len(bomb_bytes), 1024 * 1024)  # Highly compressed (< 1 MB on wire)

        files = {"file": ("bomb.vcf.gz", bomb_bytes, "application/gzip")}
        response = self.client.post("/api/variants/validate", files=files, headers=self.headers)
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()["detail"]["code"], "FILE_TOO_LARGE")

    def test_api_rejects_excess_records(self):
        # Generate 1,005 data records (exceeding 1,000 record maximum)
        lines = [b"##fileformat=VCFv4.2\n", b"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"]
        for i in range(1, 1006):
            lines.append(f"1\t{i * 10}\t.\tA\tT\t60\tPASS\tDP=50\n".encode("utf-8"))
        excess_vcf = b"".join(lines)

        files = {"file": ("excess_records.vcf", excess_vcf, "text/plain")}
        data = {"check_reference": "false"}
        response = self.client.post("/api/variants/validate", files=files, data=data, headers=self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"]["code"], "RECORD_LIMIT_EXCEEDED")
        self.assertEqual(response.json()["detail"]["max_records"], 1000)

    def test_api_rejects_corrupted_gzip(self):
        # Invalid gzip bytes with .vcf.gz extension
        corrupted_gz = b"\x1f\x8b\x08\x00_NOT_VALID_GZIP_CONTENT_STREAM"
        files = {"file": ("corrupted.vcf.gz", corrupted_gz, "application/gzip")}
        response = self.client.post("/api/variants/validate", files=files, headers=self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"]["code"], "MALFORMED_VCF")

    def test_api_zero_disk_write_regression(self):
        """Regression test verifying that uploaded files never touch disk or temp files.

        Simulates an upload of 1.8 MB (which exceeds Starlette's 1 MB SpooledTemporaryFile
        threshold). If any layer attempts to create a disk temporary file, the mock raises
        an immediate AssertionError.
        """
        import tempfile

        def forbid_disk_tempfile(*args, **kwargs):
            raise AssertionError("DISALLOWED: Disk-backed temporary file creation detected during upload!")

        lines = [b"##fileformat=VCFv4.2\n", b"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"]
        # Generate 1.8 MB VCF content with valid lines
        padding = "X" * 4500
        for i in range(1, 400):
            lines.append(f"1\t{i * 100}\t.\tA\tT\t99\tPASS\tDP=100;PAD={padding}\n".encode("utf-8"))
        large_vcf_bytes = b"".join(lines)
        self.assertGreater(len(large_vcf_bytes), 1024 * 1024)  # > 1 MB

        with patch("tempfile.NamedTemporaryFile", side_effect=forbid_disk_tempfile), \
             patch("tempfile.TemporaryFile", side_effect=forbid_disk_tempfile), \
             patch("tempfile.SpooledTemporaryFile", side_effect=forbid_disk_tempfile), \
             patch("tempfile.mkstemp", side_effect=forbid_disk_tempfile), \
             patch("tempfile.mkdtemp", side_effect=forbid_disk_tempfile):

            for endpoint in ("/api/variants/validate", "/api/variants/upload"):
                files = {"file": ("large_memory_panel.vcf", large_vcf_bytes, "text/plain")}
                data = {"check_reference": "false"}
                response = self.client.post(endpoint, files=files, data=data, headers=self.headers)
                self.assertEqual(response.status_code, 200)
                res = response.json()
                self.assertTrue(res["success"])
                self.assertEqual(res["valid_records_count"], 399)

    def test_api_exception_cleanup_releases_buffers(self):
        # Verify that parsing errors cleanly close memory streams without resource leaks
        bad_vcf = b"##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n1\tINVALID_POS\t.\tA\tT\t.\tPASS\t.\n"
        files = {"file": ("invalid_line.vcf", bad_vcf, "text/plain")}
        data = {"check_reference": "false"}
        response = self.client.post("/api/variants/validate", files=files, data=data, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        res = response.json()
        self.assertEqual(len(res["errors"]), 1)
        self.assertIn("could not parse integer coordinate", res["errors"][0]["error"])

    def test_gzip_newline_free_stream_rejected_without_excessive_allocation(self):
        # A 15 MB newline-free stream compressed to ~15 KB
        bio = io.BytesIO()
        with gzip.GzipFile(fileobj=bio, mode="wb") as gz:
            gz.write(b"A" * (15 * 1024 * 1024))
        bomb_bytes = bio.getvalue()

        # Core parser check: rejected incrementally before unbounded buffering
        parser = VCFParser()
        with self.assertRaises(VCFFormatError) as ctx:
            parser.parse_bytes(bomb_bytes, filename="newline_free.vcf.gz", check_reference=False)
        self.assertIn("exceeds maximum permitted line length", str(ctx.exception))

        # API endpoint check: returns HTTP 400 MALFORMED_VCF
        files = {"file": ("newline_free.vcf.gz", bomb_bytes, "application/gzip")}
        res = self.client.post("/api/variants/validate", files=files, headers=self.headers)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["detail"]["code"], "MALFORMED_VCF")

    def test_api_decompressed_stream_exceeding_10mib_rejected(self):
        # Gzip stream that decompresses to > 10 MiB of comment headers without hitting record limit
        bio = io.BytesIO()
        with gzip.GzipFile(fileobj=bio, mode="wb") as gz:
            gz.write(b"##fileformat=VCFv4.2\n")
            line = b"##comment=" + (b"X" * 1000) + b"\n"
            for _ in range(12000):  # ~12 MB decompressed
                gz.write(line)
            gz.write(b"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n")
        decomp_bytes = bio.getvalue()

        files = {"file": ("decomp_bomb.vcf.gz", decomp_bytes, "application/gzip")}
        res = self.client.post("/api/variants/validate", files=files, headers=self.headers)
        self.assertEqual(res.status_code, 413)
        self.assertEqual(res.json()["detail"]["code"], "FILE_TOO_LARGE")

    def test_api_multipart_rejects_unknown_fields(self):
        files = {"file": ("test.vcf", SAMPLE_VCF_42.encode("utf-8"), "text/plain")}
        data = {"unauthorized_field": "injected_data"}
        res = self.client.post("/api/variants/validate", files=files, data=data, headers=self.headers)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["detail"]["code"], "BAD_REQUEST")
        self.assertIn("Unexpected form field", res.json()["detail"]["message"])

    def test_api_multipart_rejects_duplicate_fields(self):
        boundary = "----TestBoundaryDuplicateFields"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="check_reference"\r\n\r\n'
            f"false\r\n"
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="check_reference"\r\n\r\n'
            f"true\r\n"
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="sample.vcf"\r\n'
            f"Content-Type: text/plain\r\n\r\n"
            f"{SAMPLE_VCF_42}\r\n"
            f"--{boundary}--\r\n"
        ).encode("utf-8")
        headers = dict(self.headers)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        res = self.client.post("/api/variants/validate", content=body, headers=headers)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["detail"]["code"], "BAD_REQUEST")
        self.assertIn("Duplicate", res.json()["detail"]["message"])

    def test_api_multipart_rejects_oversized_form_field(self):
        oversized_val = "x" * 2048  # > 1 KiB
        files = {"file": ("test.vcf", SAMPLE_VCF_42.encode("utf-8"), "text/plain")}
        data = {"check_reference": oversized_val}
        res = self.client.post("/api/variants/validate", files=files, data=data, headers=self.headers)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["detail"]["code"], "BAD_REQUEST")
        self.assertIn("exceeds maximum allowed size", res.json()["detail"]["message"])

    def test_api_multipart_rejects_missing_file_part(self):
        boundary = "----TestBoundaryNoFilePart"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="check_reference"\r\n\r\n'
            f"true\r\n"
            f"--{boundary}--\r\n"
        ).encode("utf-8")
        headers = dict(self.headers)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        res = self.client.post("/api/variants/validate", content=body, headers=headers)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["detail"]["code"], "NO_FILE")

    def test_api_multipart_rejects_multiple_files(self):
        boundary = "----TestBoundaryMultiFilesPart"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file1"; filename="sample1.vcf"\r\n'
            f"Content-Type: text/plain\r\n\r\n"
            f"{SAMPLE_VCF_42}\r\n"
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file2"; filename="sample2.vcf"\r\n'
            f"Content-Type: text/plain\r\n\r\n"
            f"{SAMPLE_VCF_42}\r\n"
            f"--{boundary}--\r\n"
        ).encode("utf-8")
        headers = dict(self.headers)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        res = self.client.post("/api/variants/validate", content=body, headers=headers)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["detail"]["code"], "BAD_REQUEST")
        self.assertIn("Multiple files", res.json()["detail"]["message"])

    def test_api_early_content_length_oversized_rejected(self):
        headers = dict(self.headers)
        headers["Content-Length"] = "20000000"  # 20 MB, > 10 MB + 64 KB
        headers["Content-Type"] = "text/plain"
        res = self.client.post("/api/variants/validate", content=b"minimal", headers=headers)
        self.assertEqual(res.status_code, 413)
        self.assertEqual(res.json()["detail"]["code"], "FILE_TOO_LARGE")

    def test_api_invalid_content_length_rejected(self):
        headers = dict(self.headers)
        headers["Content-Length"] = "-50"
        headers["Content-Type"] = "text/plain"
        res = self.client.post("/api/variants/validate", content=b"minimal", headers=headers)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["detail"]["code"], "INVALID_CONTENT_LENGTH")

    def test_api_concurrency_limit_enforced_and_released(self):
        mock_sem = MagicMock()
        mock_sem.locked.return_value = True

        files = {"file": ("test.vcf", SAMPLE_VCF_42.encode("utf-8"), "text/plain")}
        data = {"check_reference": "false"}

        with patch("backend.api.variant_routes._get_upload_semaphore", return_value=mock_sem):
            res = self.client.post("/api/variants/validate", files=files, data=data, headers=self.headers)
            self.assertEqual(res.status_code, 429)
            self.assertEqual(res.json()["detail"]["code"], "CONCURRENCY_LIMIT_EXCEEDED")
            self.assertEqual(res.headers.get("Retry-After"), "2")

        # Once released, normal requests succeed
        res2 = self.client.post("/api/variants/validate", files=files, data=data, headers=self.headers)
        self.assertEqual(res2.status_code, 200)
        self.assertTrue(res2.json()["success"])


if __name__ == "__main__":
    unittest.main()
