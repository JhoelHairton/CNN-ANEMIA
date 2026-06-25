"""Integrated Gradients nativo en TensorFlow (OE4, ADR 0006 + ADR 0014).

IG (Sundararajan et al. 2017) atribuye la prediccion a cada feature de entrada:

    IG_i(x) = (x_i - x'_i) * INT_{a=0}^{1} dF(x' + a(x - x'))/dx_i  da

Aqui se aplica sobre el input `metadata` del modelo de fusion A3
([edad_zscore, genero_M, genero_F]), manteniendo la imagen fija e interpolando
solo la metadata desde el baseline (cero = edad media + sin genero).

Axioma de completeness:  Sum_i IG_i  ~=  F(x) - F(baseline).
Se verifica explicitamente (completeness_error). El baseline cero es neutro:
edad Z-score 0 = edad media del train; genero [0,0] = sin evidencia de genero.

Triangulacion (ADR 0006): el ranking de importancia IG (edad vs genero) debe
concordar con el estudio de ablacion A0-A3 (la edad aporta mas que el genero).
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

import numpy as np
import tensorflow as tf  # type: ignore


def integrated_gradients(
    model: tf.keras.Model,
    image: np.ndarray,
    metadata: np.ndarray,
    baseline: Optional[np.ndarray] = None,
    steps: int = 64,
) -> np.ndarray:
    """IG sobre la metadata de UNA muestra (imagen fija).

    Args:
        model: modelo de fusion Keras con inputs [image, metadata].
        image: (H, W, 3) float32 [0,255].
        metadata: (dims,) float32 (p.ej. [age_z, gender_M, gender_F]).
        baseline: (dims,) baseline; None = ceros (edad media, sin genero).
        steps: numero de pasos de la aproximacion de Riemann (trapezoidal).

    Returns:
        np.ndarray (dims,) con la atribucion por feature de metadata.
    """
    img = tf.convert_to_tensor(image[None, ...], dtype=tf.float32)  # (1,H,W,3)
    meta = tf.convert_to_tensor(np.asarray(metadata, dtype=np.float32))  # (dims,)
    base = (
        tf.zeros_like(meta)
        if baseline is None
        else tf.convert_to_tensor(np.asarray(baseline, dtype=np.float32))
    )

    alphas = tf.linspace(0.0, 1.0, steps + 1)  # (S+1,)
    delta = meta - base  # (dims,)
    interp = base[None, :] + alphas[:, None] * delta[None, :]  # (S+1, dims)
    imgs = tf.repeat(img, steps + 1, axis=0)  # (S+1, H, W, 3)

    with tf.GradientTape() as tape:
        tape.watch(interp)
        preds = model([imgs, interp], training=False)  # (S+1, 1)
        score = preds[:, 0]
    grads = tape.gradient(score, interp)  # (S+1, dims)

    g = grads.numpy()
    avg_grads = ((g[:-1] + g[1:]) / 2.0).mean(axis=0)  # trapezoidal -> (dims,)
    return (meta.numpy() - base.numpy()) * avg_grads


def integrated_gradients_batch(
    model: tf.keras.Model,
    images: np.ndarray,
    metadata: np.ndarray,
    baseline: Optional[np.ndarray] = None,
    steps: int = 64,
) -> np.ndarray:
    """IG para N muestras. Devuelve (N, dims). Itera por muestra (cada una
    interpola su propio camino con la imagen correspondiente fija)."""
    images = np.asarray(images, dtype=np.float32)
    metadata = np.asarray(metadata, dtype=np.float32)
    out = [
        integrated_gradients(model, images[i], metadata[i], baseline=baseline, steps=steps)
        for i in range(len(images))
    ]
    return np.stack(out, axis=0)


def completeness_error(
    model: tf.keras.Model,
    image: np.ndarray,
    metadata: np.ndarray,
    ig: np.ndarray,
    baseline: Optional[np.ndarray] = None,
) -> float:
    """|Sum_i IG_i - (F(x) - F(baseline))|. Debe ser ~0 si IG es correcto."""
    meta = np.asarray(metadata, dtype=np.float32)
    base = np.zeros_like(meta) if baseline is None else np.asarray(baseline, dtype=np.float32)
    img = image[None, ...].astype(np.float32)
    f_x = float(model([img, meta[None, :]], training=False).numpy()[0, 0])
    f_base = float(model([img, base[None, :]], training=False).numpy()[0, 0])
    return abs(float(ig.sum()) - (f_x - f_base))


def aggregate_attributions(
    ig_matrix: np.ndarray, feature_groups: Dict[str, Sequence[int]]
) -> Dict[str, float]:
    """Importancia media por grupo de features (media de |IG| sobre N muestras).

    Args:
        ig_matrix: (N, dims) atribuciones IG.
        feature_groups: p.ej. {"edad": [0], "genero": [1, 2]}.

    Returns:
        Dict grupo -> importancia media (mean over samples of sum|IG| del grupo).
    """
    mean_abs = np.abs(ig_matrix).mean(axis=0)  # (dims,)
    return {g: float(mean_abs[list(idx)].sum()) for g, idx in feature_groups.items()}


def concordance_with_ablation(
    importance: Dict[str, float], ablation_delta_auc: Dict[str, float]
) -> Dict[str, object]:
    """Concordancia direccional IG <-> ablacion (ADR 0006).

    Con 2 covariables (edad, genero) el ranking de Spearman es trivial (+/-1); se
    reporta como concordancia direccional: que IG y la ablacion ordenen igual.

    Args:
        importance: salida de aggregate_attributions ({"edad":.., "genero":..}).
        ablation_delta_auc: utilidad por covariable segun ablacion
            (p.ej. {"edad": 0.026, "genero": 0.007}).

    Returns:
        Dict con ranking IG, ranking ablacion y si concuerdan.
    """
    ig_rank = sorted(importance, key=importance.get, reverse=True)
    abl_rank = sorted(ablation_delta_auc, key=ablation_delta_auc.get, reverse=True)
    return {
        "ig_importance": importance,
        "ig_ranking": ig_rank,
        "ablation_ranking": abl_rank,
        "concordant": ig_rank == abl_rank,
    }
