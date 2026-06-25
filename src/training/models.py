"""Factory de las 3 arquitecturas para OE2.

Decisiones de Ruta B:
    1. MobileNetV3-small con include_preprocessing=False
       - Evita doble normalizacion (bug detectado en auditoria).
       - El pipeline OE1 ya entrega imagenes en [0, 255] uint8 / float32.
    2. EfficientNet-Lite0 via TensorFlow Hub
       - tf.keras.applications.EfficientNetB0 NO es Lite0 (tiene SE blocks + swish).
       - Lite0 elimina SE + reemplaza swish por ReLU6 -> TFLite-friendly.
       - URL: https://tfhub.dev/tensorflow/efficientnet/lite0/feature-vector/2
    3. CNN baseline desde cero como control para comparar contra transfer learning.

Todas las arquitecturas devuelven:
    - Output: Dense(1, activation='sigmoid') para clasificacion binaria.
    - Input shape: (224, 224, 3).
    - Compatibles con cuantizacion PTQ INT8 (ADR Ruta B).
"""
from __future__ import annotations

from enum import Enum
from typing import Optional, Tuple

import tensorflow as tf  # type: ignore
from tensorflow.keras import layers, models  # type: ignore


class Architecture(str, Enum):
    """Arquitecturas soportadas en OE2.

    ADR 0013: EfficientNet-Lite0 (TF-Hub TF1) no soporta fine-tuning
    (trainable=True). Se reemplaza por EfficientNetV2B0 (keras.applications,
    TF2 nativo, fine-tuneable, cuantizable a INT8).
    """

    MOBILENET_V3_SMALL = "mobilenet_v3_small"
    EFFICIENTNET_V2B0 = "efficientnet_v2b0"
    BASELINE_CNN = "baseline_cnn"


_DEFAULT_INPUT_SHAPE: Tuple[int, int, int] = (224, 224, 3)
_DEFAULT_DROPOUT: float = 0.3


def build_mobilenet_v3_small(
    input_shape: Tuple[int, int, int] = _DEFAULT_INPUT_SHAPE,
    dropout_rate: float = _DEFAULT_DROPOUT,
    weights: Optional[str] = "imagenet",
    trainable_backbone: bool = True,
    freeze_batchnorm: bool = True,
) -> tf.keras.Model:
    """MobileNetV3-small con preprocessing interno (ADR 0012).

    Decision (ADR 0012, corrige ADR Ruta B preliminar):
        - include_preprocessing=True: el modelo normaliza [0,255] -> [-1,1]
          internamente con la formula correcta de MobileNetV3. El pipeline
          entrega imagenes en [0,255], evitando doble normalizacion y el bug
          de rango incorrecto.
        - trainable_backbone=False por defecto (feature extraction): con 474
          imagenes, descongelar el backbone desestabiliza las BatchNorm y
          colapsa el val_auc. Feature extraction usa las moving stats de
          ImageNet (estables) y es la practica estandar con datasets pequenos.

    Args:
        input_shape: shape del input (default 224 x 224 x 3), valores [0,255].
        dropout_rate: dropout antes de la capa Dense final.
        weights: 'imagenet' o None.
        trainable_backbone: False = feature extraction (recomendado);
            True = fine-tuning completo (requiere lr bajo y mas datos).

    Returns:
        Modelo Keras con output sigmoid(1). Espera input en [0, 255].
    """
    base = tf.keras.applications.MobileNetV3Small(
        input_shape=input_shape,
        include_top=False,
        weights=weights,
        include_preprocessing=True,  # ADR 0012: normaliza internamente [0,255]->[-1,1]
    )
    base.trainable = trainable_backbone

    # ADR 0012 (fine-tuning estable): descongelar conv pero CONGELAR las BatchNorm.
    # Permite que las convoluciones se adapten a la conjuntiva mientras las BN usan
    # las moving stats de ImageNet (estables con datasets pequenos). Es la practica
    # documentada en la guia de transfer learning de Keras para datasets chicos.
    if trainable_backbone and freeze_batchnorm:
        for layer in base.layers:
            if isinstance(layer, tf.keras.layers.BatchNormalization):
                layer.trainable = False

    inputs = layers.Input(shape=input_shape, name="image")
    # Keras maneja el flag training automaticamente. No hardcodear.
    x = base(inputs)
    x = layers.GlobalAveragePooling2D(name="gap")(x)
    x = layers.Dropout(dropout_rate, name="dropout")(x)
    outputs = layers.Dense(1, activation="sigmoid", name="anemia_prob")(x)

    return models.Model(inputs, outputs, name="mobilenet_v3_small")


def build_efficientnet_v2b0(
    input_shape: Tuple[int, int, int] = _DEFAULT_INPUT_SHAPE,
    dropout_rate: float = _DEFAULT_DROPOUT,
    weights: Optional[str] = "imagenet",
    trainable_backbone: bool = True,
    freeze_batchnorm: bool = True,
) -> tf.keras.Model:
    """EfficientNetV2B0 de keras.applications (ADR 0013).

    Reemplaza a EfficientNet-Lite0 de TF-Hub, que esta en formato TF1 y no
    soporta trainable=True (fine-tuning). EfficientNetV2B0 es TF2 nativo,
    fine-tuneable, eficiente para edge y cuantizable a INT8.

    Igual que MobileNetV3 (ADR 0012):
        - include_preprocessing=True: normaliza [0,255] internamente.
        - fine-tuning con BatchNorm congeladas (estable con datasets pequenos).

    Args:
        input_shape: shape del input, valores [0,255].
        dropout_rate: dropout antes de la Dense final.
        weights: 'imagenet' o None.
        trainable_backbone: True = fine-tuning (default); False = feature extraction.
        freeze_batchnorm: si True, congela BN del backbone durante fine-tuning.

    Returns:
        Modelo Keras con output sigmoid(1). Espera input en [0, 255].
    """
    base = tf.keras.applications.EfficientNetV2B0(
        input_shape=input_shape,
        include_top=False,
        weights=weights,
        include_preprocessing=True,  # ADR 0012/0013: normaliza [0,255] interno
        pooling="avg",
    )
    base.trainable = trainable_backbone
    if trainable_backbone and freeze_batchnorm:
        for layer in base.layers:
            if isinstance(layer, tf.keras.layers.BatchNormalization):
                layer.trainable = False

    inputs = layers.Input(shape=input_shape, name="image")
    x = base(inputs)
    x = layers.Dropout(dropout_rate, name="dropout")(x)
    outputs = layers.Dense(1, activation="sigmoid", name="anemia_prob")(x)
    return models.Model(inputs, outputs, name="efficientnet_v2b0")


def build_baseline_cnn(
    input_shape: Tuple[int, int, int] = _DEFAULT_INPUT_SHAPE,
    dropout_rate: float = _DEFAULT_DROPOUT,
) -> tf.keras.Model:
    """CNN baseline desde cero (control).

    3 bloques Conv-BN-ReLU-MaxPool + GAP + Dense.
    No usa transfer learning; sirve como piso de comparacion.

    Args:
        input_shape: shape del input.
        dropout_rate: dropout antes de la Dense final.

    Returns:
        Modelo Keras con output sigmoid(1).
    """
    inputs = layers.Input(shape=input_shape, name="image")
    # Normalizacion interna [0,255] -> [0,1] (coherente con ADR 0012:
    # el pipeline entrega [0,255], cada modelo normaliza internamente).
    x = layers.Rescaling(1.0 / 255.0, name="rescaling")(inputs)

    for filters in (32, 64, 128):
        x = layers.Conv2D(filters, 3, padding="same", use_bias=False)(x)
        x = layers.BatchNormalization()(x)
        x = layers.ReLU()(x)
        x = layers.MaxPooling2D(pool_size=2)(x)

    x = layers.GlobalAveragePooling2D(name="gap")(x)
    x = layers.Dropout(dropout_rate, name="dropout")(x)
    outputs = layers.Dense(1, activation="sigmoid", name="anemia_prob")(x)

    return models.Model(inputs, outputs, name="baseline_cnn")


def build_model(arch: Architecture | str, **kwargs) -> tf.keras.Model:
    """Despachador unificado por Architecture.

    Args:
        arch: instancia o string del Architecture deseado.
        **kwargs: argumentos especificos del builder.

    Returns:
        Modelo Keras.

    Raises:
        ValueError: si arch no es soportada.
    """
    a = Architecture(arch) if isinstance(arch, str) else arch
    if a == Architecture.MOBILENET_V3_SMALL:
        return build_mobilenet_v3_small(**kwargs)
    if a == Architecture.EFFICIENTNET_V2B0:
        return build_efficientnet_v2b0(**kwargs)
    if a == Architecture.BASELINE_CNN:
        return build_baseline_cnn(**kwargs)
    raise ValueError(f"Arquitectura no soportada: {arch}")


def count_parameters(model: tf.keras.Model) -> dict:
    """Devuelve numero de parametros totales, entrenables y no entrenables."""
    total = model.count_params()
    trainable = sum(
        int(tf.size(w)) for w in model.trainable_weights  # type: ignore
    )
    return {
        "total": int(total),
        "trainable": int(trainable),
        "non_trainable": int(total - trainable),
    }
