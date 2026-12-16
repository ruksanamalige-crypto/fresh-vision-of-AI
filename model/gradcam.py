"""Grad-CAM explainable AI implementation using TensorFlow GradientTape and OpenCV."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np
import tensorflow as tf
from tensorflow.keras import Model

from config import Config


def find_target_conv_layer(backbone: Model) -> str:
    """Locate the final 4D convolutional/activation feature map layer in EfficientNet-B0."""
    preferred_names = ("top_conv", "top_activation")
    backbone_layer_names = {layer.name for layer in backbone.layers}
    for name in preferred_names:
        if name in backbone_layer_names:
            return name

    for layer in reversed(backbone.layers):
        output_shape = getattr(layer, "output_shape", None)
        if output_shape is None and hasattr(layer, "output"):
            output_shape = tuple(layer.output.shape)
        if output_shape is not None and len(output_shape) == 4:
            return layer.name

    raise ValueError("Unable to locate a 4D convolutional layer inside the EfficientNet-B0 backbone.")


def compute_gradcam_heatmap(
    model: Model,
    preprocessed_batch: np.ndarray,
    class_index: int,
    target_conv_layer: str | None = None,
) -> np.ndarray:
    """Compute a normalized [0, 1] Grad-CAM heatmap for `class_index`.

    Uses the EfficientNet-B0 backbone submodel and classification head layers
    directly inside `tf.GradientTape` to avoid nested-model graph disconnection.
    """
    backbone = model.get_layer("efficientnetb0")
    conv_name = target_conv_layer or find_target_conv_layer(backbone)
    conv_layer = backbone.get_layer(conv_name)

    conv_extractor = Model(
        inputs=backbone.inputs,
        outputs=[conv_layer.output, backbone.output],
        name="gradcam_backbone_extractor",
    )

    backbone_idx = next(
        idx for idx, layer in enumerate(model.layers) if layer.name == "efficientnetb0"
    )
    head_layers = model.layers[backbone_idx + 1 :]

    img_tensor = tf.convert_to_tensor(preprocessed_batch, dtype=tf.float32)

    with tf.GradientTape() as tape:
        conv_outputs, backbone_out = conv_extractor(img_tensor, training=False)
        tape.watch(conv_outputs)
        x = backbone_out
        for head_layer in head_layers:
            x = head_layer(x, training=False)
        predictions = x
        class_channel = predictions[:, class_index]

    grads = tape.gradient(class_channel, conv_outputs)
    if grads is None:
        return np.zeros((conv_outputs.shape[1], conv_outputs.shape[2]), dtype=np.float32)

    pooled_grads = tf.reduce_mean(grads, axis=(0, 1, 2))
    conv_maps = conv_outputs[0]
    heatmap = tf.reduce_sum(conv_maps * pooled_grads, axis=-1)
    heatmap = tf.maximum(heatmap, 0.0)

    max_val = tf.reduce_max(heatmap)
    if max_val > 0:
        heatmap = heatmap / max_val

    return heatmap.numpy().astype(np.float32)


def save_gradcam_visualizations(
    original_rgb: np.ndarray,
    heatmap: np.ndarray,
    heatmap_output_path: Path | str,
    overlay_output_path: Path | str,
    alpha: float = 0.42,
    colormap: int = cv2.COLORMAP_JET,
) -> tuple[Path, Path]:
    """Resize Grad-CAM heatmap to original image dimensions and save heatmap + overlay."""
    orig_h, orig_w = original_rgb.shape[:2]

    heatmap_resized = cv2.resize(heatmap, (orig_w, orig_h), interpolation=cv2.INTER_CUBIC)
    heatmap_resized = np.clip(heatmap_resized, 0.0, 1.0)
    heatmap_uint8 = np.uint8(255 * heatmap_resized)

    heatmap_bgr = cv2.applyColorMap(heatmap_uint8, colormap)
    orig_bgr = cv2.cvtColor(original_rgb, cv2.COLOR_RGB2BGR)
    overlay_bgr = cv2.addWeighted(orig_bgr, 1.0 - alpha, heatmap_bgr, alpha, 0)

    heatmap_path = Path(heatmap_output_path)
    overlay_path = Path(overlay_output_path)
    heatmap_path.parent.mkdir(parents=True, exist_ok=True)
    overlay_path.parent.mkdir(parents=True, exist_ok=True)

    cv2.imwrite(str(heatmap_path), heatmap_bgr)
    cv2.imwrite(str(overlay_path), overlay_bgr)
    return heatmap_path, overlay_path


def summarize_gradcam_regions(
    heatmap: np.ndarray,
    predicted_class: str = "produce",
    freshness: str = "",
) -> str:
    """Summarize which spatial regions of the image drove the Grad-CAM activation."""
    if heatmap.size == 0 or float(np.max(heatmap)) <= 1e-6:
        return (
            "No strong localized convolutional gradients were detected for this sample; "
            "the prediction relies on weak global visual cues."
        )

    weights = np.clip(heatmap.astype(np.float32), 0.0, 1.0)
    strong_mask = weights >= 0.60
    strong_pct = float(np.mean(strong_mask) * 100.0)

    focus = weights if not np.any(strong_mask) else np.where(strong_mask, weights, 0.0)
    total_mass = float(np.sum(focus))
    y_indices, x_indices = np.indices(weights.shape)
    cy = float(np.sum(y_indices * focus) / total_mass) / max(weights.shape[0] - 1, 1)
    cx = float(np.sum(x_indices * focus) / total_mass) / max(weights.shape[1] - 1, 1)

    v_zone = "upper" if cy < 0.36 else ("lower" if cy > 0.64 else "middle")
    h_zone = "left" if cx < 0.36 else ("right" if cx > 0.64 else "center")
    if v_zone == "middle" and h_zone == "center":
        region_desc = "central surface area"
    elif v_zone == "middle":
        region_desc = f"middle-{h_zone} region"
    elif h_zone == "center":
        region_desc = f"{v_zone}-center region"
    else:
        region_desc = f"{v_zone}-{h_zone} region"

    if strong_pct < 12.0:
        spread_desc = "a focused hotspot"
    elif strong_pct < 35.0:
        spread_desc = "a moderate surface zone"
    else:
        spread_desc = "a broad surface area"

    cue = (
        "discoloration, bruising, or spoilage texture"
        if freshness.lower() == "rotten"
        else "surface color, skin texture, and intact structure"
    )
    return (
        f"Red and yellow regions highlight {spread_desc} (~{strong_pct:.1f}% of the frame) "
        f"concentrated in the {region_desc}, where {cue} most strongly influenced the "
        f"'{predicted_class}' classification."
    )


def generate_gradcam_for_image(
    model: Model,
    preprocessed_batch: np.ndarray,
    original_rgb: np.ndarray,
    class_index: int,
    file_prefix: str,
    output_dir: Path | str = Config.GENERATED_DIR,
    predicted_class: str = "produce",
    freshness: str = "",
) -> dict[str, Any]:
    """Compute Grad-CAM and write heatmap, overlay artifacts, and region summary."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    heatmap = compute_gradcam_heatmap(model, preprocessed_batch, class_index)
    heatmap_path = out_dir / f"{file_prefix}_heatmap.png"
    overlay_path = out_dir / f"{file_prefix}_overlay.png"
    save_gradcam_visualizations(original_rgb, heatmap, heatmap_path, overlay_path)
    explanation = summarize_gradcam_regions(
        heatmap, predicted_class=predicted_class, freshness=freshness
    )

    return {
        "heatmap_path": heatmap_path,
        "overlay_path": overlay_path,
        "explanation": explanation,
    }
