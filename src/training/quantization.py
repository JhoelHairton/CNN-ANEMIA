"""Cuantizacion PTQ a tres niveles (ADR 0007 + ADR Ruta B).

Niveles soportados:
    - FP32: sin optimizacion; reproducible del modelo Keras original.
    - FP16: target_spec.supported_types = [tf.float16].
    - INT8: representative_dataset + inference_input_type=tf.uint8.

INT4 NO se implementa aqui (ADR 0007). El soporte INT4 weight-only de
TFLite 2.15 es experimental y no produce realmente 4 bits con los flags
disponibles. Trabajo futuro via AI Edge Quantizer / LiteRT.

CRITICO sobre INT8 + uint8 input:
    El converter se configura con inference_input_type=tf.uint8 para que
    el modelo en Android reciba bytes 0-255 directamente, sin doble
    normalizacion. El runtime aplica internamente scale/zero_point.
    Esto debe alinearse con el preprocesamiento del lado Kotlin (ADR 0004,
    contrato de metadata + alineacion uint8).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Iterable, Optional

import tensorflow as tf  # type: ignore


class QuantLevel(str, Enum):
    """Niveles de cuantizacion soportados (ADR Ruta B)."""

    FP32 = "fp32"
    FP16 = "fp16"
    INT8 = "int8"


@dataclass(frozen=True)
class QuantizationResult:
    """Resultado de una conversion a TFLite."""

    level: QuantLevel
    output_path: Path
    size_bytes: int
    size_mb: float
    inference_input_type: str
    inference_output_type: str


def _converter_from_keras(model_path: Path | str | tf.keras.Model) -> tf.lite.TFLiteConverter:
    """Crea un TFLiteConverter desde un .h5 o un modelo Keras en memoria."""
    if isinstance(model_path, (str, Path)):
        keras_model = tf.keras.models.load_model(str(model_path))
    else:
        keras_model = model_path
    return tf.lite.TFLiteConverter.from_keras_model(keras_model)


def to_fp32(
    model_path: Path | str | tf.keras.Model,
    output_path: Path | str,
) -> QuantizationResult:
    """Convierte a TFLite FP32 (sin optimizaciones).

    Sirve como baseline para medir degradacion vs FP16 / INT8.
    """
    converter = _converter_from_keras(model_path)
    # Sin optimizaciones -> FP32 puro
    tflite_bytes = converter.convert()

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(tflite_bytes)
    return QuantizationResult(
        level=QuantLevel.FP32,
        output_path=out,
        size_bytes=len(tflite_bytes),
        size_mb=len(tflite_bytes) / (1024 * 1024),
        inference_input_type="float32",
        inference_output_type="float32",
    )


def to_fp16(
    model_path: Path | str | tf.keras.Model,
    output_path: Path | str,
) -> QuantizationResult:
    """Convierte a TFLite FP16 (half-precision)."""
    converter = _converter_from_keras(model_path)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.target_spec.supported_types = [tf.float16]
    tflite_bytes = converter.convert()

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(tflite_bytes)
    return QuantizationResult(
        level=QuantLevel.FP16,
        output_path=out,
        size_bytes=len(tflite_bytes),
        size_mb=len(tflite_bytes) / (1024 * 1024),
        inference_input_type="float32",
        inference_output_type="float32",
    )


def to_int8(
    model_path: Path | str | tf.keras.Model,
    output_path: Path | str,
    representative_dataset_fn: Callable[[], Iterable],
    uint8_io: bool = True,
) -> QuantizationResult:
    """Convierte a TFLite INT8 con representative_dataset.

    Args:
        model_path: modelo Keras o ruta al .h5.
        output_path: ruta de salida .tflite.
        representative_dataset_fn: callable que devuelve un generador
            yielding [tensor float32 (1, H, W, 3)] por muestra.
            Ver `src.training.data_pipeline.representative_dataset`.
        uint8_io: si True (default), inference_input/output_type = tf.uint8.
            Esto alinea con el contrato Kotlin (sin doble normalizacion).

    Returns:
        QuantizationResult.
    """
    converter = _converter_from_keras(model_path)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.representative_dataset = representative_dataset_fn
    converter.target_spec.supported_ops = [
        tf.lite.OpsSet.TFLITE_BUILTINS_INT8,
    ]
    if uint8_io:
        converter.inference_input_type = tf.uint8
        converter.inference_output_type = tf.uint8

    tflite_bytes = converter.convert()
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(tflite_bytes)
    return QuantizationResult(
        level=QuantLevel.INT8,
        output_path=out,
        size_bytes=len(tflite_bytes),
        size_mb=len(tflite_bytes) / (1024 * 1024),
        inference_input_type="uint8" if uint8_io else "float32",
        inference_output_type="uint8" if uint8_io else "float32",
    )


def quantize(
    model_path: Path | str | tf.keras.Model,
    level: QuantLevel | str,
    output_path: Path | str,
    representative_dataset_fn: Optional[Callable[[], Iterable]] = None,
) -> QuantizationResult:
    """Despachador unico por nivel de cuantizacion.

    Raises:
        ValueError: si INT8 sin representative_dataset_fn.
    """
    lvl = QuantLevel(level) if isinstance(level, str) else level
    if lvl == QuantLevel.FP32:
        return to_fp32(model_path, output_path)
    if lvl == QuantLevel.FP16:
        return to_fp16(model_path, output_path)
    if lvl == QuantLevel.INT8:
        if representative_dataset_fn is None:
            raise ValueError(
                "INT8 requiere representative_dataset_fn. "
                "Ver src.training.data_pipeline.representative_dataset."
            )
        return to_int8(model_path, output_path, representative_dataset_fn)
    raise ValueError(f"Nivel no soportado: {level}")
