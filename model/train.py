"""Two-stage transfer learning and fine-tuning pipeline for FreshVision AI."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from sklearn.utils.class_weight import compute_class_weight
import tensorflow as tf

from config import Config
from model.dataset_utils import (
    DatasetNotFoundError,
    build_tf_dataset,
    collect_split_samples,
    save_class_names,
)
from model.evaluate import evaluate_model
from model.model_architecture import build_efficientnet_b0_model, configure_fine_tuning


def _compute_balanced_class_weights(labels: list[int], num_classes: int) -> dict[int, float]:
    """Compute balanced class weights to mitigate dataset class imbalance."""
    unique_classes = np.arange(num_classes)
    weights = compute_class_weight(
        class_weight="balanced",
        classes=unique_classes,
        y=np.asarray(labels),
    )
    return {int(cls_id): float(w) for cls_id, w in zip(unique_classes, weights)}


def train_model(
    dataset_dir: Path | str = Config.DATASET_DIR,
    model_output_path: Path | str = Config.MODEL_PATH,
    class_names_path: Path | str = Config.CLASS_NAMES_PATH,
    history_csv_path: Path | str = Config.TRAINING_HISTORY_PATH,
    stage1_epochs: int = Config.STAGE1_EPOCHS,
    stage2_epochs: int = Config.STAGE2_EPOCHS,
    stage1_lr: float = Config.STAGE1_LR,
    stage2_lr: float = Config.STAGE2_LR,
    unfreeze_layers: int = Config.UNFREEZE_TOP_LAYERS,
    batch_size: int = Config.BATCH_SIZE,
    seed: int = Config.RANDOM_SEED,
    run_evaluation: bool = True,
) -> dict:
    """Execute Stage 1 transfer learning + Stage 2 fine-tuning and save best artifacts."""
    Config.ensure_directories()
    tf.keras.utils.set_random_seed(seed)

    splits, class_metadata = collect_split_samples(dataset_dir=dataset_dir, seed=seed)
    save_class_names(class_metadata, class_names_path)

    train_paths, train_labels = splits["train"]
    val_paths, val_labels = splits["validation"]
    num_classes = len(class_metadata)

    print(f"Discovered {num_classes} classes.")
    print(
        f"Split sizes -> Train: {len(train_paths)}, "
        f"Validation: {len(val_paths)}, Test: {len(splits['test'][0])}"
    )

    train_ds = build_tf_dataset(
        train_paths, train_labels, batch_size=batch_size, shuffle=True, seed=seed
    )
    val_ds = build_tf_dataset(
        val_paths, val_labels, batch_size=batch_size, shuffle=False, seed=seed
    )

    class_weight = _compute_balanced_class_weights(train_labels, num_classes)
    model_out = Path(model_output_path)
    history_csv = Path(history_csv_path)
    if history_csv.exists():
        history_csv.unlink()

    # Stage 1: Transfer Learning (Frozen EfficientNet-B0 backbone)
    model, _ = build_efficientnet_b0_model(
        num_classes=num_classes,
        use_augmentation=True,
        weights="imagenet",
        seed=seed,
    )
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=stage1_lr),
        loss=tf.keras.losses.SparseCategoricalCrossentropy(),
        metrics=["accuracy"],
    )

    stage1_callbacks = [
        tf.keras.callbacks.ModelCheckpoint(
            filepath=str(model_out),
            monitor="val_accuracy",
            mode="max",
            save_best_only=True,
            verbose=1,
        ),
        tf.keras.callbacks.EarlyStopping(
            monitor="val_loss",
            patience=5,
            restore_best_weights=True,
            verbose=1,
        ),
        tf.keras.callbacks.ReduceLROnPlateau(
            monitor="val_loss",
            factor=0.3,
            patience=2,
            min_lr=1e-6,
            verbose=1,
        ),
        tf.keras.callbacks.CSVLogger(str(history_csv), append=False),
    ]

    print("\n--- Stage 1: Transfer Learning (Frozen Backbone) ---")
    history_stage1 = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=stage1_epochs,
        class_weight=class_weight,
        callbacks=stage1_callbacks,
        verbose=1,
    )

    # Stage 2: Fine-Tuning (Unfreeze top convolutional layers, keep BN frozen)
    if stage2_epochs > 0:
        print("\n--- Stage 2: Fine-Tuning Top EfficientNet-B0 Layers ---")
        model = configure_fine_tuning(model, unfreeze_top_layers=unfreeze_layers)
        model.compile(
            optimizer=tf.keras.optimizers.Adam(learning_rate=stage2_lr),
            loss=tf.keras.losses.SparseCategoricalCrossentropy(),
            metrics=["accuracy"],
        )

        stage2_callbacks = [
            tf.keras.callbacks.ModelCheckpoint(
                filepath=str(model_out),
                monitor="val_accuracy",
                mode="max",
                save_best_only=True,
                verbose=1,
            ),
            tf.keras.callbacks.EarlyStopping(
                monitor="val_loss",
                patience=5,
                restore_best_weights=True,
                verbose=1,
            ),
            tf.keras.callbacks.ReduceLROnPlateau(
                monitor="val_loss",
                factor=0.3,
                patience=2,
                min_lr=1e-7,
                verbose=1,
            ),
            tf.keras.callbacks.CSVLogger(str(history_csv), append=True),
        ]

        initial_epoch = len(history_stage1.history.get("loss", []))
        model.fit(
            train_ds,
            validation_data=val_ds,
            epochs=initial_epoch + stage2_epochs,
            initial_epoch=initial_epoch,
            class_weight=class_weight,
            callbacks=stage2_callbacks,
            verbose=1,
        )

    # Ensure best_model.keras exists even if val_accuracy did not improve after epoch 1
    if not model_out.exists():
        model.save(model_out)

    eval_results = None
    if run_evaluation:
        eval_results = evaluate_model(
            model_path=model_out,
            dataset_dir=dataset_dir,
            class_names_path=class_names_path,
            history_csv_path=history_csv,
            batch_size=batch_size,
        )

    return {
        "model_path": str(model_out),
        "class_names_path": str(class_names_path),
        "history_csv_path": str(history_csv),
        "evaluation": eval_results,
    }


def main() -> None:
    """CLI entrypoint for training FreshVision AI."""
    parser = argparse.ArgumentParser(description="Train FreshVision AI EfficientNet-B0 model.")
    parser.add_argument("--dataset-dir", type=str, default=str(Config.DATASET_DIR))
    parser.add_argument("--stage1-epochs", type=int, default=Config.STAGE1_EPOCHS)
    parser.add_argument("--stage2-epochs", type=int, default=Config.STAGE2_EPOCHS)
    parser.add_argument("--batch-size", type=int, default=Config.BATCH_SIZE)
    parser.add_argument("--skip-eval", action="store_true")
    args = parser.parse_args()

    try:
        summary = train_model(
            dataset_dir=args.dataset_dir,
            stage1_epochs=args.stage1_epochs,
            stage2_epochs=args.stage2_epochs,
            batch_size=args.batch_size,
            run_evaluation=not args.skip_eval,
        )
    except DatasetNotFoundError as exc:
        print(f"[ERROR] {exc}")
        raise SystemExit(1)

    print(f"\nTraining finished. Best model saved to: {summary['model_path']}")
    if summary.get("evaluation"):
        print(f"Measured Test Accuracy: {summary['evaluation']['test_accuracy'] * 100:.2f}%")


if __name__ == "__main__":
    main()
