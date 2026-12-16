"""Model evaluation, confusion matrix, classification report, and curve plotting."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
import tensorflow as tf

from config import Config
from model.dataset_utils import (
    DatasetNotFoundError,
    build_tf_dataset,
    collect_split_samples,
    load_class_names,
)


def plot_training_history(
    history_csv_path: Path | str = Config.TRAINING_HISTORY_PATH,
    output_path: Path | str = Config.EVALUATION_DIR / "training_curves.png",
) -> Path | None:
    """Plot training/validation accuracy and loss curves from CSVLogger output."""
    csv_path = Path(history_csv_path)
    if not csv_path.exists():
        return None

    df = pd.read_csv(csv_path)
    if df.empty:
        return None

    epochs = np.arange(1, len(df) + 1)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    # Accuracy plot
    if "accuracy" in df.columns:
        axes[0].plot(epochs, df["accuracy"], label="Train Accuracy", linewidth=2, color="#1B5E20")
    if "val_accuracy" in df.columns:
        axes[0].plot(epochs, df["val_accuracy"], label="Validation Accuracy", linewidth=2, color="#66BB6A")
    axes[0].set_title("Training and Validation Accuracy", fontsize=12, fontweight="bold")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Accuracy")
    axes[0].legend()
    axes[0].grid(alpha=0.25)

    # Loss plot
    if "loss" in df.columns:
        axes[1].plot(epochs, df["loss"], label="Train Loss", linewidth=2, color="#B71C1C")
    if "val_loss" in df.columns:
        axes[1].plot(epochs, df["val_loss"], label="Validation Loss", linewidth=2, color="#EF5350")
    axes[1].set_title("Training and Validation Loss", fontsize=12, fontweight="bold")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Loss")
    axes[1].legend()
    axes[1].grid(alpha=0.25)

    plt.tight_layout()
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
    return out_path


def plot_confusion_matrix(
    cm: np.ndarray,
    class_labels: list[str],
    output_path: Path | str = Config.EVALUATION_DIR / "confusion_matrix.png",
) -> Path:
    """Render and save a labeled confusion matrix heatmap."""
    fig_size = max(10, int(len(class_labels) * 0.6))
    fig, ax = plt.subplots(figsize=(fig_size, fig_size * 0.85))
    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="Greens",
        xticklabels=class_labels,
        yticklabels=class_labels,
        ax=ax,
        cbar=True,
    )
    ax.set_title("FreshVision AI — Test Set Confusion Matrix", fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Predicted Label", fontsize=11)
    ax.set_ylabel("True Label", fontsize=11)
    plt.xticks(rotation=45, ha="right", fontsize=8)
    plt.yticks(rotation=0, fontsize=8)
    plt.tight_layout()

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=180)
    plt.close(fig)
    return out_path


def evaluate_model(
    model_path: Path | str = Config.MODEL_PATH,
    dataset_dir: Path | str = Config.DATASET_DIR,
    class_names_path: Path | str = Config.CLASS_NAMES_PATH,
    evaluation_dir: Path | str = Config.EVALUATION_DIR,
    history_csv_path: Path | str = Config.TRAINING_HISTORY_PATH,
    batch_size: int = Config.BATCH_SIZE,
) -> dict[str, Any]:
    """Evaluate a trained model on the independent test split and save reports."""
    model_file = Path(model_path)
    if not model_file.exists():
        raise FileNotFoundError(
            f"Trained model not found at '{model_file}'. Run `python -m model.train` first."
        )

    class_metadata = load_class_names(class_names_path)
    class_labels = [c.display_name for c in class_metadata]

    splits, _ = collect_split_samples(dataset_dir=dataset_dir)
    test_paths, test_labels = splits["test"]
    test_ds = build_tf_dataset(test_paths, test_labels, batch_size=batch_size, shuffle=False)

    model = tf.keras.models.load_model(model_file)
    pred_probs = model.predict(test_ds, verbose=1)
    y_pred = np.argmax(pred_probs, axis=1)
    y_true = np.asarray(test_labels, dtype=np.int32)

    accuracy = float(accuracy_score(y_true, y_pred))
    precision_w, recall_w, f1_w, _ = precision_recall_fscore_support(
        y_true, y_pred, average="weighted", zero_division=0
    )
    precision_m, recall_m, f1_m, _ = precision_recall_fscore_support(
        y_true, y_pred, average="macro", zero_division=0
    )

    label_indices = list(range(len(class_labels)))
    report_dict = classification_report(
        y_true,
        y_pred,
        labels=label_indices,
        target_names=class_labels,
        output_dict=True,
        zero_division=0,
    )
    report_text = classification_report(
        y_true,
        y_pred,
        labels=label_indices,
        target_names=class_labels,
        digits=4,
        zero_division=0,
    )
    cm = confusion_matrix(y_true, y_pred, labels=label_indices)

    eval_dir = Path(evaluation_dir)
    eval_dir.mkdir(parents=True, exist_ok=True)

    cm_path = plot_confusion_matrix(cm, class_labels, eval_dir / "confusion_matrix.png")
    curves_path = plot_training_history(history_csv_path, eval_dir / "training_curves.png")

    (eval_dir / "classification_report.txt").write_text(report_text, encoding="utf-8")

    metrics_payload = {
        "num_test_samples": int(len(y_true)),
        "num_classes": len(class_labels),
        "test_accuracy": round(accuracy, 6),
        "weighted_precision": round(float(precision_w), 6),
        "weighted_recall": round(float(recall_w), 6),
        "weighted_f1_score": round(float(f1_w), 6),
        "macro_precision": round(float(precision_m), 6),
        "macro_recall": round(float(recall_m), 6),
        "macro_f1_score": round(float(f1_m), 6),
        "per_class_report": report_dict,
        "confusion_matrix": cm.tolist(),
        "artifacts": {
            "confusion_matrix_png": str(cm_path),
            "training_curves_png": str(curves_path) if curves_path else None,
            "classification_report_txt": str(eval_dir / "classification_report.txt"),
        },
    }
    (eval_dir / "evaluation_metrics.json").write_text(
        json.dumps(metrics_payload, indent=2),
        encoding="utf-8",
    )
    return metrics_payload


def main() -> None:
    """CLI entrypoint for evaluating the trained FreshVision AI model."""
    parser = argparse.ArgumentParser(description="Evaluate FreshVision AI EfficientNet-B0 model.")
    parser.add_argument("--dataset-dir", type=str, default=str(Config.DATASET_DIR))
    parser.add_argument("--model-path", type=str, default=str(Config.MODEL_PATH))
    parser.add_argument("--batch-size", type=int, default=Config.BATCH_SIZE)
    args = parser.parse_args()

    try:
        results = evaluate_model(
            model_path=args.model_path,
            dataset_dir=args.dataset_dir,
            batch_size=args.batch_size,
        )
    except (FileNotFoundError, DatasetNotFoundError) as exc:
        print(f"[ERROR] {exc}")
        raise SystemExit(1)

    print("Evaluation Complete")
    print(f"Test Samples       : {results['num_test_samples']}")
    print(f"Test Accuracy      : {results['test_accuracy'] * 100:.2f}%")
    print(f"Weighted Precision : {results['weighted_precision'] * 100:.2f}%")
    print(f"Weighted Recall    : {results['weighted_recall'] * 100:.2f}%")
    print(f"Weighted F1-Score  : {results['weighted_f1_score'] * 100:.2f}%")
    print(f"Saved outputs to   : {Config.EVALUATION_DIR}")


if __name__ == "__main__":
    main()
