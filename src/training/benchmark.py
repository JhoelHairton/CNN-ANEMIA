"""Benchmark de modelos cuantizados para OE2 (tabla 3 x 3 = 9 configuraciones).

Metricas reportadas por modelo .tflite:
    - accuracy, F1, AUC sobre test set
    - latencia inferencia (warm-up + 50 inferencias)
    - tamano del .tflite en MB
    - confusion matrix

Notas:
    - El benchmarking de RAM nativa real ocurre en Android (OE5 + OE8).
      Aqui solo medimos latencia y accuracy del modelo Python.
    - Para INT8 con uint8 IO, el input se pasa como uint8 directamente.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import tensorflow as tf  # type: ignore
from sklearn.metrics import (  # type: ignore
    confusion_matrix,
    f1_score,
    roc_auc_score,
)


@dataclass
class TFLiteMetrics:
    """Metricas evaluadas sobre un modelo .tflite."""

    model_name: str
    quant_level: str
    size_mb: float
    accuracy: float
    f1: float
    auc: float
    latency_ms_mean: float
    latency_ms_std: float
    latency_ms_p95: float
    confusion: Dict[str, int] = field(default_factory=dict)


class TFLiteRunner:
    """Wrapper sobre tf.lite.Interpreter con manejo de quantization params."""

    def __init__(self, tflite_path: Path | str) -> None:
        self.path = Path(tflite_path)
        self.interpreter = tf.lite.Interpreter(model_path=str(self.path))
        self.interpreter.allocate_tensors()
        self._input_details = self.interpreter.get_input_details()
        self._output_details = self.interpreter.get_output_details()

    @property
    def input_dtype(self) -> np.dtype:
        return self._input_details[0]["dtype"]

    @property
    def output_dtype(self) -> np.dtype:
        return self._output_details[0]["dtype"]

    @property
    def input_shape(self) -> Tuple[int, ...]:
        return tuple(self._input_details[0]["shape"])

    def _prepare_input(self, image: np.ndarray) -> np.ndarray:
        """Adapta la imagen al dtype esperado por el modelo.

        ADR 0012: los modelos normalizan internamente (MobileNetV3
        include_preprocessing, baseline con Rescaling). Por tanto el input
        se pasa SIEMPRE en rango [0, 255]; el modelo lo normaliza.

        Asume image_input en uint8 [0,255] (H,W,3).
        """
        target_dtype = self.input_dtype
        if target_dtype == np.uint8:
            # Modelo INT8 con uint8 IO: pasar [0,255] directamente.
            if image.dtype == np.uint8:
                return image
            return np.clip(image, 0, 255).astype(np.uint8)
        # Modelo float32: pasar [0,255] crudo (NO dividir; el modelo normaliza interno).
        return image.astype(np.float32)

    def _dequantize_output(self, raw: np.ndarray) -> float:
        """Convierte el output a probabilidad [0,1]."""
        if self.output_dtype == np.uint8:
            scale, zero_point = self._output_details[0]["quantization"]
            if scale == 0:
                return float(raw[0])
            return float((float(raw[0]) - zero_point) * scale)
        return float(raw[0])

    def predict_one(self, image: np.ndarray) -> float:
        """Inferencia para una imagen (H, W, 3). Devuelve probabilidad anemia."""
        x = self._prepare_input(image)
        x = np.expand_dims(x, axis=0)
        self.interpreter.set_tensor(self._input_details[0]["index"], x)
        self.interpreter.invoke()
        raw = self.interpreter.get_tensor(self._output_details[0]["index"])[0]
        return self._dequantize_output(raw)

    def benchmark_latency(
        self,
        sample_image: np.ndarray,
        warmup: int = 5,
        iterations: int = 50,
    ) -> Tuple[float, float, float]:
        """Mide latencia mean / std / p95 en ms.

        Args:
            sample_image: imagen de muestra (H, W, 3).
            warmup: inferencias previas para calentar (ADR Ruta B).
            iterations: cantidad de mediciones.

        Returns:
            (mean_ms, std_ms, p95_ms).
        """
        # Warmup
        for _ in range(warmup):
            self.predict_one(sample_image)

        timings: List[float] = []
        for _ in range(iterations):
            start = time.perf_counter()
            self.predict_one(sample_image)
            timings.append((time.perf_counter() - start) * 1000.0)

        arr = np.array(timings)
        return float(arr.mean()), float(arr.std()), float(np.percentile(arr, 95))


def evaluate_tflite(
    tflite_path: Path | str,
    images: List[np.ndarray],
    labels: List[int],
    model_name: str,
    quant_level: str,
    warmup: int = 5,
    iterations: int = 50,
) -> TFLiteMetrics:
    """Evalua un modelo TFLite sobre un test set.

    Args:
        tflite_path: ruta al .tflite.
        images: lista de imagenes (H, W, 3) uint8 [0,255].
        labels: labels 0/1 alineadas.
        model_name: identificador legible.
        quant_level: 'fp32' / 'fp16' / 'int8'.
        warmup: warmup runs antes de latencia.
        iterations: iteraciones de latencia.

    Returns:
        TFLiteMetrics con todas las metricas.
    """
    if len(images) != len(labels):
        raise ValueError(f"images ({len(images)}) != labels ({len(labels)})")

    runner = TFLiteRunner(tflite_path)
    size_mb = Path(tflite_path).stat().st_size / (1024 * 1024)

    # Inferencia sobre todo el test
    probs = np.array([runner.predict_one(img) for img in images])
    preds = (probs >= 0.5).astype(int)
    y = np.array(labels)

    acc = float((preds == y).mean())
    try:
        auc = float(roc_auc_score(y, probs))
    except ValueError:
        auc = float("nan")
    try:
        f1 = float(f1_score(y, preds, zero_division=0))
    except ValueError:
        f1 = float("nan")

    cm = confusion_matrix(y, preds, labels=[0, 1])
    confusion = {
        "tn": int(cm[0, 0]),
        "fp": int(cm[0, 1]),
        "fn": int(cm[1, 0]),
        "tp": int(cm[1, 1]),
    }

    # Latencia con la primera imagen como muestra
    lat_mean, lat_std, lat_p95 = runner.benchmark_latency(
        images[0], warmup=warmup, iterations=iterations
    )

    return TFLiteMetrics(
        model_name=model_name,
        quant_level=quant_level,
        size_mb=round(size_mb, 3),
        accuracy=round(acc, 4),
        f1=round(f1, 4),
        auc=round(auc, 4),
        latency_ms_mean=round(lat_mean, 3),
        latency_ms_std=round(lat_std, 3),
        latency_ms_p95=round(lat_p95, 3),
        confusion=confusion,
    )


def summarize_benchmark(metrics_list: List[TFLiteMetrics]) -> str:
    """Construye una tabla legible 3 x 3 a partir de los resultados."""
    headers = (
        "Modelo",
        "Nivel",
        "Acc",
        "F1",
        "AUC",
        "Lat (ms)",
        "P95 ms",
        "Tamano MB",
    )
    rows: List[Tuple[str, ...]] = [headers]
    for m in metrics_list:
        rows.append(
            (
                m.model_name,
                m.quant_level.upper(),
                f"{m.accuracy:.3f}",
                f"{m.f1:.3f}",
                f"{m.auc:.3f}",
                f"{m.latency_ms_mean:.2f}",
                f"{m.latency_ms_p95:.2f}",
                f"{m.size_mb:.2f}",
            )
        )
    # Width por columna
    widths = [max(len(row[i]) for row in rows) for i in range(len(headers))]

    def _fmt_row(row: Tuple[str, ...]) -> str:
        return " | ".join(s.ljust(widths[i]) for i, s in enumerate(row))

    sep = "-+-".join("-" * w for w in widths)
    lines = [_fmt_row(rows[0]), sep] + [_fmt_row(r) for r in rows[1:]]
    return "\n".join(lines)
