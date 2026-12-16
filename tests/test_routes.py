"""Integration tests for Flask routes, error handling, and full inspection workflow."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image
import pytest

from app import create_app
from model.dataset_utils import ClassMetadata, save_class_names
from model.model_architecture import build_efficientnet_b0_model
from model.predict import FreshVisionPredictor


def _make_jpeg_stream(color: tuple[int, int, int] = (45, 160, 55)) -> io.BytesIO:
    buf = io.BytesIO()
    Image.new("RGB", (224, 224), color=color).save(buf, format="JPEG")
    buf.seek(0)
    return buf


@pytest.fixture()
def client_with_model(tmp_path: Path):
    model, _ = build_efficientnet_b0_model(num_classes=2, use_augmentation=False, weights=None)
    model_path = tmp_path / "best_model.keras"
    model.save(model_path)

    cls_path = save_class_names(
        [
            ClassMetadata(0, "Fresh Apple", "Fresh Apple", "Apple", "Fresh"),
            ClassMetadata(1, "Rotten Apple", "Rotten Apple", "Apple", "Rotten"),
        ],
        tmp_path / "class_names.json",
    )
    predictor = FreshVisionPredictor(model_path=model_path, class_names_path=cls_path)
    predictor.load()

    app = create_app(
        test_config={
            "TESTING": True,
            "DATABASE_PATH": tmp_path / "test.db",
            "UPLOAD_DIR": tmp_path / "uploads",
            "GENERATED_DIR": tmp_path / "generated",
            "PDF_REPORT_DIR": tmp_path / "pdf",
            "CSV_REPORT_DIR": tmp_path / "csv",
            "EVALUATION_DIR": tmp_path / "eval",
        },
        predictor=predictor,
    )
    return app.test_client()


def test_pages_render_and_health(client_with_model) -> None:
    assert client_with_model.get("/").status_code == 200
    assert client_with_model.get("/about").status_code == 200
    assert client_with_model.get("/history").status_code == 200

    health = client_with_model.get("/health")
    assert health.status_code == 200
    assert health.get_json()["model_ready"] is True


def test_predict_history_and_downloads_workflow(client_with_model) -> None:
    resp = client_with_model.post(
        "/predict",
        data={"image": (_make_jpeg_stream(), "apple.jpg")},
        content_type="multipart/form-data",
        headers={"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"},
    )
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["success"] is True
    inspection_id = payload["result"]["inspection_id"]

    # Detail page & REST inspection detail
    assert client_with_model.get(f"/inspection/{inspection_id}").status_code == 200
    assert client_with_model.get(f"/results/{inspection_id}").status_code == 200
    api_detail = client_with_model.get(f"/api/inspections/{inspection_id}")
    assert api_detail.status_code == 200
    assert api_detail.get_json()["result"]["inspection_id"] == inspection_id

    # Dashboard & history REST endpoints
    dash_resp = client_with_model.get("/api/dashboard")
    assert dash_resp.status_code == 200
    assert dash_resp.get_json()["stats"]["total_inspections"] == 1
    assert dash_resp.get_json()["validated_accuracy"] is None

    hist_resp = client_with_model.get("/api/inspections?condition=fresh")
    assert hist_resp.status_code == 200
    assert "records" in hist_resp.get_json()

    about_resp = client_with_model.get("/api/about")
    assert about_resp.status_code == 200
    assert about_resp.get_json()["model_ready"] is True

    # PDF download
    pdf_resp = client_with_model.get(f"/download/pdf/{inspection_id}")
    assert pdf_resp.status_code == 200
    assert pdf_resp.data.startswith(b"%PDF-")

    # CSV download
    csv_resp = client_with_model.get("/download/csv")
    assert csv_resp.status_code == 200
    assert b"Inspection ID" in csv_resp.data
    assert inspection_id.encode() in csv_resp.data

    # Clear history
    clr_resp = client_with_model.post(
        "/clear-history",
        headers={"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"},
    )
    assert clr_resp.status_code == 200
    assert clr_resp.get_json()["deleted_count"] == 1


def test_predict_rejects_invalid_file(client_with_model) -> None:
    resp = client_with_model.post(
        "/predict",
        data={"image": (io.BytesIO(b"bad"), "notes.txt")},
        content_type="multipart/form-data",
        headers={"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"},
    )
    assert resp.status_code == 400
    assert resp.get_json()["success"] is False


def test_predict_returns_503_when_model_missing(tmp_path: Path) -> None:
    untrained_predictor = FreshVisionPredictor(
        model_path=tmp_path / "missing.keras",
        class_names_path=tmp_path / "missing.json",
    )
    app = create_app(
        test_config={
            "TESTING": True,
            "DATABASE_PATH": tmp_path / "test.db",
            "UPLOAD_DIR": tmp_path / "uploads",
            "GENERATED_DIR": tmp_path / "generated",
            "PDF_REPORT_DIR": tmp_path / "pdf",
            "CSV_REPORT_DIR": tmp_path / "csv",
            "EVALUATION_DIR": tmp_path / "eval",
        },
        predictor=untrained_predictor,
    )
    client = app.test_client()
    resp = client.post(
        "/predict",
        data={"image": (_make_jpeg_stream(), "apple.jpg")},
        content_type="multipart/form-data",
        headers={"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"},
    )
    assert resp.status_code == 503
    assert resp.get_json()["success"] is False


def test_api_predict_and_clear_history(client_with_model) -> None:
    resp = client_with_model.post(
        "/api/predict",
        data={"image": (_make_jpeg_stream(), "banana.jpg")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert "gradcam_explanation" in data["result"]
    assert "prediction_message" in data["result"]

    clr = client_with_model.post("/api/clear-history")
    assert clr.status_code == 200
    assert clr.get_json()["deleted_count"] == 1
