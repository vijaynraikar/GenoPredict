"""VCF File Storage Service for GenomeAI.

Provides secure persistence for uploaded and demonstration VCF files:
- Sanitizes file paths to strictly eliminate directory traversal risks (e.g., ../, absolute paths).
- Computes SHA-256 integrity hashes for stored genomic files.
- Stores uploads under persistent storage ('data/uploads/vcf/').
- Provides safe retrieval for demonstration and testing VCF files from 'backend/demo_data/vcfs/'.
- Enforces wire and file size boundaries.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import logging
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import uuid

logger = logging.getLogger("genomeai.vcf_storage")

BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_STORAGE_DIR = BASE_DIR / "data" / "uploads" / "vcf"
DEMO_VCFS_DIR = BASE_DIR / "backend" / "demo_data" / "vcfs"

# Limit maximum stored file size to 10 MiB matching existing parser limit
MAX_STORAGE_FILE_SIZE = 10 * 1024 * 1024


def get_vcf_storage_dir() -> Path:
    """Returns the resolved root directory for uploaded VCF storage, ensuring it exists."""
    storage_env = os.getenv("VCF_STORAGE_DIR")
    storage_dir = Path(storage_env).resolve() if storage_env else DEFAULT_STORAGE_DIR.resolve()
    storage_dir.mkdir(parents=True, exist_ok=True)
    return storage_dir


def sanitize_filename(filename: str) -> str:
    """Sanitizes user-supplied filenames to prevent path traversal and shell injection.
    
    Strips directory components and replaces unsafe characters with underscores.
    """
    if not filename:
        return "unnamed_sample.vcf"
    
    # Strip any directory path components
    base_name = Path(filename).name
    # Keep only safe alphanumeric, hyphen, underscore, and dot
    clean_name = re.sub(r"[^a-zA-Z0-9_.-]", "_", base_name)
    # Prevent hidden files
    clean_name = clean_name.lstrip(".")
    if not clean_name:
        clean_name = "sample.vcf"
    return clean_name


def save_uploaded_vcf(
    content: bytes | str,
    original_filename: str,
    case_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Persists uploaded VCF content to disk securely in organized case directory.

    If case_id is provided, stores under data/uploads/vcf/<case_id>/<unique_token>_<filename>.
    Otherwise stores under data/uploads/vcf/<unique_token>_<filename>.

    Returns:
        Dict with storage_path (relative path), file_hash_sha256, file_size_bytes, and original_filename.
    Raises:
        ValueError: If file size exceeds limits or path traversal is attempted.
    """
    storage_dir = get_vcf_storage_dir().resolve()
    safe_orig_name = sanitize_filename(original_filename)

    # Convert str to bytes if necessary
    if isinstance(content, str):
        content_bytes = content.encode("utf-8")
    else:
        content_bytes = content

    file_size = len(content_bytes)
    if file_size > MAX_STORAGE_FILE_SIZE:
        raise ValueError(
            f"VCF file size ({file_size} bytes) exceeds maximum storage limit of {MAX_STORAGE_FILE_SIZE} bytes."
        )

    # Compute SHA-256
    sha256_hash = hashlib.sha256(content_bytes).hexdigest()

    unique_token = uuid.uuid4().hex[:12]
    file_name = f"{unique_token}_{safe_orig_name}"

    if case_id:
        safe_case_id = sanitize_filename(case_id)
        target_dir = storage_dir / safe_case_id
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = (target_dir / file_name).resolve()
        storage_rel_path = f"{safe_case_id}/{file_name}"
    else:
        target_path = (storage_dir / file_name).resolve()
        storage_rel_path = file_name

    # Security check: Ensure target_path is strictly within storage_dir
    try:
        target_path.relative_to(storage_dir)
    except ValueError:
        raise ValueError("Security violation: Target storage path resolves outside of allowed storage directory.")

    with open(target_path, "wb") as f:
        f.write(content_bytes)

    # Also keep a copy in flat storage for backward-compatibility if nested
    if case_id:
        flat_path = (storage_dir / file_name).resolve()
        try:
            flat_path.relative_to(storage_dir)
            with open(flat_path, "wb") as ff:
                ff.write(content_bytes)
        except Exception as copy_err:
            logger.debug(f"Could not write secondary flat copy: {copy_err}")

    logger.info(f"Persisted VCF file '{safe_orig_name}' at '{storage_rel_path}' ({file_size} bytes, SHA256: {sha256_hash[:12]}...)")

    return {
        "storage_path": storage_rel_path,
        "file_hash_sha256": sha256_hash,
        "file_size_bytes": file_size,
        "original_filename": safe_orig_name,
    }


def get_vcf_file_path(storage_filename: str) -> Optional[Path]:
    """Resolves and validates that a stored VCF filename resides securely within the storage directory.
    
    Supports both case-nested paths (e.g., 'CASE-2026-0001/file.vcf') and legacy flat paths ('file.vcf').
    """
    if not storage_filename:
        return None

    storage_dir = get_vcf_storage_dir().resolve()
    norm_filename = storage_filename.replace("\\", "/").strip().lstrip("/")

    # 1. Try direct resolution of relative path
    direct_target = (storage_dir / norm_filename).resolve()
    try:
        direct_target.relative_to(storage_dir)
        if direct_target.exists() and direct_target.is_file():
            return direct_target
    except ValueError:
        logger.warning(f"Path traversal blocked for storage file request: '{storage_filename}'")
        return None

    # 2. Try basename in root directory
    base_name = sanitize_filename(Path(norm_filename).name)
    flat_target = (storage_dir / base_name).resolve()
    try:
        flat_target.relative_to(storage_dir)
        if flat_target.exists() and flat_target.is_file():
            return flat_target
    except ValueError:
        pass

    # 3. Search case subdirectories in storage_dir for matching filename
    try:
        for child in storage_dir.iterdir():
            if child.is_dir():
                sub_target = (child / base_name).resolve()
                try:
                    sub_target.relative_to(storage_dir)
                    if sub_target.exists() and sub_target.is_file():
                        return sub_target
                except ValueError:
                    continue
    except Exception as exc:
        logger.warning(f"Error scanning storage subdirectories: {exc}")

    return None


def read_vcf_content(storage_filename: str) -> Optional[str]:
    """Reads and returns the string content of a stored VCF file, decompressing gzip if needed."""
    file_path = get_vcf_file_path(storage_filename)
    if not file_path:
        return None

    try:
        raw_bytes = file_path.read_bytes()
        # Check gzip magic number
        if raw_bytes[:2] == b"\x1f\x8b":
            return gzip.decompress(raw_bytes).decode("utf-8", errors="replace")
        return raw_bytes.decode("utf-8", errors="replace")
    except Exception as exc:
        logger.error(f"Error reading stored VCF file '{storage_filename}': {exc}")
        return None


def get_demo_vcf_path(demo_filename: str) -> Optional[Path]:
    """Resolves and validates a demonstration VCF file from the demo data directory."""
    if not demo_filename:
        return None

    clean_name = sanitize_filename(demo_filename)
    demo_dir = DEMO_VCFS_DIR.resolve()
    target_path = (demo_dir / clean_name).resolve()

    try:
        target_path.relative_to(demo_dir)
    except ValueError:
        logger.warning(f"Path traversal blocked for demo VCF: '{demo_filename}'")
        return None

    if not target_path.exists() or not target_path.is_file():
        return None

    return target_path


def load_demo_vcf(demo_filename: str) -> Optional[str]:
    """Loads and returns text content of a demo VCF file."""
    path = get_demo_vcf_path(demo_filename)
    if not path:
        return None

    try:
        raw_bytes = path.read_bytes()
        if raw_bytes[:2] == b"\x1f\x8b":
            return gzip.decompress(raw_bytes).decode("utf-8", errors="replace")
        return raw_bytes.decode("utf-8", errors="replace")
    except Exception as exc:
        logger.error(f"Error reading demo VCF '{demo_filename}': {exc}")
        return None


def list_demo_vcfs() -> List[Dict[str, Any]]:
    """Lists available demonstration VCF files."""
    demo_dir = DEMO_VCFS_DIR.resolve()
    if not demo_dir.exists():
        return []

    demos = []
    for f in sorted(demo_dir.glob("*.vcf*")):
        if f.is_file():
            demos.append({
                "filename": f.name,
                "size_bytes": f.stat().st_size,
            })
    return demos
