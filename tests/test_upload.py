"""Tests for image upload security and format validation."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image
import pytest
from werkzeug.datastructures import FileStorage

from utils.validators import UploadValidationError, validate_and_save_upload


def _make_image_bytes(fmt: str = "JPEG", size: tuple[int, int] = (64, 64)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=(34, 139, 34))
    img.save(buf, format=fmt)
    return buf.getvalue()


def test_valid_jpeg_upload(tmp_path: Path) -> None:
    payload = _make_image_bytes("JPEG")
    fs = FileStorage(stream=io.BytesIO(payload), filename="fresh_apple.jpg", content_type="image/jpeg")
    safe_name, saved_path = validate_and_save_upload(fs, upload_dir=tmp_path)
    assert safe_name == "fresh_apple.jpg"
    assert saved_path.exists()
    assert saved_path.read_bytes() == payload


def test_valid_png_upload(tmp_path: Path) -> None:
    payload = _make_image_bytes("PNG")
    fs = FileStorage(stream=io.BytesIO(payload), filename="../my_tomato.png", content_type="image/png")
    safe_name, saved_path = validate_and_save_upload(fs, upload_dir=tmp_path)
    assert safe_name == "my_tomato.png"
    assert saved_path.exists()


def test_reject_invalid_extension(tmp_path: Path) -> None:
    fs = FileStorage(stream=io.BytesIO(b"hello"), filename="script.exe")
    with pytest.raises(UploadValidationError, match="Unsupported file extension"):
        validate_and_save_upload(fs, upload_dir=tmp_path)


def test_reject_empty_upload(tmp_path: Path) -> None:
    fs = FileStorage(stream=io.BytesIO(b""), filename="empty.jpg")
    with pytest.raises(UploadValidationError, match="empty"):
        validate_and_save_upload(fs, upload_dir=tmp_path)


def test_reject_corrupted_image(tmp_path: Path) -> None:
    fs = FileStorage(stream=io.BytesIO(b"not-a-real-jpeg-stream"), filename="corrupt.jpg")
    with pytest.raises(UploadValidationError, match="Corrupted"):
        validate_and_save_upload(fs, upload_dir=tmp_path)


def test_reject_oversized_upload(tmp_path: Path) -> None:
    payload = _make_image_bytes("PNG")
    fs = FileStorage(stream=io.BytesIO(payload), filename="big.png")
    with pytest.raises(UploadValidationError, match="exceeds"):
        validate_and_save_upload(fs, upload_dir=tmp_path, max_bytes=10)
