"""Real OpenCV-based external visual feature analysis for produce images."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import cv2
import numpy as np


_COLOR_PALETTE: Tuple[Tuple[str, Tuple[int, int, int]], ...] = (
    ("Red", (200, 40, 40)),
    ("Dark Red", (130, 25, 25)),
    ("Orange", (230, 130, 30)),
    ("Yellow", (235, 205, 45)),
    ("Green", (60, 155, 65)),
    ("Dark Green", (35, 95, 45)),
    ("Purple", (125, 55, 135)),
    ("Brown", (130, 85, 45)),
    ("Tan / Beige", (195, 165, 120)),
    ("Dark / Blackish", (40, 35, 35)),
    ("Light / Cream", (230, 225, 205)),
)


def _nearest_color_name(rgb: Tuple[int, int, int]) -> str:
    r, g, b = rgb
    best_name = "Unknown"
    best_dist = float("inf")
    for name, (pr, pg, pb) in _COLOR_PALETTE:
        dist = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


def analyze_visual_features(image_path: str | Path) -> Dict[str, str]:
    """Extract real external visual features from an image using OpenCV.

    Returns main/secondary colour, shape, surface condition, visible spots/bruises,
    and an external-only inspection disclaimer.
    """
    img_bgr = cv2.imread(str(image_path))
    if img_bgr is None:
        return {
            "main_color": "Unavailable",
            "secondary_color": "Unavailable",
            "shape": "Unavailable",
            "surface_condition": "Unavailable",
            "visible_defects": "Unavailable",
            "explanation": "Could not decode image for visual feature extraction.",
            "disclaimer": "External visual analysis only; internal freshness cannot be determined from external images alone.",
        }

    resized = cv2.resize(img_bgr, (224, 224), interpolation=cv2.INTER_AREA)
    img_rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
    img_hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

    # 1. Main & Secondary Colour (quantized RGB histogram on non-white/non-black background)
    pixels = img_rgb.reshape(-1, 3)
    brightness = pixels.mean(axis=1)
    fg_mask = (brightness > 20) & (brightness < 245)
    fg_pixels = pixels[fg_mask] if np.any(fg_mask) else pixels

    quantized = (fg_pixels // 32) * 32 + 16
    unique_colors, counts = np.unique(quantized, axis=0, return_counts=True)
    order = np.argsort(-counts)
    top1 = tuple(int(c) for c in unique_colors[order[0]])
    main_color = _nearest_color_name(top1)

    secondary_color = main_color
    for idx in order[1:]:
        cand = _nearest_color_name(tuple(int(c) for c in unique_colors[idx]))
        if cand != main_color:
            secondary_color = cand
            break

    # 2. Shape via largest foreground contour
    edges = cv2.Canny(gray, 50, 150)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    shape = "Round / Oval"
    if contours:
        largest = max(contours, key=cv2.contourArea)
        x, y, w, h = cv2.boundingRect(largest)
        if w > 0 and h > 0:
            aspect = max(w, h) / min(w, h)
            if aspect < 1.25:
                shape = "Round / Spherical"
            elif aspect < 1.8:
                shape = "Oval / Oblong"
            else:
                shape = "Elongated"

    # 3. External Surface Condition via Laplacian variance
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if lap_var < 120:
        surface_condition = "Smooth"
    elif lap_var < 350:
        surface_condition = "Slightly Textured"
    else:
        surface_condition = "Rough / Wrinkled"

    # 4. Visible spots, bruises, discoloration (dark/brownish low-value pixels in HSV)
    dark_mask = (img_hsv[:, :, 2] < 75) & (img_hsv[:, :, 1] > 35)
    defect_ratio = float(np.mean(dark_mask)) * 100.0
    if defect_ratio < 2.0:
        visible_defects = f"Minimal visible spots ({defect_ratio:.1f}% dark area)"
    elif defect_ratio < 10.0:
        visible_defects = f"Moderate spots / discoloration ({defect_ratio:.1f}% dark area)"
    else:
        visible_defects = f"Significant dark spots / bruising ({defect_ratio:.1f}% dark area)"

    explanation = (
        f"External surface appears {surface_condition.lower()} with {main_color.lower()} "
        f"primary colouring and {visible_defects.lower()}."
    )

    return {
        "main_color": main_color,
        "secondary_color": secondary_color,
        "shape": shape,
        "surface_condition": surface_condition,
        "visible_defects": visible_defects,
        "explanation": explanation,
        "disclaimer": "External visual analysis only; internal freshness cannot be determined from external images alone.",
    }
