"""Dataset inspection, automatic class mapping, preprocessing, and tf.data pipelines."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from sklearn.model_selection import train_test_split
import tensorflow as tf

from config import Config

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

FRESH_TOKENS = {"fresh", "healthy", "good", "ripe"}
ROTTEN_TOKENS = {"rotten", "spoiled", "bad", "rotting", "stale", "moldy", "damaged"}


class DatasetNotFoundError(FileNotFoundError):
    """Raised when the dataset directory is missing or contains no valid class folders."""


@dataclass(frozen=True)
class ClassMetadata:
    """Structured metadata for a single dataset class."""

    index: int
    raw_name: str
    display_name: str
    produce_type: str
    freshness: str


def parse_class_label(raw_name: str) -> tuple[str, str, str]:
    """Infer (produce_type, freshness, display_name) from any folder naming convention.

    Handles examples such as:
    - "Fresh Apple" / "Rotten Apple"
    - "fresh_bell_pepper" / "rotten_tomato"
    - "freshapples" / "rottenbanana"
    - "Apple__Healthy" / "Potato__Rotten"
    - "Bell Pepper - Fresh"
    """
    cleaned = re.sub(r"[_\-]+", " ", raw_name).strip()
    tokens = [tok for tok in re.split(r"\s+", cleaned) if tok]
    lowered = cleaned.lower()

    freshness = "Unknown"
    remaining_tokens: list[str] = []

    for tok in tokens:
        t_low = tok.lower()
        if t_low in FRESH_TOKENS:
            freshness = "Fresh"
        elif t_low in ROTTEN_TOKENS:
            freshness = "Rotten"
        else:
            remaining_tokens.append(tok)

    # Handle concatenated names like "freshapples" or "rottenoranges"
    if freshness == "Unknown":
        for prefix in sorted(FRESH_TOKENS, key=len, reverse=True):
            if lowered.startswith(prefix) and len(lowered) > len(prefix):
                freshness = "Fresh"
                remaining_tokens = [cleaned[len(prefix) :].strip()]
                break
        if freshness == "Unknown":
            for prefix in sorted(ROTTEN_TOKENS, key=len, reverse=True):
                if lowered.startswith(prefix) and len(lowered) > len(prefix):
                    freshness = "Rotten"
                    remaining_tokens = [cleaned[len(prefix) :].strip()]
                    break

    produce_raw = " ".join(remaining_tokens).strip() or cleaned
    produce_type = " ".join(word.capitalize() for word in produce_raw.split())

    if freshness in {"Fresh", "Rotten"}:
        display_name = f"{freshness} {produce_type}"
    else:
        display_name = produce_type

    return produce_type, freshness, display_name


def _list_images_in_dir(class_dir: Path) -> list[Path]:
    """Return sorted image file paths within a class directory."""
    if not class_dir.is_dir():
        return []
    return sorted(
        p for p in class_dir.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
    )


def _detect_split_dirs(dataset_dir: Path) -> dict[str, Path]:
    """Detect train/validation/test directories if dataset is split."""
    if not dataset_dir.exists():
        return {}

    subdirs = {p.name.lower(): p for p in dataset_dir.iterdir() if p.is_dir()}
    splits: dict[str, Path] = {}

    if "train" in subdirs:
        splits["train"] = subdirs["train"]
    if "validation" in subdirs:
        splits["validation"] = subdirs["validation"]
    elif "val" in subdirs:
        splits["validation"] = subdirs["val"]
    elif "valid" in subdirs:
        splits["validation"] = subdirs["valid"]
    if "test" in subdirs:
        splits["test"] = subdirs["test"]

    return splits


def inspect_dataset(dataset_dir: Path | str = Config.DATASET_DIR) -> dict[str, Any]:
    """Inspect the dataset directory, detect layout, and summarize classes and counts."""
    root = Path(dataset_dir)
    if not root.exists():
        raise DatasetNotFoundError(
            f"Dataset directory not found at '{root}'.\n"
            "Expected either:\n"
            "  1) Split layout: dataset/train/<class_name>/*, dataset/validation/<class_name>/*, dataset/test/<class_name>/*\n"
            "  2) Class-folder layout: dataset/<class_name>/* (auto-split into train/validation/test)"
        )

    split_dirs = _detect_split_dirs(root)
    records: dict[str, dict[str, list[Path]]] = {}

    if "train" in split_dirs:
        layout = "split_folders"
        for split_name, split_path in split_dirs.items():
            class_dirs = sorted(p for p in split_path.iterdir() if p.is_dir())
            for cdir in class_dirs:
                imgs = _list_images_in_dir(cdir)
                if imgs:
                    records.setdefault(cdir.name, {})[split_name] = imgs
    else:
        layout = "class_folders"
        class_dirs = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
        for cdir in class_dirs:
            imgs = _list_images_in_dir(cdir)
            if imgs:
                records.setdefault(cdir.name, {})["all"] = imgs

    if not records:
        raise DatasetNotFoundError(
            f"No class folders containing images were found in '{root}'.\n"
            f"Supported image extensions: {', '.join(sorted(IMAGE_EXTENSIONS))}.\n"
            "Place class subdirectories (e.g., 'Fresh Apple', 'Rotten Apple', ...) under "
            f"'{root}' or inside '{root / 'train'}', '{root / 'validation'}', '{root / 'test'}'."
        )

    sorted_raw_names = sorted(records.keys(), key=lambda s: s.lower())
    classes: list[dict[str, Any]] = []
    total_images = 0

    for idx, raw_name in enumerate(sorted_raw_names):
        produce_type, freshness, display_name = parse_class_label(raw_name)
        split_counts = {k: len(v) for k, v in records[raw_name].items()}
        class_total = sum(split_counts.values())
        total_images += class_total
        classes.append(
            {
                "index": idx,
                "raw_name": raw_name,
                "display_name": display_name,
                "produce_type": produce_type,
                "freshness": freshness,
                "counts": split_counts,
                "total": class_total,
            }
        )

    return {
        "dataset_dir": str(root),
        "layout": layout,
        "num_classes": len(classes),
        "total_images": total_images,
        "available_splits": list(split_dirs.keys()) if split_dirs else ["all"],
        "classes": classes,
    }


def collect_split_samples(
    dataset_dir: Path | str = Config.DATASET_DIR,
    val_split: float = Config.VALIDATION_SPLIT,
    test_split: float = Config.TEST_SPLIT,
    seed: int = Config.RANDOM_SEED,
) -> tuple[dict[str, tuple[list[str], list[int]]], list[ClassMetadata]]:
    """Collect (file_paths, labels) for train, validation, and test splits."""
    root = Path(dataset_dir)
    summary = inspect_dataset(root)
    class_metadata = [
        ClassMetadata(
            index=item["index"],
            raw_name=item["raw_name"],
            display_name=item["display_name"],
            produce_type=item["produce_type"],
            freshness=item["freshness"],
        )
        for item in summary["classes"]
    ]
    raw_to_idx = {c.raw_name: c.index for c in class_metadata}

    split_dirs = _detect_split_dirs(root)
    splits: dict[str, tuple[list[str], list[int]]] = {}

    if "train" in split_dirs:
        def gather(split_path: Path) -> tuple[list[str], list[int]]:
            paths, labels = [], []
            for raw_name, idx in raw_to_idx.items():
                for img_path in _list_images_in_dir(split_path / raw_name):
                    paths.append(str(img_path))
                    labels.append(idx)
            return paths, labels

        train_paths, train_labels = gather(split_dirs["train"])

        if "validation" in split_dirs:
            val_paths, val_labels = gather(split_dirs["validation"])
        else:
            train_paths, val_paths, train_labels, val_labels = train_test_split(
                train_paths,
                train_labels,
                test_size=val_split,
                random_state=seed,
                stratify=train_labels,
            )

        if "test" in split_dirs:
            test_paths, test_labels = gather(split_dirs["test"])
        else:
            # Split validation in half if no dedicated test directory exists
            val_paths, test_paths, val_labels, test_labels = train_test_split(
                val_paths,
                val_labels,
                test_size=0.5,
                random_state=seed,
                stratify=val_labels,
            )

        splits["train"] = (train_paths, train_labels)
        splits["validation"] = (val_paths, val_labels)
        splits["test"] = (test_paths, test_labels)
    else:
        all_paths: list[str] = []
        all_labels: list[int] = []
        for raw_name, idx in raw_to_idx.items():
            for img_path in _list_images_in_dir(root / raw_name):
                all_paths.append(str(img_path))
                all_labels.append(idx)

        holdout_ratio = val_split + test_split
        train_paths, temp_paths, train_labels, temp_labels = train_test_split(
            all_paths,
            all_labels,
            test_size=holdout_ratio,
            random_state=seed,
            stratify=all_labels,
        )
        relative_test = test_split / holdout_ratio
        val_paths, test_paths, val_labels, test_labels = train_test_split(
            temp_paths,
            temp_labels,
            test_size=relative_test,
            random_state=seed,
            stratify=temp_labels,
        )
        splits["train"] = (train_paths, train_labels)
        splits["validation"] = (val_paths, val_labels)
        splits["test"] = (test_paths, test_labels)

    return splits, class_metadata


def save_class_names(
    class_metadata: list[ClassMetadata],
    output_path: Path | str = Config.CLASS_NAMES_PATH,
) -> Path:
    """Persist class index-to-metadata mapping as JSON."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "num_classes": len(class_metadata),
        "classes": [
            {
                "index": c.index,
                "raw_name": c.raw_name,
                "display_name": c.display_name,
                "produce_type": c.produce_type,
                "freshness": c.freshness,
            }
            for c in class_metadata
        ],
    }
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out


def load_class_names(
    class_names_path: Path | str = Config.CLASS_NAMES_PATH,
) -> list[ClassMetadata]:
    """Load saved class metadata list ordered by class index."""
    path = Path(class_names_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Class mapping file not found at '{path}'. Train the model first to generate class_names.json."
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        ClassMetadata(
            index=item["index"],
            raw_name=item["raw_name"],
            display_name=item["display_name"],
            produce_type=item["produce_type"],
            freshness=item["freshness"],
        )
        for item in sorted(data["classes"], key=lambda x: x["index"])
    ]


def preprocess_pil_image(
    pil_image: Image.Image,
    target_size: tuple[int, int] = Config.IMG_SIZE,
) -> tuple[np.ndarray, np.ndarray]:
    """Convert PIL image to RGB, resize to 224x224, and apply EfficientNet preprocessing.

    Returns:
        model_batch: float32 array of shape (1, H, W, 3) ready for EfficientNet-B0.
        rgb_resized: uint8 array of shape (H, W, 3) for visualization/Grad-CAM overlay.
    """
    rgb_img = pil_image.convert("RGB")
    resized_img = rgb_img.resize((target_size[1], target_size[0]), Image.Resampling.BILINEAR)
    rgb_uint8 = np.asarray(resized_img, dtype=np.uint8)
    float_batch = np.expand_dims(rgb_uint8.astype(np.float32), axis=0)
    preprocessed = tf.keras.applications.efficientnet.preprocess_input(float_batch)
    return preprocessed, rgb_uint8


def build_tf_dataset(
    file_paths: list[str],
    labels: list[int],
    batch_size: int = Config.BATCH_SIZE,
    img_size: tuple[int, int] = Config.IMG_SIZE,
    shuffle: bool = False,
    seed: int = Config.RANDOM_SEED,
) -> tf.data.Dataset:
    """Create a tf.data.Dataset yielding (preprocessed_image, label) batches."""
    ds = tf.data.Dataset.from_tensor_slices((file_paths, labels))
    if shuffle:
        ds = ds.shuffle(buffer_size=max(len(file_paths), 1), seed=seed, reshuffle_each_iteration=True)

    def _load_and_preprocess(path: tf.Tensor, label: tf.Tensor) -> tuple[tf.Tensor, tf.Tensor]:
        raw = tf.io.read_file(path)
        image = tf.io.decode_image(raw, channels=3, expand_animations=False)
        image.set_shape([None, None, 3])
        image = tf.image.resize(image, img_size, method=tf.image.ResizeMethod.BILINEAR)
        image = tf.cast(image, tf.float32)
        image = tf.keras.applications.efficientnet.preprocess_input(image)
        return image, tf.cast(label, tf.int32)

    ds = ds.map(_load_and_preprocess, num_parallel_calls=tf.data.AUTOTUNE)
    ds = ds.batch(batch_size)
    ds = ds.prefetch(tf.data.AUTOTUNE)
    return ds


def main() -> None:
    """CLI entrypoint to inspect the dataset and verify class mapping."""
    parser = argparse.ArgumentParser(description="Inspect FreshVision AI dataset structure.")
    parser.add_argument("--dataset-dir", type=str, default=str(Config.DATASET_DIR))
    parser.add_argument("--inspect", action="store_true", help="Print dataset summary.")
    args = parser.parse_args()

    try:
        summary = inspect_dataset(args.dataset_dir)
    except DatasetNotFoundError as exc:
        print(f"[ERROR] {exc}")
        raise SystemExit(1)

    print(f"Dataset Directory : {summary['dataset_dir']}")
    print(f"Detected Layout   : {summary['layout']}")
    print(f"Total Classes     : {summary['num_classes']}")
    print(f"Total Images      : {summary['total_images']}")
    print("-" * 72)
    for cls in summary["classes"]:
        print(
            f"[{cls['index']:02d}] {cls['raw_name']:<24} -> "
            f"{cls['display_name']:<22} (Produce={cls['produce_type']}, "
            f"Freshness={cls['freshness']}, Count={cls['total']})"
        )


if __name__ == "__main__":
    main()
