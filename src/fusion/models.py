"""Modelo de fusion tardia para OE3 (PPI sec 8.3.1).

Arquitectura (config A1/A2/A3, con metadata):
    imagen -> MobileNetV3-small (include_preprocessing) -> GAP (576)
           -> Dense(128, relu)  [vector latente]
    metadata (n_meta dims) -> Input
    concat [128 + n_meta]
           -> Dense(64, relu) -> BatchNorm -> Dropout(0.3)
           -> Dense(32, relu) -> Dropout(0.2)
           -> Dense(1, sigmoid)

Config A0 (sin metadata): se usa build_mobilenet_v3_small de OE2 directamente
(baseline puro solo imagen). No tiene rama de metadata (corrige el bug del
scaffolding preliminar donde A0 tenia una rama dummy de 1 dim).

Coherente con ADR 0012: include_preprocessing=True + fine-tuning BN congeladas.
"""
from __future__ import annotations

from typing import Tuple

import tensorflow as tf  # type: ignore
from tensorflow.keras import layers, models  # type: ignore

from src.fusion.metadata import ABLATION_CONFIGS, metadata_dims
from src.training.models import build_mobilenet_v3_small

_DEFAULT_INPUT_SHAPE: Tuple[int, int, int] = (224, 224, 3)
_LATENT_DIM: int = 128


def build_fusion_model(
    config: str,
    input_shape: Tuple[int, int, int] = _DEFAULT_INPUT_SHAPE,
    latent_dim: int = _LATENT_DIM,
    weights: str = "imagenet",
    trainable_backbone: bool = True,
    freeze_batchnorm: bool = True,
) -> tf.keras.Model:
    """Construye el modelo de fusion tardia para una config de ablacion.

    Para A0 (sin metadata) devuelve un modelo solo-imagen (MobileNetV3 de OE2).
    Para A1/A2/A3 devuelve un modelo con dos inputs: imagen + metadata.

    Args:
        config: 'A0' / 'A1' / 'A2' / 'A3'.
        input_shape: shape de la imagen (espera [0,255]).
        latent_dim: dimension del vector latente de imagen (PPI: 128).
        weights: pesos del backbone.
        trainable_backbone, freeze_batchnorm: ver ADR 0012.

    Returns:
        - A0: Model(image) -> sigmoid
        - A1/A2/A3: Model([image, metadata]) -> sigmoid
    """
    if config not in ABLATION_CONFIGS:
        raise ValueError(f"Config invalida: {config}")

    n_meta = metadata_dims(config)

    # A0: baseline puro solo imagen (reusa OE2). Sin rama de metadata.
    if n_meta == 0:
        return build_mobilenet_v3_small(
            input_shape=input_shape,
            weights=weights,
            trainable_backbone=trainable_backbone,
            freeze_batchnorm=freeze_batchnorm,
        )

    # A1/A2/A3: fusion tardia.
    base = tf.keras.applications.MobileNetV3Small(
        input_shape=input_shape,
        include_top=False,
        weights=weights,
        include_preprocessing=True,  # ADR 0012
    )
    base.trainable = trainable_backbone
    if trainable_backbone and freeze_batchnorm:
        for layer in base.layers:
            if isinstance(layer, tf.keras.layers.BatchNormalization):
                layer.trainable = False

    # Rama imagen
    img_input = layers.Input(shape=input_shape, name="image")
    x_img = base(img_input)
    x_img = layers.GlobalAveragePooling2D(name="gap")(x_img)
    x_img = layers.Dense(latent_dim, activation="relu", name="latent")(x_img)  # 128

    # Rama metadata
    meta_input = layers.Input(shape=(n_meta,), name="metadata")

    # Fusion por concatenacion (PPI sec 8.3.1)
    fused = layers.Concatenate(name="fusion")([x_img, meta_input])  # 128 + n_meta
    x = layers.Dense(64, activation="relu", name="fc1")(fused)
    x = layers.BatchNormalization(name="fc1_bn")(x)
    x = layers.Dropout(0.3, name="fc1_drop")(x)
    x = layers.Dense(32, activation="relu", name="fc2")(x)
    x = layers.Dropout(0.2, name="fc2_drop")(x)
    out = layers.Dense(1, activation="sigmoid", name="anemia_prob")(x)

    return models.Model([img_input, meta_input], out, name=f"fusion_{config}")


def is_fusion_config(config: str) -> bool:
    """True si la config tiene rama de metadata (A1/A2/A3); False para A0."""
    return metadata_dims(config) > 0
