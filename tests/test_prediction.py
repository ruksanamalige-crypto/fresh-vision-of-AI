"""Tests for dataset discovery, class mapping, EfficientNet-B0, and Grad-CAM."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image
import pytest

from model.dataset_utils import (
    ClassMetadata,
    DatasetNotFoundError,
    collect_split_samples,
    inspect_dataset,
    parse_class_label,
    save_class_names,
)
from model.gradcam import compute_gradcam_heatmap, save_gradcam_visualizations
from model.model_architecture import build_efficientnet_b0_model, configure_fine_tuning
from model.predict import FreshVisionPredictor, ModelNotReadyError, derive_quality_status


def test_parse_class_label_variants() -> None:
    assert parse_class_label("Fresh Apple") == ("Apple", "Fresh", "Fresh Apple")
    assert parse_class_label("rotten_bell_pepper") == ("Bell Pepper", "Rotten", "Rotten Bell Pepper")
    assert parse_class_label("freshbanana") == ("Banana", "Fresh", "Fresh Banana")
    assert parse_class_label("Tomato__Rotten") == ("Tomato", "Rotten", "Rotten Tomato")


def test_missing_dataset_raises_clear_error(tmp_path: Path) -> None:
    with pytest.raises(DatasetNotFoundError):
        inspect_dataset(tmp_path / "nonexistent_dataset")


def test_dataset_discovery_and_splits(tmp_path: Path) -> None:
    for cls_name in ("Fresh Apple", "Rotten Apple", "Fresh Banana", "Rotten Banana"):
        cls_dir = tmp_path / cls_name
        cls_dir.mkdir(parents=True)
        for i in range(6):
            Image.new("RGB", (64, 64), color=(10 * i, 120, 40)).save(cls_dir / f"img_{i}.jpg")

    summary = inspect_dataset(tmp_path)
    assert summary["layout"] == "class_folders"
    assert summary["num_classes"] == 4
    assert summary["total_images"] == 24

    splits, metadata = collect_split_samples(tmp_path, val_split=0.2, test_split=0.2, seed=42)
    assert len(metadata) == 4
    assert len(splits["train"][0]) > 0
    assert len(splits["validation"][0]) > 0
    assert len(splits["test"][0]) > 0


def test_derive_quality_status_thresholds() -> None:
    assert derive_quality_status("Fresh", 95.0, 60.0)[0] == "GOOD"
    assert derive_quality_status("Rotten", 90.0, 60.0)[0] == "POOR"
    status, uncertain, warning = derive_quality_status("Fresh", 42.0, 60.0)
    assert status == "UNCERTAIN"
    assert uncertain is True
    assert warning is not None


def test_model_not_ready_raises_when_missing(tmp_path: Path) -> None:
    predictor = FreshVisionPredictor(
        model_path=tmp_path / "missing.keras",
        class_names_path=tmp_path / "missing.json",
    )
    assert predictor.load() is False
    with pytest.raises(ModelNotReadyError):
        predictor.predict_image(tmp_path / "img.jpg", "FV-1", generated_dir=tmp_path)


def test_efficientnet_gradcam_and_predictor_e2e(tmp_path: Path) -> None:
    # Build EfficientNet-B0 without downloading ImageNet weights for offline unit test
    model, _ = build_efficientnet_b0_model(num_classes=4, use_augmentation=False, weights=None)
    configure_fine_tuning(model, unfreeze_top_layers=10)

    model_path = tmp_path / "test_model.keras"
    model.save(model_path)

    classes = [
        ClassMetadata(0, "Fresh Apple", "Fresh Apple", "Apple", "Fresh"),
        ClassMetadata(1, "Rotten Apple", "Rotten Apple", "Apple", "Rotten"),
        ClassMetadata(2, "Fresh Banana", "Fresh Banana", "Banana", "Fresh"),
        ClassMetadata(3, "Rotten Banana", "Rotten Banana", "Banana", "Rotten"),
    ]
    cls_path = save_class_names(classes, tmp_path / "class_names.json")

    dummy_batch = np.random.uniform(0, 255, size=(1, 224, 224, 3)).astype(np.float32)
    heatmap = compute_gradcam_heatmap(model, dummy_batch, class_index=0)
    assert heatmap.ndim == 2
    assert float(heatmap.min()) >= 0.0
    assert float(heatmap.max()) <= 1.0 + 1e-5

    orig_rgb = np.uint8(dummy_batch[0])
    h_path, o_path = save_gradcam_visualizations(
        orig_rgb, heatmap, tmp_path / "h.png", tmp_path / "o.png"
    )
    assert h_path.exists() and o_path.exists()

    sample_img = tmp_path / "sample.jpg"
    Image.fromarray(orig_rgb).save(sample_img)

    predictor = FreshVisionPredictor(model_path=model_path, class_names_path=cls_path)
    assert predictor.load() is True
    result = predictor.predict_image(sample_img, "FV-E2E-1", generated_dir=tmp_path / "gen")
    assert result["inspection_id"] == "FV-E2E-1"
    assert Path(result["heatmap_path"]).exists()
    assert Path(result["overlay_path"]).exists()
    assert 0.0 <= result["confidence"] <= 100.0
    assert isinstance(result["gradcam_explanation"], str) and len(result["gradcam_explanation"]) > 10
    assert isinstance(result["prediction_message"], str) and len(result["prediction_message"]) > 10
