"""Reusable prediction and Grad-CAM service for FreshVision AI."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
import tensorflow as tf

from config import Config
from model.dataset_utils import ClassMetadata, load_class_names, preprocess_pil_image
from model.gradcam import generate_gradcam_for_image


class ModelNotReadyError(RuntimeError):
    """Raised when the trained model or class mapping file is missing."""


def derive_quality_status(
    freshness: str,
    confidence_pct: float,
    threshold_pct: float,
) -> tuple[str, bool, str | None]:
    """Determine quality status label and optional uncertainty warning."""
    if confidence_pct < threshold_pct:
        warning = (
            f"Low prediction confidence ({confidence_pct:.2f}% < {threshold_pct:.0f}% threshold). "
            "Model confidence is not a calibrated probability of food safety; "
            "please re-inspect visually or capture a clearer image."
        )
        return "UNCERTAIN", True, warning

    if freshness.lower() == "fresh":
        return "GOOD", False, None
    if freshness.lower() == "rotten":
        return "POOR", False, None
    return "REVIEW", False, None


def build_prediction_message(
    produce_type: str,
    freshness: str,
    confidence_pct: float,
    quality_status: str,
) -> str:
    """Return a clear, user-facing interpretation message for the prediction."""
    if quality_status == "UNCERTAIN":
        return (
            f"Low-confidence detection for {produce_type} ({confidence_pct:.2f}%). "
            "Please upload a clearer, well-lit image centered on a single item."
        )
    if freshness.lower() == "fresh":
        return (
            f"The inspected {produce_type} appears Fresh with {confidence_pct:.2f}% model confidence "
            "and shows healthy surface characteristics."
        )
    if freshness.lower() == "rotten":
        return (
            f"Visual spoilage indicators detected on the {produce_type} ({confidence_pct:.2f}% model confidence). "
            "Quality status is marked POOR—inspect highlighted Grad-CAM regions and discard if spoiled."
        )
    return f"Inspected {produce_type} classified as {freshness} ({confidence_pct:.2f}% confidence)."


class FreshVisionPredictor:
    """Singleton-style inference service loading EfficientNet-B0 once at startup."""

    def __init__(
        self,
        model_path: Path | str = Config.MODEL_PATH,
        class_names_path: Path | str = Config.CLASS_NAMES_PATH,
        confidence_threshold: float = Config.CONFIDENCE_THRESHOLD,
    ) -> None:
        self.model_path = Path(model_path)
        self.class_names_path = Path(class_names_path)
        self.confidence_threshold = float(confidence_threshold)
        self.model: tf.keras.Model | None = None
        self.classes: list[ClassMetadata] = []
        self.load_error: str | None = None

    def load(self) -> bool:
        """Load the trained Keras model and class names into memory."""
        if not self.model_path.exists():
            self.load_error = (
                f"Trained model file not found at '{self.model_path}'. "
                "Please place your dataset in 'dataset/' and run `python -m model.train`."
            )
            self.model = None
            return False

        if not self.class_names_path.exists():
            self.load_error = (
                f"Class names file not found at '{self.class_names_path}'. "
                "Run `python -m model.train` to generate class_names.json."
            )
            self.model = None
            return False

        self.model = tf.keras.models.load_model(self.model_path)
        self.classes = load_class_names(self.class_names_path)
        self.load_error = None
        return True

    @property
    def is_ready(self) -> bool:
        """Return True if both model and class mappings are loaded."""
        return self.model is not None and len(self.classes) > 0

    def predict_image(
        self,
        image_path: Path | str,
        inspection_id: str,
        generated_dir: Path | str = Config.GENERATED_DIR,
    ) -> dict[str, Any]:
        """Run inference and Grad-CAM generation for a validated image file."""
        if not self.is_ready:
            # Attempt lazy load in case model was trained after app startup
            if not self.load():
                raise ModelNotReadyError(self.load_error or "Trained model is not loaded.")

        assert self.model is not None

        with Image.open(image_path) as img:
            preprocessed_batch, rgb_resized = preprocess_pil_image(img, Config.IMG_SIZE)

        probs = self.model.predict(preprocessed_batch, verbose=0)[0]
        pred_idx = int(np.argmax(probs))
        confidence_prob = float(probs[pred_idx])
        confidence_pct = round(confidence_prob * 100.0, 2)
        threshold_pct = round(self.confidence_threshold * 100.0, 2)

        predicted_meta = self.classes[pred_idx]
        quality_status, is_uncertain, uncertainty_warning = derive_quality_status(
            predicted_meta.freshness,
            confidence_pct,
            threshold_pct,
        )

        # Save resized RGB copy and Grad-CAM artifacts
        out_dir = Path(generated_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        original_preview_path = out_dir / f"{inspection_id}_original.png"
        Image.fromarray(rgb_resized).save(original_preview_path)

        gradcam_files = generate_gradcam_for_image(
            model=self.model,
            preprocessed_batch=preprocessed_batch,
            original_rgb=rgb_resized,
            class_index=pred_idx,
            file_prefix=inspection_id,
            output_dir=out_dir,
            predicted_class=predicted_meta.display_name,
            freshness=predicted_meta.freshness,
        )
        prediction_message = build_prediction_message(
            predicted_meta.produce_type,
            predicted_meta.freshness,
            confidence_pct,
            quality_status,
        )

        # Top-3 class probabilities for detailed UI breakdown
        top_indices = np.argsort(probs)[::-1][:3]
        top_predictions = [
            {
                "class_name": self.classes[int(i)].display_name,
                "produce_type": self.classes[int(i)].produce_type,
                "freshness": self.classes[int(i)].freshness,
                "confidence": round(float(probs[int(i)]) * 100.0, 2),
            }
            for i in top_indices
        ]

        timestamp_str = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")

        return {
            "inspection_id": inspection_id,
            "predicted_class": predicted_meta.display_name,
            "raw_class_name": predicted_meta.raw_name,
            "produce_type": predicted_meta.produce_type,
            "freshness": predicted_meta.freshness,
            "confidence": confidence_pct,
            "confidence_threshold": threshold_pct,
            "quality_status": quality_status,
            "is_uncertain": is_uncertain,
            "uncertainty_warning": uncertainty_warning,
            "prediction_message": prediction_message,
            "gradcam_explanation": gradcam_files["explanation"],
            "timestamp": timestamp_str,
            "top_predictions": top_predictions,
            "original_preview_path": str(original_preview_path),
            "heatmap_path": str(gradcam_files["heatmap_path"]),
            "overlay_path": str(gradcam_files["overlay_path"]),
            "disclaimer": (
                "Confidence indicates model softmax score across the trained classes and is not "
                "a scientifically calibrated probability of microbiological food safety. "
                "Grad-CAM highlights image regions influencing the model prediction."
            ),
        }
