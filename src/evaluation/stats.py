"""Tests estadisticos para comparacion de modelos (OE3 ablacion, OE8 evaluacion).

Implementa:
    - McNemar pareado exacto (statsmodels) entre dos clasificadores
    - Correccion de comparaciones multiples (Holm-Bonferroni, ADR Ruta B)
    - Power analysis a priori para McNemar (MDE detectable con n dado)
    - Cochran's Q para >2 clasificadores pareados (H1 espacios de color)
    - Agregacion media +/- DE de metricas por fold (validacion cruzada, OE8)

Referencia: ADR Ruta B (Holm en lugar de Bonferroni clasico), PPI sec 9.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

import numpy as np
from statsmodels.stats.contingency_tables import cochrans_q, mcnemar
from statsmodels.stats.multitest import multipletests


def aggregate_cv_metrics(
    per_fold: Sequence[Dict[str, float]],
    metric_keys: Sequence[str] = ("accuracy", "auc", "f1", "precision", "recall"),
) -> Dict[str, Dict[str, float]]:
    """Agrega metricas de K folds como media +/- desviacion estandar.

    Para validacion cruzada estratificada (OE8): recibe una lista de dicts, uno
    por fold, cada uno con las metricas del fold, y devuelve por metrica
    {mean, std, min, max, n_folds, values}. La DE es muestral (ddof=1), que es
    la convencion para reportar variabilidad entre folds; con 1 fold la DE es 0.0.

    NaNs (p.ej. AUC indefinido en un fold con una sola clase) se ignoran en el
    agregado de esa metrica.

    Args:
        per_fold: lista de dicts metrica->valor, uno por fold.
        metric_keys: metricas a agregar (las ausentes se omiten).

    Returns:
        Dict metrica -> {mean, std, min, max, n_folds, values}.
    """
    out: Dict[str, Dict[str, float]] = {}
    for key in metric_keys:
        vals = [
            float(fold[key])
            for fold in per_fold
            if key in fold and fold[key] is not None and not np.isnan(float(fold[key]))
        ]
        if not vals:
            continue
        arr = np.asarray(vals, dtype=float)
        std = float(arr.std(ddof=1)) if arr.size > 1 else 0.0
        out[key] = {
            "mean": round(float(arr.mean()), 4),
            "std": round(std, 4),
            "min": round(float(arr.min()), 4),
            "max": round(float(arr.max()), 4),
            "n_folds": int(arr.size),
            "values": [round(v, 4) for v in vals],
        }
    return out


@dataclass(frozen=True)
class McNemarResult:
    """Resultado de un test de McNemar pareado entre dos modelos."""

    model_a: str
    model_b: str
    n01: int  # A correcto, B incorrecto
    n10: int  # A incorrecto, B correcto
    statistic: float
    pvalue: float


def mcnemar_pairwise(
    correct_a: Sequence[int],
    correct_b: Sequence[int],
    model_a: str = "A",
    model_b: str = "B",
    exact: bool = True,
) -> McNemarResult:
    """McNemar pareado entre dos modelos sobre las MISMAS muestras.

    Args:
        correct_a: vector binario (1 si A acerto la muestra i).
        correct_b: vector binario (1 si B acerto la muestra i).
        model_a, model_b: nombres.
        exact: usar test exacto (recomendado para n pequeno).

    Returns:
        McNemarResult con tabla de discordancias y p-valor.
    """
    a = np.asarray(correct_a, dtype=int)
    b = np.asarray(correct_b, dtype=int)
    if a.shape != b.shape:
        raise ValueError(f"Vectores desalineados: {a.shape} vs {b.shape}")

    # Tabla 2x2 de contingencia pareada
    n11 = int(np.sum((a == 1) & (b == 1)))
    n10 = int(np.sum((a == 1) & (b == 0)))  # A correcto, B incorrecto
    n01 = int(np.sum((a == 0) & (b == 1)))  # A incorrecto, B correcto
    n00 = int(np.sum((a == 0) & (b == 0)))

    table = [[n11, n10], [n01, n00]]
    res = mcnemar(table, exact=exact)
    return McNemarResult(
        model_a=model_a,
        model_b=model_b,
        n01=n10,  # discordancia A>B
        n10=n01,  # discordancia B>A
        statistic=float(res.statistic),
        pvalue=float(res.pvalue),
    )


def holm_correction(
    pvalues: List[float], alpha: float = 0.05
) -> Tuple[List[bool], List[float]]:
    """Correccion Holm-Bonferroni de p-valores (ADR Ruta B).

    Args:
        pvalues: lista de p-valores crudos.
        alpha: nivel de significancia familiar.

    Returns:
        (reject, pvals_corrected): listas alineadas con pvalues.
    """
    if not pvalues:
        return [], []
    reject, pvals_corrected, _, _ = multipletests(pvalues, alpha=alpha, method="holm")
    return list(reject), [float(p) for p in pvals_corrected]


def cochran_q_test(correct_matrix: np.ndarray) -> Tuple[float, float]:
    """Cochran's Q para >2 clasificadores pareados (H1: RGB/HSV/LAB).

    Args:
        correct_matrix: matriz (n_muestras, n_clasificadores) binaria (1 = acierto).

    Returns:
        (statistic, pvalue).
    """
    result = cochrans_q(correct_matrix)
    return float(result.statistic), float(result.pvalue)


def mcnemar_mde(
    n_total: int,
    alpha: float = 0.05,
    power: float = 0.80,
    discordance_rate: float = 0.30,
) -> Dict[str, float]:
    """Estima el Minimum Detectable Effect (MDE) para McNemar con n dado.

    Aproximacion: McNemar depende de los pares discordantes. Con n_total muestras
    y una tasa de discordancia esperada, se calcula la diferencia de proporciones
    detectable. Aproximacion via test de proporciones sobre los discordantes.

    Args:
        n_total: tamano del test set pareado.
        alpha: nivel de significancia.
        power: potencia deseada.
        discordance_rate: fraccion esperada de muestras donde los modelos difieren.

    Returns:
        Dict con n_discordant_expected, mde_odds (ratio de discordancia detectable),
        y una nota interpretativa.
    """
    from scipy import stats as scipy_stats

    z_alpha = scipy_stats.norm.ppf(1 - alpha / 2)
    z_beta = scipy_stats.norm.ppf(power)
    n_disc = max(1.0, n_total * discordance_rate)

    # Para McNemar, bajo H0 la proporcion de discordancias a favor de un modelo es 0.5.
    # MDE en terminos de proporcion p de discordancias a favor del mejor modelo:
    # n_disc = (z_alpha/2 + z_beta * sqrt(p(1-p)))^2 / (p - 0.5)^2  (aprox)
    # Resolvemos numericamente para p.
    best_p = 0.5
    for p in np.linspace(0.51, 0.95, 440):
        required = (z_alpha * 0.5 + z_beta * np.sqrt(p * (1 - p))) ** 2 / (p - 0.5) ** 2
        if required <= n_disc:
            best_p = float(p)
            break

    return {
        "n_total": float(n_total),
        "n_discordant_expected": round(n_disc, 1),
        "alpha": alpha,
        "power": power,
        "min_detectable_discordance_prop": round(best_p, 3),
        "note": (
            f"Con n={n_total} y ~{n_disc:.0f} discordancias esperadas, McNemar detecta "
            f"con potencia {power} solo si el mejor modelo gana >={best_p:.0%} de las "
            "discordancias. Diferencias pequenas pueden NO ser significativas (PPI limitaciones)."
        ),
    }
