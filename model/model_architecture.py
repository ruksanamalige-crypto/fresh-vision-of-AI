"""EfficientNet-B0 architecture, data augmentation, and fine-tuning helpers."""

from __future__ import annotations

import tensorflow as tf
from tensorflow.keras import Model, layers

from config import Config


def build_augmentation_layer(seed: int = Config.RANDOM_SEED) -> tf.keras.Sequential:
    """Build subtle, spoilage-preserving data augmentation pipeline.

    Avoids aggressive hue shifts or extreme distortions that could alter
    natural Fresh vs. Rotten visual cues.
    """
    return tf.keras.Sequential(
        [
            layers.RandomFlip("horizontal", seed=seed),
            layers.RandomRotation(factor=0.08, seed=seed),
            layers.RandomZoom(height_factor=0.10, width_factor=0.10, seed=seed),
            layers.RandomTranslation(height_factor=0.08, width_factor=0.08, seed=seed),
            layers.RandomBrightness(factor=0.10, seed=seed),
            layers.RandomContrast(factor=0.10, seed=seed),
        ],
        name="produce_augmentation",
    )


def build_efficientnet_b0_model(
    num_classes: int = 20,
    input_shape: tuple[int, int, int] = (Config.IMG_HEIGHT, Config.IMG_WIDTH, Config.IMG_CHANNELS),
    dropout_rate: float = Config.DROPOUT_RATE,
    use_augmentation: bool = True,
    weights: str | None = "imagenet",
    seed: int = Config.RANDOM_SEED,
) -> tuple[Model, Model]:
    """Construct EfficientNet-B0 classification model and return (model, backbone).

    Architecture:
        Input (224x224x3)
        -> [Optional Augmentation during training]
        -> EfficientNet-B0 Backbone (include_top=False)
        -> GlobalAveragePooling2D
        -> BatchNormalization
        -> Dropout
        -> Dense(256, activation="relu")
        -> Dropout
        -> Dense(num_classes, activation="softmax")
    """
    inputs = layers.Input(shape=input_shape, name="input_image")
    x = inputs

    if use_augmentation:
        aug_layer = build_augmentation_layer(seed=seed)
        x = aug_layer(x)

    backbone = tf.keras.applications.EfficientNetB0(
        include_top=False,
        weights=weights,
        input_shape=input_shape,
        name="efficientnetb0",
    )
    backbone.trainable = False  # Stage 1: freeze backbone for transfer learning

    x = backbone(x, training=False)
    x = layers.GlobalAveragePooling2D(name="global_avg_pool")(x)
    x = layers.BatchNormalization(name="head_batch_norm")(x)
    x = layers.Dropout(dropout_rate, seed=seed, name="head_dropout_1")(x)
    x = layers.Dense(256, activation="relu", name="head_dense")(x)
    x = layers.Dropout(dropout_rate * 0.5, seed=seed, name="head_dropout_2")(x)
    outputs = layers.Dense(num_classes, activation="softmax", name="predictions")(x)

    model = Model(inputs=inputs, outputs=outputs, name="FreshVision_EfficientNetB0")
    return model, backbone


def configure_fine_tuning(
    model: Model,
    unfreeze_top_layers: int = Config.UNFREEZE_TOP_LAYERS,
) -> Model:
    """Unfreeze upper EfficientNet-B0 layers while keeping BatchNormalization frozen."""
    backbone = model.get_layer("efficientnetb0")
    backbone.trainable = True

    total_layers = len(backbone.layers)
    freeze_until = max(0, total_layers - unfreeze_top_layers)

    for idx, layer in enumerate(backbone.layers):
        if idx < freeze_until or isinstance(layer, layers.BatchNormalization):
            layer.trainable = False
        else:
            layer.trainable = True

    return model
