"""Secure upload validation for FreshVision AI."""

from __future__ import annotations

import io
from pathlib import Path
from uuid import uuid4

from PIL import Image, UnidentifiedImageError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from config import Config


class UploadValidationError(ValueError):
    """Raised when an uploaded image fails security, format, or integrity checks."""


def validate_and_save_upload(
    file_storage: FileStorage | None,
    upload_dir: Path | str = Config.UPLOAD_DIR,
    max_bytes: int = Config.MAX_CONTENT_LENGTH,
    allowed_extensions: set[str] | None = None,
) -> tuple[str, Path]:
    """Validate an uploaded image and persist it securely to disk.

    Rejects missing files, empty payloads, invalid extensions, oversized files,
    non-JPEG/PNG payloads, and corrupted/truncated images.

    Returns:
        (safe_original_filename, saved_file_path)
    """
    allowed_exts = allowed_extensions or Config.ALLOWED_EXTENSIONS

    if file_storage is None or not file_storage.filename:
        raise UploadValidationError("No image file was provided. Please select a JPG, JPEG, or PNG image.")

    safe_name = secure_filename(file_storage.filename)
    if not safe_name or "." not in safe_name:
        raise UploadValidationError("Invalid filename. Please upload a valid .jpg, .jpeg, or .png file.")

    ext = safe_name.rsplit(".", 1)[1].lower()
    if ext not in allowed_exts:
        raise UploadValidationError(
            f"Unsupported file extension '.{ext}'. Only JPG, JPEG, and PNG images are allowed."
        )

    raw_bytes = file_storage.read()
    if not raw_bytes:
        raise UploadValidationError("The uploaded file is empty (0 bytes).")

    if len(raw_bytes) > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise UploadValidationError(
            f"File size exceeds the {max_mb:.1f} MB limit."
        )

    # Verify image signature & integrity twice: verify() checks headers, load() decodes pixel stream
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img_check:
            img_format = (img_check.format or "").upper()
            img_check.verify()

        with Image.open(io.BytesIO(raw_bytes)) as img_decode:
            img_decode.load()
            if img_decode.width < 16 or img_decode.height < 16:
                raise UploadValidationError("Image resolution is too small (minimum 16x16 pixels).")
    except UploadValidationError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise UploadValidationError(f"Corrupted or unreadable image file: {exc}") from exc

    if img_format not in Config.ALLOWED_PIL_FORMATS:
        raise UploadValidationError(
            f"Unsupported image format '{img_format or 'unknown'}'. Only JPEG and PNG are permitted."
        )

    target_dir = Path(upload_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    unique_name = f"{uuid4().hex[:12]}_{safe_name}"
    saved_path = target_dir / unique_name
    saved_path.write_bytes(raw_bytes)

    return safe_name, saved_path
