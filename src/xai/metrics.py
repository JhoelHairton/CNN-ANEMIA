"""Evaluacion cuantitativa de mapas de saliencia (OE4).

Metricas de fidelidad (faithfulness) nativas, framework-agnosticas:
    - Deletion AUC  : al borrar primero los pixeles mas salientes, la probabilidad
                      debe CAER rapido. AUC bajo = explicacion fiel (mejor).
    - Insertion AUC : al insertar primero los pixeles mas salientes sobre un fondo
                      difuminado, la probabilidad debe SUBIR rapido. AUC alto = mejor.
      (Petsiuk et al. 2018, RISE.)
    - Sparseness (Gini): cuan concentrado esta el mapa (mayor = mas focal).

Se prefieren metricas nativas (deterministas, sin acoplarse a la API de una libreria)
y se ofrece Quantus como complemento opcional guardado (ADR 0006/0014).
"""
from __future__ import annotations

from typing import Callable, Dict, List, Optional

import cv2  # type: ignore
import numpy as np
import tensorflow as tf  # type: ignore

PredictFn = Callable[[np.ndarray], np.ndarray]  # (N,H,W,3)[0,255] -> (N,) probs


def make_predict_fn(model: tf.keras.Model, metadata_row: Optional[np.ndarray] = None) -> PredictFn:
    """Crea un predict_fn que mapea un batch de imagenes a probabilidades.

    Para modelos de fusion (2 inputs) se repite `metadata_row` en todo el batch
    (la metadata de la muestra explicada se mantiene fija mientras se perturba la imagen).
    """
    multi = len(model.inputs) > 1

    def _predict(batch: np.ndarray) -> np.ndarray:
        x = tf.convert_to_tensor(batch, dtype=tf.float32)
        if multi:
            if metadata_row is None:
                raise ValueError("Modelo de fusion: se requiere metadata_row.")
            meta = np.repeat(np.asarray(metadata_row, np.float32)[None, :], len(batch), axis=0)
            preds = model([x, tf.convert_to_tensor(meta)], training=False)
        else:
            preds = model(x, training=False)
        return np.asarray(preds).ravel()

    return _predict


def _curve_auc(scores: np.ndarray) -> float:
    """AUC (regla trapezoidal) de una curva sobre fraccion uniforme [0,1]."""
    n = len(scores)
    if n < 2:
        return float("nan")
    x = np.linspace(0.0, 1.0, n)
    return float(np.trapz(scores, x))


def deletion_curve(
    predict_fn: PredictFn,
    image: np.ndarray,
    heatmap: np.ndarray,
    steps: int = 50,
    baseline_value: float = 0.0,
) -> np.ndarray:
    """Curva de borrado: prob al eliminar progresivamente los pixeles mas salientes."""
    h, w, c = image.shape
    order = np.argsort(heatmap.ravel())[::-1]  # mas saliente primero
    per = int(np.ceil(h * w / steps))
    flat = image.reshape(-1, c).astype(np.float32).copy()
    seq = [flat.copy()]
    for s in range(steps):
        idx = order[s * per : (s + 1) * per]
        flat[idx] = baseline_value
        seq.append(flat.copy())
    batch = np.stack(seq).reshape(-1, h, w, c)
    return predict_fn(batch)


def insertion_curve(
    predict_fn: PredictFn,
    image: np.ndarray,
    heatmap: np.ndarray,
    steps: int = 50,
    blur_sigma: float = 15.0,
) -> np.ndarray:
    """Curva de insercion: prob al insertar los pixeles mas salientes sobre fondo difuso."""
    h, w, c = image.shape
    order = np.argsort(heatmap.ravel())[::-1]
    per = int(np.ceil(h * w / steps))
    base = cv2.GaussianBlur(image.astype(np.float32), (0, 0), sigmaX=blur_sigma)
    real = image.reshape(-1, c).astype(np.float32)
    cur = base.reshape(-1, c).copy()
    seq = [cur.copy()]
    for s in range(steps):
        idx = order[s * per : (s + 1) * per]
        cur[idx] = real[idx]
        seq.append(cur.copy())
    batch = np.stack(seq).reshape(-1, h, w, c)
    return predict_fn(batch)


def sparseness_gini(heatmap: np.ndarray) -> float:
    """Indice de Gini del heatmap (|valores|). 0 = uniforme, ->1 = muy concentrado."""
    v = np.abs(heatmap.ravel()).astype(np.float64)
    if v.sum() == 0:
        return 0.0
    v = np.sort(v)
    n = len(v)
    cum = np.cumsum(v)
    # Gini = (2*sum(i*v_i)/ (n*sum v)) - (n+1)/n
    idx = np.arange(1, n + 1)
    return float((2.0 * np.sum(idx * v) / (n * cum[-1])) - (n + 1.0) / n)


def faithfulness(
    predict_fn: PredictFn,
    image: np.ndarray,
    heatmap: np.ndarray,
    steps: int = 50,
) -> Dict[str, float]:
    """Calcula deletion AUC, insertion AUC y sparseness para un mapa."""
    deln = deletion_curve(predict_fn, image, heatmap, steps=steps)
    ins = insertion_curve(predict_fn, image, heatmap, steps=steps)
    return {
        "deletion_auc": round(_curve_auc(deln), 4),
        "insertion_auc": round(_curve_auc(ins), 4),
        "sparseness_gini": round(sparseness_gini(heatmap), 4),
    }


def aggregate_faithfulness(per_sample: List[Dict[str, float]]) -> Dict[str, float]:
    """Promedia las metricas de fidelidad sobre varias muestras."""
    if not per_sample:
        return {}
    keys = per_sample[0].keys()
    return {f"{k}_mean": round(float(np.mean([d[k] for d in per_sample])), 4) for k in keys}
