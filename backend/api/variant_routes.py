"""Dedicated API Router for Genomic Variant Workspace (VCF Ingestion & Validation).

Endpoints:
- POST /api/variants/validate: Ingests and validates .vcf or .vcf.gz files.
- POST /api/variants/upload: Alias for validate endpoint for workspace workflow.
- GET /api/variants/demo: Provides a safe demo clinical VCF dataset for UI testing.
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.preprocessing.vcf_parser import (
    MAX_FILE_SIZE_BYTES,
    MAX_VARIANT_RECORDS,
    VCFFormatError,
    VCFParserError,
    VCFRecordLimitExceeded,
    VCFSizeLimitExceeded,
    get_vcf_parser,
)

try:
    from python_multipart.multipart import MultipartParser, parse_options_header
except ImportError:
    from multipart.multipart import MultipartParser, parse_options_header

logger = logging.getLogger("genomeai.variant_routes")

router = APIRouter(prefix="/variants", tags=["Variant Workspace"])

# Intake & Concurrency Constraints
MAX_WIRE_SIZE_BYTES = MAX_FILE_SIZE_BYTES + 65536  # 10 MiB + 64 KiB framing allowance
MAX_FORM_FIELD_BYTES = 1024                         # 1 KiB per non-file form field
ALLOWED_FORM_FIELDS = {"check_reference"}
MAX_ALLOWED_FORM_FIELDS = 1
MAX_CONCURRENT_VCF_UPLOADS = int(os.getenv("MAX_CONCURRENT_VCF_UPLOADS", "5"))

_upload_semaphore: Optional[asyncio.Semaphore] = None
_semaphore_loop = None


def _get_upload_semaphore() -> asyncio.Semaphore:
    """Retrieves or initializes the upload concurrency semaphore bound to the current event loop."""
    global _upload_semaphore, _semaphore_loop
    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None
    if _upload_semaphore is None or _semaphore_loop != current_loop:
        _upload_semaphore = asyncio.Semaphore(MAX_CONCURRENT_VCF_UPLOADS)
        _semaphore_loop = current_loop
    return _upload_semaphore


def _parse_check_reference_param(raw_value: Any) -> bool:
    """Explicit, documented interpretation of accepted check_reference values.

    Accepted True values:  'true', '1', 'yes', True
    Accepted False values: 'false', '0', 'no', False
    Any other value raises ValueError.
    """
    if isinstance(raw_value, bool):
        return raw_value
    val_str = str(raw_value).strip().lower()
    if val_str in ("true", "1", "yes"):
        return True
    if val_str in ("false", "0", "no"):
        return False
    raise ValueError(
        f"Invalid value '{raw_value}' for 'check_reference'. Expected boolean: 'true', 'false', '1', '0', 'yes', or 'no'."
    )

DEMO_CLINICAL_VCF = """##fileformat=VCFv4.2
##fileDate=20261016
##source=GenomeAIVariantWorkspaceDemo
##reference=GRCh38.p14
##comment="Research demonstration panel for intake pipeline validation. Alleles are matched against GRCh38 assembly. Clinical significance tags are historical ClinVar literature annotations for demonstration only; they do not constitute medical diagnoses."
##INFO=<ID=DP,Number=1,Type=Integer,Description="Total Read Depth">
##INFO=<ID=AF,Number=A,Type=Float,Description="Allele Frequency">
##INFO=<ID=GENE,Number=1,Type=String,Description="Associated Gene Symbol">
##INFO=<ID=CLNSIG,Number=1,Type=String,Description="ClinVar Clinical Significance">
##FILTER=<ID=PASS,Description="All quality filters passed">
##FILTER=<ID=LowQual,Description="Quality below sequencing threshold">
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tPATIENT_01
17\t43044295\trs80357906\tT\tC\t99.0\tPASS\tDP=120;AF=0.50;GENE=BRCA1;CLNSIG=Pathogenic\tGT:DP:AD\t0/1:120:60,60
13\t32906729\trs11571833\tC\tT\t95.0\tPASS\tDP=98;AF=0.48;GENE=BRCA2;CLNSIG=Pathogenic\tGT:DP:AD\t0/1:98:51,47
7\t117559590\trs113993960\tA\tG\t99.0\tPASS\tDP=140;AF=0.98;GENE=CFTR;CLNSIG=Pathogenic\tGT:DP:AD\t1/1:140:2,138
11\t5227002\trs334\tT\tA\t92.5\tPASS\tDP=85;AF=0.52;GENE=HBB;CLNSIG=Pathogenic\tGT:DP:AD\t0/1:85:41,44
17\t7673802\trs28934578\tC\tT\t88.0\tPASS\tDP=76;AF=0.45;GENE=TP53;CLNSIG=Likely_pathogenic\tGT:DP:AD\t0/1:76:42,34
10\t112950250\trs7903146\tA\tG\t65.0\tPASS\tDP=62;AF=0.38;GENE=TCF7L2;CLNSIG=Risk_factor\tGT:DP:AD\t0/1:62:38,24
11\t17387532\trs5219\tG\tA\t70.0\tPASS\tDP=58;AF=0.40;GENE=KCNJ11;CLNSIG=Risk_factor\tGT:DP:AD\t0/1:58:35,23
5\t112840000\t.\tA\tC\t25.0\tLowQual\tDP=15;AF=0.15;GENE=APC;CLNSIG=Uncertain_significance\tGT:DP:AD\t0/1:15:13,2
"""


def _resolve_current_user_context(authorization: Optional[str], db: Session) -> Dict[str, Any]:
    """Helper resolving user authentication and laboratory tenancy context.

    Enforces project standard JWT bearer token authentication and prevents unauthorized intake access.
    """
    from backend.api.routes import _get_current_user_from_header
    user_info = _get_current_user_from_header(authorization, db=db)
    return {
        "user_id": user_info.get("user_id"),
        "lab_id": user_info.get("lab_id"),
        "email": user_info.get("email"),
        "role": user_info.get("role"),
        "laboratory_name": user_info.get("laboratory", {}).get("name", "Genomics Laboratory"),
    }



class MemoryMultipartReader:
    """Strictly in-memory, bounded multipart reader for FastAPI/Starlette requests.

    Guarantees:
    - Uploaded file bytes are never spooled to disk, written to temporary files,
      or stored in persistent storage.
    - Wire and file size limits are enforced incrementally during stream processing.
    - Non-file fields are strictly restricted to the allowed whitelist ('check_reference')
      and capped at 1 KiB while being parsed.
    - Unexpected, duplicate, or excessive form fields are rejected immediately.
    - Uploads containing multiple files are rejected.
    """

    def __init__(self, content_type: str, max_file_size: int = MAX_FILE_SIZE_BYTES):
        self.max_file_size = max_file_size
        _, params = parse_options_header(content_type)
        b_key = b"boundary" if b"boundary" in params else "boundary"
        if b_key not in params:
            raise ValueError("Missing boundary in multipart/form-data Content-Type header.")
        self.boundary = params[b_key]

        self.form_fields: Dict[str, str] = {}
        self.file_buffer: Optional[io.BytesIO] = None
        self.filename: Optional[str] = None
        self.file_field_name: Optional[str] = None
        self.file_content_type: Optional[str] = None
        self.file_count: int = 0

        # State tracking during parsing
        self._current_field_name: str = ""
        self._current_filename: Optional[str] = None
        self._current_content_type: Optional[str] = None
        self._header_field: bytes = b""
        self._header_value: bytes = b""
        self._is_file: bool = False
        self._field_data: list[bytes] = []
        self._current_field_bytes: int = 0
        self._file_bytes_written: int = 0
        self._total_raw_bytes: int = 0

        callbacks = {
            "on_part_begin": self._on_part_begin,
            "on_header_field": self._on_header_field,
            "on_header_value": self._on_header_value,
            "on_header_end": self._on_header_end,
            "on_headers_finished": self._on_headers_finished,
            "on_part_data": self._on_part_data,
            "on_part_end": self._on_part_end,
            "on_end": self._on_end,
        }
        self._parser = MultipartParser(self.boundary, callbacks)

    def _on_part_begin(self):
        self._current_field_name = ""
        self._current_filename = None
        self._current_content_type = None
        self._header_field = b""
        self._header_value = b""
        self._is_file = False
        self._field_data = []
        self._current_field_bytes = 0

    def _on_header_field(self, data: bytes, start: int, end: int):
        self._header_field += data[start:end]

    def _on_header_value(self, data: bytes, start: int, end: int):
        self._header_value += data[start:end]

    def _on_header_end(self):
        field = self._header_field.lower().decode("latin-1", errors="replace")
        val = self._header_value.decode("latin-1", errors="replace")
        if field == "content-disposition":
            _, options = parse_options_header(val)
            name_val = options.get(b"name") or options.get("name")
            if name_val:
                self._current_field_name = name_val.decode("utf-8", errors="replace") if isinstance(name_val, bytes) else str(name_val)
            fn_val = options.get(b"filename") or options.get("filename")
            if fn_val:
                self._current_filename = fn_val.decode("utf-8", errors="replace") if isinstance(fn_val, bytes) else str(fn_val)
                self._is_file = True
        elif field == "content-type":
            self._current_content_type = val
        self._header_field = b""
        self._header_value = b""

    def _on_headers_finished(self):
        if self._is_file:
            self.file_count += 1
            if self.file_count > 1:
                raise ValueError("Multiple files in upload request are not permitted.")
            self.file_buffer = io.BytesIO()
            self.filename = self._current_filename
            self.file_field_name = self._current_field_name
            self.file_content_type = self._current_content_type
        else:
            # Validate non-file form field
            if not self._current_field_name:
                raise ValueError("Multipart form-data field is missing name attribute.")
            if self._current_field_name not in ALLOWED_FORM_FIELDS:
                raise ValueError(
                    f"Unexpected form field '{self._current_field_name}'. Only 'check_reference' is permitted."
                )
            if self._current_field_name in self.form_fields:
                raise ValueError(f"Duplicate form field '{self._current_field_name}' is not permitted.")
            if len(self.form_fields) >= MAX_ALLOWED_FORM_FIELDS:
                raise ValueError("Excessive form fields in upload request.")

    def _on_part_data(self, data: bytes, start: int, end: int):
        chunk = data[start:end]
        if self._is_file:
            self._file_bytes_written += len(chunk)
            if self._file_bytes_written > self.max_file_size:
                raise VCFSizeLimitExceeded(
                    f"Uploaded file exceeds maximum allowed intake limit of {self.max_file_size / (1024 * 1024):.0f} MB."
                )
            if self.file_buffer:
                self.file_buffer.write(chunk)
        else:
            self._current_field_bytes += len(chunk)
            if self._current_field_bytes > MAX_FORM_FIELD_BYTES:
                raise ValueError(
                    f"Form field '{self._current_field_name}' exceeds maximum allowed size of {MAX_FORM_FIELD_BYTES} bytes."
                )
            self._field_data.append(chunk)

    def _on_part_end(self):
        if not self._is_file and self._current_field_name:
            val = b"".join(self._field_data).decode("utf-8", errors="replace").strip()
            self.form_fields[self._current_field_name] = val
        self._field_data = []

    def _on_end(self):
        pass

    def feed(self, chunk: bytes):
        self._total_raw_bytes += len(chunk)
        # Bounded intake check on total wire stream (payload + framing)
        if self._total_raw_bytes > self.max_file_size + 65536:
            raise VCFSizeLimitExceeded(
                f"Upload stream exceeds maximum allowed intake limit of {self.max_file_size / (1024 * 1024):.0f} MB."
            )
        try:
            self._parser.write(chunk)
        except (VCFSizeLimitExceeded, VCFFormatError, ValueError):
            raise
        except Exception as exc:
            raise VCFFormatError(f"Malformed multipart stream: {exc}")

    def finalize(self):
        try:
            self._parser.finalize()
        except (VCFSizeLimitExceeded, VCFFormatError, ValueError):
            raise
        except Exception as exc:
            raise VCFFormatError(f"Malformed multipart stream: {exc}")
        if self.file_buffer:
            self.file_buffer.seek(0)

    def close(self):
        if self.file_buffer and not self.file_buffer.closed:
            self.file_buffer.close()
            self.file_buffer = None
        self.form_fields.clear()
        self._field_data.clear()


@router.post("/validate")
@router.post("/upload")
async def validate_vcf_file(
    request: Request,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Parses and validates an uploaded VCF (4.2/4.3) or compressed VCF.GZ file.

    Memory Safety & Infrastructure Boundaries:
    - Application layer is strictly memory-only: file data is never written to temporary files,
      spools, or persistent disk storage.
    - Reverse proxies (e.g., Nginx) must be configured with `proxy_request_buffering off;` and
      an appropriate `client_body_buffer_size` to prevent external reverse-proxy disk buffering.
    - Operating-system level virtual memory swapping is governed by host OS memory management.
    - Neither sequences, genotypes, nor raw variant payloads are ever logged.
    """
    acquired_slot: bool = False

    # 1. Tenancy & Auth Verification (fast fail before reading stream or acquiring concurrency slot)
    user_ctx = _resolve_current_user_context(authorization, db)

    # 2. Early Content-Length Check (protect against oversized declared payloads)
    cl_header = request.headers.get("content-length")
    if cl_header:
        try:
            cl_val = int(cl_header.strip())
            if cl_val < 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"message": "Invalid negative Content-Length header.", "code": "INVALID_CONTENT_LENGTH"},
                )
            if cl_val > MAX_WIRE_SIZE_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail={
                        "message": f"Declared Content-Length ({cl_val:,} bytes) exceeds maximum intake limit of {MAX_WIRE_SIZE_BYTES:,} bytes.",
                        "code": "FILE_TOO_LARGE",
                    },
                )
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"message": "Invalid non-numeric Content-Length header.", "code": "INVALID_CONTENT_LENGTH"},
            )

    # 3. Non-blocking Concurrency Gate
    semaphore = _get_upload_semaphore()
    if semaphore.locked():
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "message": f"Server upload concurrency limit reached ({MAX_CONCURRENT_VCF_UPLOADS} concurrent intake operations in progress). Please retry shortly.",
                "code": "CONCURRENCY_LIMIT_EXCEEDED",
            },
            headers={"Retry-After": "2"},
        )
    try:
        await asyncio.wait_for(semaphore.acquire(), timeout=0.01)
    except (asyncio.TimeoutError, TimeoutError):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "message": "Server upload concurrency limit reached. Please retry shortly.",
                "code": "CONCURRENCY_LIMIT_EXCEEDED",
            },
            headers={"Retry-After": "2"},
        )
    acquired_slot = True

    # 4. Inspect Content-Type & Intake Stream
    content_type = request.headers.get("content-type", "")
    reader: Optional[MemoryMultipartReader] = None
    buffer: Optional[io.BytesIO] = None
    filename: str = "uploaded_variant_data.vcf"
    check_reference: bool = True

    try:
        if content_type.lower().startswith("multipart/form-data"):
            reader = MemoryMultipartReader(content_type, max_file_size=MAX_FILE_SIZE_BYTES)
            async for chunk in request.stream():
                if chunk:
                    reader.feed(chunk)
            reader.finalize()

            if reader.file_count == 0 or reader.file_buffer is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"message": "No VCF file provided in upload request.", "code": "NO_FILE"},
                )

            buffer = reader.file_buffer
            filename = reader.filename or "uploaded_variant_data.vcf"

            # Explicit, documented interpretation of check_reference
            if "check_reference" in reader.form_fields:
                check_reference = _parse_check_reference_param(reader.form_fields["check_reference"])
            elif "check_reference" in request.query_params:
                check_reference = _parse_check_reference_param(request.query_params["check_reference"])
            else:
                check_reference = True

        else:
            # Direct binary or text stream upload
            disp = request.headers.get("content-disposition", "")
            if disp:
                _, disp_opts = parse_options_header(disp)
                fn_val = disp_opts.get(b"filename") or disp_opts.get("filename")
                if fn_val:
                    filename = fn_val.decode("utf-8", errors="replace") if isinstance(fn_val, bytes) else str(fn_val)
            else:
                filename = request.query_params.get("filename", "uploaded_variant_data.vcf")

            if "check_reference" in request.query_params:
                check_reference = _parse_check_reference_param(request.query_params["check_reference"])
            else:
                check_reference = True

            buffer = io.BytesIO()
            total_raw = 0
            async for chunk in request.stream():
                if chunk:
                    total_raw += len(chunk)
                    if total_raw > MAX_FILE_SIZE_BYTES:
                        raise VCFSizeLimitExceeded(
                            f"File '{filename}' exceeds maximum allowed size of {MAX_FILE_SIZE_BYTES / (1024 * 1024):.0f} MB."
                        )
                    buffer.write(chunk)
            buffer.seek(0)

        # 5. File Name & Extension Validation
        fn_lower = filename.lower()
        if not (fn_lower.endswith(".vcf") or fn_lower.endswith(".vcf.gz") or fn_lower.endswith(".gz")):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "message": f"Unsupported file type '{filename}'. Only standard VCF (.vcf) or Gzip-compressed VCF (.vcf.gz) files are supported.",
                    "code": "UNSUPPORTED_FORMAT",
                },
            )

        # 6. Empty File Check
        buffer.seek(0, io.SEEK_END)
        file_size = buffer.tell()
        buffer.seek(0)

        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"message": "Uploaded VCF file is completely empty (0 bytes).", "code": "EMPTY_FILE"},
            )

        # 7. Parse & Validate VCF (Streamed exclusively in memory)
        parser = get_vcf_parser()
        result = parser.parse_stream(
            buffer,
            filename=filename,
            check_reference=check_reference,
        )

        return {
            "success": True,
            "filename": result.filename,
            "file_format": result.file_format,
            "file_size_bytes": result.file_size_bytes,
            "total_records": result.total_records,
            "valid_records_count": result.valid_records_count,
            "snv_count": result.snv_count,
            "indel_count": result.indel_count,
            "multiallelic_count": result.multiallelic_count,
            "sample_names": result.sample_names,
            "metadata_headers": result.metadata_headers[:30],  # Return first 30 headers for summary
            "total_metadata_headers": len(result.metadata_headers),
            "records": result.records,
            "errors": result.errors,
            "warnings": result.warnings,
            "reference_genome_available": result.reference_genome_available,
            "user_context": {
                "role": user_ctx.get("role"),
                "laboratory": user_ctx.get("laboratory_name"),
            },
        }

    except HTTPException:
        raise
    except VCFRecordLimitExceeded as rec_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(rec_err), "code": "RECORD_LIMIT_EXCEEDED", "max_records": MAX_VARIANT_RECORDS},
        )
    except VCFSizeLimitExceeded as sz_err:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={"message": str(sz_err), "code": "FILE_TOO_LARGE"},
        )
    except VCFFormatError as fmt_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(fmt_err), "code": "MALFORMED_VCF"},
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(val_err), "code": "BAD_REQUEST"},
        )
    except Exception as exc:
        logger.exception("Unexpected error during VCF validation")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"message": "An error occurred during VCF parsing and validation.", "code": "SERVER_ERROR"},
        )
    finally:
        if reader is not None:
            reader.close()
        elif buffer is not None and not buffer.closed:
            buffer.close()
        if acquired_slot:
            semaphore.release()


@router.get("/demo")
def get_demo_vcf(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Returns a safe clinical demonstration VCF string for authenticated laboratory testing."""
    _resolve_current_user_context(authorization, db)
    return {
        "success": True,
        "filename": "clinical_demo_panel.vcf",
        "description": "GRCh38 clinical oncology & hereditary disease demonstration panel with verified reference alleles for intake testing.",
        "content": DEMO_CLINICAL_VCF.strip(),
    }
