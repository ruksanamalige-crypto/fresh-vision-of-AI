"""Tests for SQLite persistence, ReportLab PDF, and Pandas CSV report generation."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from PIL import Image

from database.db import (
    clear_inspections,
    get_dashboard_stats,
    get_inspection,
    get_produce_breakdown,
    init_db,
    list_inspections,
    save_inspection,
)
from utils.reports import generate_csv_report, generate_pdf_report


def _sample_record(tmp_path: Path, inspection_id: str = "FV-TEST-001") -> dict:
    orig = tmp_path / f"{inspection_id}_orig.png"
    heat = tmp_path / f"{inspection_id}_heat.png"
    over = tmp_path / f"{inspection_id}_over.png"
    for p, color in ((orig, (40, 160, 60)), (heat, (220, 60, 20)), (over, (140, 120, 40))):
        Image.new("RGB", (224, 224), color=color).save(p)

    return {
        "inspection_id": inspection_id,
        "timestamp": "2026-12-15 18:00:00",
        "original_filename": "apple.jpg",
        "stored_image_path": str(orig),
        "original_preview_path": str(orig),
        "heatmap_path": str(heat),
        "overlay_path": str(over),
        "predicted_class": "Fresh Apple",
        "produce_type": "Apple",
        "freshness": "Fresh",
        "confidence": 96.42,
        "quality_status": "GOOD",
        "is_uncertain": False,
        "uncertainty_warning": None,
        "top_predictions": [{"class_name": "Fresh Apple", "produce_type": "Apple", "freshness": "Fresh", "confidence": 96.42}],
    }


def test_sqlite_crud_and_stats(tmp_path: Path) -> None:
    db_path = tmp_path / "inspections.db"
    init_db(db_path)

    rec1 = _sample_record(tmp_path, "FV-TEST-001")
    rec2 = _sample_record(tmp_path, "FV-TEST-002")
    rec2["freshness"] = "Rotten"
    rec2["predicted_class"] = "Rotten Apple"
    rec2["quality_status"] = "POOR"

    save_inspection(rec1, db_path=db_path)
    save_inspection(rec2, db_path=db_path)

    fetched = get_inspection("FV-TEST-001", db_path=db_path)
    assert fetched is not None
    assert fetched["produce_type"] == "Apple"

    rows = list_inspections(db_path=db_path)
    assert len(rows) == 2

    stats = get_dashboard_stats(db_path=db_path)
    assert stats["total_inspections"] == 2
    assert stats["fresh_count"] == 1
    assert stats["rotten_count"] == 1

    breakdown = get_produce_breakdown(db_path=db_path)
    assert len(breakdown) == 1
    assert breakdown[0]["produce_type"] == "Apple"
    assert breakdown[0]["fresh_count"] == 1
    assert breakdown[0]["rotten_count"] == 1

    deleted = clear_inspections(db_path=db_path)
    assert len(deleted) == 2
    assert list_inspections(db_path=db_path) == []


def test_pdf_and_csv_generation(tmp_path: Path) -> None:
    record = _sample_record(tmp_path)
    pdf_path = generate_pdf_report(record, output_path=tmp_path / "report.pdf")
    assert pdf_path.exists()
    assert pdf_path.read_bytes().startswith(b"%PDF-")

    csv_path = generate_csv_report([record], output_path=tmp_path / "history.csv")
    assert csv_path.exists()
    df = pd.read_csv(csv_path)
    assert list(df.columns) == [
        "Inspection ID",
        "Date and Time",
        "Image Filename",
        "Produce Type",
        "Freshness Condition",
        "Confidence Score (%)",
        "Quality Status",
    ]
    assert len(df) == 1
    assert df.iloc[0]["Inspection ID"] == "FV-TEST-001"
