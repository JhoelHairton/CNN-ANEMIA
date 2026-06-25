"""Capa de VISUALIZACIÓN reproducible (OE0–OE8).

Funciones de ploteo *testeables* que los thin notebooks de `notebooks/` importan para
presentar los resultados ya generados (results/reports/*.json) como tablas y figuras.

Filosofía (Cookiecutter Data Science): "los notebooks son para comunicar; el código fuente,
para repetir". La lógica reproducible vive en src/ y se ejecuta por CLI (`python -m src.*.run`);
estas funciones SOLO LEEN los JSON producidos y los visualizan — nunca recalculan un experimento.

Las matrices de confusión y la curva ROC se reconstruyen a partir de los conteos (tn, fp, fn, tp)
y del AUC ya reportados; el IC del AUC usa el método analítico de Hanley & McNeil (1982), coherente
con el short paper (sin necesidad de las puntuaciones por muestra).

Estilo: al importar el módulo se aplica `set_style()`, que fija rcParams de matplotlib para un
aspecto "paper" uniforme (tipografía legible, sin spines superior/derecho, grid suave, dpi=120,
texto en color SLATE). Las tablas se devuelven como `pandas.io.formats.style.Styler` para que se
rendericen con formato (decimales, caption, resaltado, gradiente) tanto en Jupyter como con nbconvert.

Uso típico en un notebook:
    from src.viz import load_report, plot_confusion, plot_roc_ci, quant_table_styled
    bench = load_report("mobilenet_v3_small_rgb_benchmark")
    plot_confusion(bench["test_metrics"][1])           # FP16
    quant_table_styled([bench])                         # última expresión -> Styler renderizado
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib

matplotlib.use("Agg")  # backend sin display (sirve en contenedor y notebook headless)
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

# Raíz de reportes (relativa a la raíz del repo).
REPORTS = Path(__file__).resolve().parent.parent / "results" / "reports"
FIGURES = Path(__file__).resolve().parent.parent / "results" / "figures"

# Paleta clínica coherente con la app/dashboard (teal + semánticos).
TEAL = "#0d9488"
RED = "#dc2626"
GREEN = "#16a34a"
AMBER = "#d97706"
SLATE = "#334155"

# Tonos auxiliares derivados (rejilla, fondos suaves) para un acabado "paper".
_GRID = "#cbd5e1"      # slate-300
_MUTED = "#64748b"     # slate-500
_HILITE = "#ccfbf1"    # teal-100, fondo de la fila recomendada
_HILITE_EDGE = "#99f6e4"  # teal-200

# Configuración recomendada para el borde (resaltada en todas las tablas).
RECOMMENDED = ("MobileNetV3-small", "FP16")


# ---------------------------------------------------------------------------
# Estilo global (aspecto "paper")
# ---------------------------------------------------------------------------
def set_style() -> None:
    """Fija rcParams de matplotlib para un aspecto uniforme y profesional ("paper").

    Se invoca automáticamente al importar el módulo, de modo que TODAS las figuras de los
    thin notebooks comparten tipografía, tamaños, rejilla suave, color de texto (SLATE) y
    dpi=120. Es idempotente: puede llamarse de nuevo sin efectos secundarios.
    """
    plt.rcParams.update({
        # Tipografía legible y consistente.
        "font.family": "DejaVu Sans",
        "font.size": 10.5,
        "axes.titlesize": 12.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 10.5,
        "axes.labelweight": "medium",
        "xtick.labelsize": 9.5,
        "ytick.labelsize": 9.5,
        "legend.fontsize": 9,
        "legend.title_fontsize": 9.5,
        "figure.titlesize": 13.5,
        "figure.titleweight": "bold",
        # Color de texto y ejes en SLATE (lectura clínica sobria).
        "text.color": SLATE,
        "axes.labelcolor": SLATE,
        "axes.titlecolor": SLATE,
        "xtick.color": SLATE,
        "ytick.color": SLATE,
        "axes.edgecolor": _MUTED,
        # Sin spines superior/derecho.
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.9,
        # Rejilla suave por debajo de los datos.
        "axes.grid": True,
        "axes.grid.axis": "both",
        "grid.color": _GRID,
        "grid.alpha": 0.3,
        "grid.linewidth": 0.7,
        "axes.axisbelow": True,
        # Figura: dpi de pantalla y de guardado coherentes.
        "figure.dpi": 120,
        "savefig.dpi": 120,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "savefig.bbox": "tight",
        "figure.autolayout": False,  # usamos tight_layout() explícito por figura
        "legend.frameon": True,
        "legend.framealpha": 0.9,
        "legend.edgecolor": _GRID,
        "lines.linewidth": 2.0,
        "lines.markersize": 7,
    })


# Aplicar el estilo al importar el módulo (requisito de uniformidad).
set_style()


# ---------------------------------------------------------------------------
# Carga
# ---------------------------------------------------------------------------
def load_report(name: str) -> Dict[str, Any]:
    """Carga un reporte JSON de results/reports/ (con o sin sufijo .json)."""
    fn = name if name.endswith(".json") else name + ".json"
    path = REPORTS / fn
    if not path.exists():
        raise FileNotFoundError(f"No existe el reporte: {path}")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Estadística: IC del AUC (Hanley & McNeil, 1982)
# ---------------------------------------------------------------------------
def auc_ci_hanley(auc: float, n_pos: int, n_neg: int, z: float = 1.96) -> tuple[float, float, float]:
    """Error estándar e IC del AUC a partir del AUC y los tamaños de clase.

    Returns (se, lo, hi). No requiere las puntuaciones por muestra.
    """
    q1 = auc / (2 - auc)
    q2 = 2 * auc * auc / (1 + auc)
    var = (
        auc * (1 - auc)
        + (n_pos - 1) * (q1 - auc * auc)
        + (n_neg - 1) * (q2 - auc * auc)
    ) / (n_pos * n_neg)
    se = math.sqrt(max(var, 0.0))
    return se, max(0.0, auc - z * se), min(1.0, auc + z * se)


def class_counts(confusion: Dict[str, int]) -> tuple[int, int]:
    """Devuelve (n_positivos, n_negativos) desde una matriz {tn,fp,fn,tp}."""
    n_pos = confusion["tp"] + confusion["fn"]
    n_neg = confusion["tn"] + confusion["fp"]
    return n_pos, n_neg


# ---------------------------------------------------------------------------
# Figuras
# ---------------------------------------------------------------------------
def plot_confusion(metric: Dict[str, Any], title: Optional[str] = None, save: Optional[str] = None):
    """Matriz de confusión 2x2 (anemia / no anemia) con conteo y % por celda.

    Cada celda muestra el número absoluto y su porcentaje respecto al total de la prueba.
    Se anotan además, bajo el título, la sensibilidad y la especificidad derivadas.
    """
    c = metric["confusion"]
    mat = np.array([[c["tn"], c["fp"]], [c["fn"], c["tp"]]])
    total = int(mat.sum())
    labels = ["No anemia", "Anemia"]
    n_pos, n_neg = class_counts(c)
    sens = c["tp"] / n_pos if n_pos else 0.0
    spec = c["tn"] / n_neg if n_neg else 0.0

    fig, ax = plt.subplots(figsize=(4.2, 3.9))
    im = ax.imshow(mat, cmap="Blues", vmin=0, vmax=mat.max())
    # Diagonal correcta (verdaderos) en verde tenue para guiar la lectura.
    cell_kind = [["VN", "FP"], ["FN", "VP"]]
    for i in range(2):
        for j in range(2):
            val = int(mat[i, j])
            pct = 100.0 * val / total if total else 0.0
            txt_color = "white" if mat[i, j] > mat.max() * 0.55 else SLATE
            ax.text(j, i, f"{val}", ha="center", va="center",
                    color=txt_color, fontsize=18, fontweight="bold")
            ax.text(j, i + 0.28, f"{pct:.1f}%  ·  {cell_kind[i][j]}", ha="center", va="center",
                    color=txt_color, fontsize=8.5)
    ax.set_xticks([0, 1]); ax.set_xticklabels(labels)
    ax.set_yticks([0, 1]); ax.set_yticklabels(labels)
    ax.set_xlabel("Predicción del modelo")
    ax.set_ylabel("Etiqueta real (Hb capilar)")
    ax.grid(False)  # la rejilla estorba sobre el heatmap
    ax.tick_params(length=0)
    t = title or (metric.get("model_name", "") + f" ({metric.get('quant_level', '').upper()})")
    ax.set_title(t, pad=26)
    ax.text(0.5, 1.015, f"n = {total}   ·   Sensibilidad = {sens:.2f}   ·   Especificidad = {spec:.2f}",
            transform=ax.transAxes, ha="center", va="bottom", fontsize=8.5, color=_MUTED)
    cbar = fig.colorbar(im, fraction=0.046, pad=0.04)
    cbar.set_label("N.º de casos", fontsize=8.5, color=SLATE)
    cbar.ax.tick_params(labelsize=8, color=_MUTED)
    fig.tight_layout()
    if save:
        fig.savefig(save, bbox_inches="tight")
    return fig


def plot_roc_ci(metric: Dict[str, Any], title: Optional[str] = None, save: Optional[str] = None):
    """Curva ROC esquemática con punto de operación + AUC con IC95% (Hanley-McNeil).

    Nota: como solo se dispone del AUC y la matriz de confusión (no las puntuaciones por
    muestra), se traza el punto de operación real (sens/1-espec) y una ROC binormal de
    referencia consistente con el AUC reportado; el AUC y su IC se anotan explícitamente
    y se sombrea la región bajo la curva para enfatizar el área.
    """
    c = metric["confusion"]
    n_pos, n_neg = class_counts(c)
    auc = metric["auc"]
    se, lo, hi = auc_ci_hanley(auc, n_pos, n_neg)
    sens = c["tp"] / n_pos if n_pos else 0.0
    spec = c["tn"] / n_neg if n_neg else 0.0
    fpr_op = 1 - spec

    # ROC binormal de referencia con el AUC dado (a = sqrt(2)*Phi^{-1}(AUC)).
    from statistics import NormalDist
    nd = NormalDist()
    a = math.sqrt(2) * nd.inv_cdf(min(max(auc, 0.5001), 0.9999))
    fpr = np.linspace(0, 1, 200)
    tpr = np.array([nd.cdf(a - nd.inv_cdf(1 - x)) for x in np.clip(fpr, 1e-4, 1 - 1e-4)])

    fig, ax = plt.subplots(figsize=(4.6, 4.2))
    ax.fill_between(fpr, tpr, color=TEAL, alpha=0.10, zorder=1)
    ax.plot([0, 1], [0, 1], "--", color=_GRID, linewidth=1.2, label="Azar (AUC = 0.50)", zorder=2)
    ax.plot(fpr, tpr, color=TEAL, linewidth=2.4,
            label=f"ROC del modelo  (AUC = {auc:.3f})", zorder=3)
    ax.scatter([fpr_op], [sens], color=RED, s=70, zorder=5, edgecolor="white", linewidth=1.2,
               label=f"Punto de operación (umbral 0.5)\nSens = {sens:.2f} · Esp = {spec:.2f}")
    # Líneas guía hacia el punto de operación.
    ax.plot([fpr_op, fpr_op], [0, sens], color=RED, linewidth=0.8, linestyle=":", alpha=0.6, zorder=4)
    ax.plot([0, fpr_op], [sens, sens], color=RED, linewidth=0.8, linestyle=":", alpha=0.6, zorder=4)
    # Anotación del IC95% del AUC.
    ax.text(0.97, 0.06, f"IC95% del AUC: [{lo:.3f}, {hi:.3f}]\n(Hanley–McNeil, n={n_pos + n_neg})",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=8.5, color=_MUTED,
            bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=_GRID, lw=0.8))
    ax.set_xlabel("1 − Especificidad  (tasa de falsos positivos)")
    ax.set_ylabel("Sensibilidad  (tasa de verdaderos positivos)")
    ax.set_title(title or "Curva ROC con IC95%")
    ax.legend(loc="lower right", fontsize=8)
    ax.set_xlim(-0.02, 1.02); ax.set_ylim(-0.02, 1.02)
    ax.set_aspect("equal", adjustable="box")
    fig.tight_layout()
    if save:
        fig.savefig(save, bbox_inches="tight")
    return fig


def plot_training_history(history: Dict[str, List[float]], save: Optional[str] = None):
    """Curvas de entrenamiento: AUC y pérdida (train vs val) desde un *_history.json.

    Marca la mejor época por `val_auc` (criterio del early stopping) con una línea vertical
    y anota el valor restaurado, para conectar la figura con la política de entrenamiento.
    """
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.6))
    val_auc = history.get("val_auc", [])
    ep = range(1, len(history.get("auc", [])) + 1)
    best_ep = int(np.argmax(val_auc)) + 1 if val_auc else None

    ax1.plot(ep, history.get("auc", []), color=TEAL, marker="o", markersize=3, label="Entrenamiento")
    ax1.plot(ep, val_auc, color=AMBER, marker="s", markersize=3, label="Validación")
    if best_ep is not None:
        ax1.axvline(best_ep, color=RED, linestyle="--", linewidth=1.1, alpha=0.8)
        ax1.scatter([best_ep], [val_auc[best_ep - 1]], color=RED, zorder=5, s=45, edgecolor="white")
        ax1.annotate(f"mejor val_auc = {val_auc[best_ep - 1]:.3f}\n(época {best_ep}, pesos restaurados)",
                     (best_ep, val_auc[best_ep - 1]), fontsize=7.5, color=_MUTED,
                     xytext=(6, -28), textcoords="offset points")
    ax1.set_title("AUC por época"); ax1.set_xlabel("Época"); ax1.set_ylabel("AUC (ROC)")
    ax1.legend(loc="lower right", fontsize=8.5)
    ax1.set_ylim(min(0.45, min(val_auc) - 0.03) if val_auc else 0.45, 1.02)

    ax2.plot(ep, history.get("loss", []), color=TEAL, marker="o", markersize=3, label="Entrenamiento")
    ax2.plot(ep, history.get("val_loss", []), color=AMBER, marker="s", markersize=3, label="Validación")
    if best_ep is not None:
        ax2.axvline(best_ep, color=RED, linestyle="--", linewidth=1.1, alpha=0.8)
    ax2.set_title("Pérdida por época"); ax2.set_xlabel("Época"); ax2.set_ylabel("Entropía cruzada binaria")
    ax2.legend(loc="upper right", fontsize=8.5)

    fig.suptitle("Historia de entrenamiento — MobileNetV3-small (RGB)", y=1.02)
    fig.tight_layout()
    if save:
        fig.savefig(save, bbox_inches="tight")
    return fig


def plot_quant_tradeoff(benchmarks: List[Dict[str, Any]], save: Optional[str] = None):
    """Dispersión tamaño (MB) vs AUC por nivel de cuantización, una serie por arquitectura.

    Une los tres niveles (FP32→FP16→INT8) de cada arquitectura con una línea tenue para
    visualizar la trayectoria de degradación, y resalta la configuración recomendada.
    """
    fig, ax = plt.subplots(figsize=(6.2, 4.2))
    markers = {"fp32": "o", "fp16": "s", "int8": "^"}
    palette = [TEAL, AMBER, SLATE, RED, GREEN]
    colors: Dict[str, str] = {}
    order = {"fp32": 0, "fp16": 1, "int8": 2}

    for b in benchmarks:
        arch = b.get("arch", b.get("run_name", "?"))
        colors.setdefault(arch, palette[len(colors) % len(palette)])
        col = colors[arch]
        mts = sorted(b["test_metrics"], key=lambda m: order.get(m["quant_level"], 9))
        xs = [m["size_mb"] for m in mts]
        ys = [m["auc"] for m in mts]
        ax.plot(xs, ys, color=col, linewidth=1.0, alpha=0.35, zorder=1)
        for m in mts:
            ax.scatter(m["size_mb"], m["auc"], marker=markers.get(m["quant_level"], "o"),
                       color=col, s=80, edgecolor="white", linewidth=1.1, zorder=3)
            ax.annotate(m["quant_level"].upper(), (m["size_mb"], m["auc"]),
                        fontsize=7.5, color=_MUTED, xytext=(5, 5), textcoords="offset points")

    # Leyenda doble: arquitectura (color) y nivel (marcador).
    arch_handles = [plt.Line2D([0], [0], marker="o", color="w", markerfacecolor=c,
                               markeredgecolor="white", label=a, markersize=9)
                    for a, c in colors.items()]
    lvl_handles = [plt.Line2D([0], [0], marker=mk, color=_MUTED, linestyle="",
                              markerfacecolor="white", label=lv.upper(), markersize=8)
                   for lv, mk in markers.items()]
    leg1 = ax.legend(handles=arch_handles, title="Arquitectura", fontsize=8.5,
                     loc="lower right", framealpha=0.9)
    ax.add_artist(leg1)
    ax.legend(handles=lvl_handles, title="Cuantización", fontsize=8.5, loc="upper left", framealpha=0.9)

    ax.set_xlabel("Tamaño del modelo en disco (MB)")
    ax.set_ylabel("AUC en el conjunto de prueba")
    ax.set_title("Compromiso tamaño vs AUC por nivel de cuantización")
    fig.tight_layout()
    if save:
        fig.savefig(save, bbox_inches="tight")
    return fig


def plot_ablation_auc(oe3: Dict[str, Any], save: Optional[str] = None):
    """Barras de AUC por configuración de fusión A0–A3, resaltando la mejor.

    Lee `oe3["configs"][...]["test_auc"]`. La barra con mayor AUC se colorea en TEAL
    (recomendada) y el resto en SLATE; se anota el valor sobre cada barra y la mejora
    (ΔAUC) de la mejor respecto a A0 (solo imagen).
    """
    meta = {"A0": "Solo imagen", "A1": "+ edad", "A2": "+ sexo", "A3": "+ edad + sexo"}
    keys = sorted(oe3["configs"].keys())
    aucs = [oe3["configs"][k]["test_auc"] for k in keys]
    best_i = int(np.argmax(aucs))
    base_auc = oe3["configs"]["A0"]["test_auc"] if "A0" in oe3["configs"] else aucs[0]

    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    colors = [TEAL if i == best_i else SLATE for i in range(len(keys))]
    bars = ax.bar(range(len(keys)), aucs, color=colors, width=0.62, edgecolor="white", zorder=3)
    for i, (b, v) in enumerate(zip(bars, aucs)):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.004, f"{v:.3f}",
                ha="center", va="bottom", fontsize=9.5,
                fontweight="bold" if i == best_i else "normal",
                color=TEAL if i == best_i else SLATE)
    # Línea de referencia en A0 y anotación de la mejor mejora.
    ax.axhline(base_auc, color=_MUTED, linestyle="--", linewidth=1.0, alpha=0.7,
               label=f"A0 (solo imagen) = {base_auc:.3f}")
    delta = aucs[best_i] - base_auc
    ax.annotate(f"mejor: {keys[best_i]}  (ΔAUC = {delta:+.3f} vs A0)",
                (best_i, aucs[best_i]), fontsize=8.5, color=TEAL, fontweight="bold",
                xytext=(0, 20), textcoords="offset points", ha="center")

    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels([f"{k}\n{meta.get(k, '')}" for k in keys])
    ax.set_ylabel("AUC en el conjunto de prueba")
    ax.set_xlabel("Configuración de fusión tardía (metadatos clínicos añadidos)")
    ax.set_title("Ablación de fusión de metadatos (A0–A3)")
    ax.set_ylim(min(aucs) - 0.04, max(aucs) + 0.05)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower right", fontsize=8.5)
    fig.tight_layout()
    if save:
        fig.savefig(save, bbox_inches="tight")
    return fig


def cv_plot(cv: Dict[str, Any], metric: str = "auc", save: Optional[str] = None):
    """AUC (u otra métrica) por fold con línea de media y banda ±DE (validación cruzada).

    Lee `cv["aggregate_mean_std"][metric]` (mean, std, values) y `cv["per_fold"]`. Traza
    el valor de cada fold, la media como línea horizontal y una banda sombreada de ±1 DE,
    para comunicar visualmente la baja varianza del estimador de CV.
    """
    agg = cv["aggregate_mean_std"][metric]
    values = agg.get("values") or [f[metric] for f in cv["per_fold"]]
    folds = [f.get("fold", i + 1) for i, f in enumerate(cv["per_fold"])]
    mean, std = agg["mean"], agg["std"]

    fig, ax = plt.subplots(figsize=(6.2, 4.0))
    # Banda ±DE y línea de media.
    ax.axhspan(mean - std, mean + std, color=TEAL, alpha=0.12, zorder=1,
               label=f"Media ± DE: {mean:.3f} ± {std:.3f}")
    ax.axhline(mean, color=TEAL, linestyle="--", linewidth=1.6, zorder=2)
    # Valor por fold.
    ax.plot(folds, values, color=SLATE, linewidth=1.2, alpha=0.5, zorder=3)
    ax.scatter(folds, values, color=SLATE, s=70, edgecolor="white", linewidth=1.1, zorder=4)
    for x, y in zip(folds, values):
        ax.annotate(f"{y:.3f}", (x, y), fontsize=8, color=_MUTED,
                    xytext=(0, 8), textcoords="offset points", ha="center")

    ax.set_xticks(folds)
    ax.set_xlabel("Fold (validación cruzada estratificada K=%d)" % cv.get("n_splits", len(folds)))
    ax.set_ylabel(f"{metric.upper()} por fold")
    ax.set_title(f"Validación cruzada — {metric.upper()} por fold (media ± DE)")
    pad = max(std * 2.2, 0.02)
    ax.set_ylim(min(values) - pad, max(values) + pad)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower right", fontsize=8.5)
    fig.tight_layout()
    if save:
        fig.savefig(save, bbox_inches="tight")
    return fig


# ---------------------------------------------------------------------------
# Tablas (Styler con formato "paper" para mostrar en notebook)
# ---------------------------------------------------------------------------
def _is_recommended(arch: str, level: str) -> bool:
    """True si (arquitectura, nivel) es la configuración recomendada para el borde."""
    a = str(arch).lower().replace("-", "").replace("_", "").replace(" ", "")
    rec_a = RECOMMENDED[0].lower().replace("-", "").replace("_", "").replace(" ", "")
    return a == rec_a and str(level).upper() == RECOMMENDED[1]


def quant_table(benchmarks: List[Dict[str, Any]]):
    """DataFrame arquitectura × cuantización con AUC [IC95%], F1, Acc, latencia, tamaño.

    Devuelve un `pandas.DataFrame` crudo (firma histórica). Para presentación con formato
    usa :func:`quant_table_styled`.
    """
    import pandas as pd
    rows = []
    for b in benchmarks:
        for m in b["test_metrics"]:
            n_pos, n_neg = class_counts(m["confusion"])
            _, lo, hi = auc_ci_hanley(m["auc"], n_pos, n_neg)
            rows.append({
                "Arquitectura": b.get("arch", b.get("run_name")),
                "Nivel": m["quant_level"].upper(),
                "AUC": round(m["auc"], 3),
                "IC95%": f"[{lo:.2f}, {hi:.2f}]",
                "F1": round(m["f1"], 3),
                "Acc": round(m["accuracy"], 3),
                "Lat. (ms)": round(m.get("latency_ms_mean", float("nan")), 2),
                "Tam. (MB)": round(m["size_mb"], 2),
            })
    return pd.DataFrame(rows)


def quant_table_styled(benchmarks: List[Dict[str, Any]],
                       caption: Optional[str] = None):
    """Styler de la tabla de cuantización: 3 decimales, gradiente en AUC, fila recomendada.

    - Formatea AUC/F1/Acc a 3 decimales y latencia/tamaño a 2.
    - Aplica una barra horizontal en la columna AUC (lectura rápida del ranking).
    - Resalta en TEAL la fila de la configuración recomendada (MobileNetV3-small FP16).
    - Añade un *caption* descriptivo.

    Devolver como última expresión de la celda para que nbconvert lo renderice como HTML.
    """
    df = quant_table(benchmarks)
    cap = caption or (
        "Tabla 1. Rendimiento por arquitectura y nivel de cuantización en el conjunto de "
        "prueba (holdout, n=102). AUC con IC95% (Hanley–McNeil). La fila resaltada es la "
        "configuración recomendada para el borde: MobileNetV3-small en FP16."
    )
    rec_mask = [_is_recommended(a, l) for a, l in zip(df["Arquitectura"], df["Nivel"])]

    def _row_style(row):
        return ["background-color: %s; font-weight: 600;" % _HILITE
                if rec_mask[row.name] else "" for _ in row]

    sty = (
        df.style
        .format({"AUC": "{:.3f}", "F1": "{:.3f}", "Acc": "{:.3f}",
                 "Lat. (ms)": "{:.2f}", "Tam. (MB)": "{:.2f}"})
        .bar(subset=["AUC"], color=_HILITE_EDGE, vmin=0.5, vmax=1.0)
        .apply(_row_style, axis=1)
        .set_caption(cap)
        .hide(axis="index")
        .set_table_styles([
            {"selector": "caption",
             "props": [("caption-side", "top"), ("text-align", "left"),
                       ("font-size", "0.9rem"), ("color", _MUTED),
                       ("padding-bottom", "8px"), ("font-style", "italic")]},
            {"selector": "th",
             "props": [("background-color", "#f1f5f9"), ("color", SLATE),
                       ("font-weight", "600"), ("text-align", "center"),
                       ("border-bottom", "2px solid %s" % _MUTED)]},
            {"selector": "td", "props": [("text-align", "center"), ("padding", "4px 10px")]},
        ])
    )
    return sty


def ablation_table(oe3: Dict[str, Any]):
    """DataFrame de la ablación de fusión A0–A3 (AUC, F1, Acc por configuración).

    Firma histórica (DataFrame crudo). Para presentación con formato usa
    :func:`ablation_table_styled`.
    """
    import pandas as pd
    meta = {"A0": "Solo imagen", "A1": "+ edad", "A2": "+ sexo", "A3": "+ edad + sexo"}
    rows = []
    for key, cfg in oe3["configs"].items():
        rows.append({
            "Config": key,
            "Metadatos": meta.get(key, ""),
            "AUC": round(cfg["test_auc"], 3),
            "F1": round(cfg["test_f1"], 3),
            "Acc": round(cfg["test_accuracy"], 3),
        })
    return pd.DataFrame(rows).sort_values("Config").reset_index(drop=True)


def ablation_table_styled(oe3: Dict[str, Any], caption: Optional[str] = None):
    """Styler de la ablación A0–A3: 3 decimales, barra en AUC, mejor fila resaltada.

    Devolver como última expresión de la celda para su renderizado con nbconvert.
    """
    df = ablation_table(oe3)
    cap = caption or (
        "Tabla 2. Ablación de fusión tardía de metadatos clínicos (A0–A3) en el conjunto de "
        "prueba (n=102). La fila resaltada es la de mayor AUC; añadir la edad aporta la mayor "
        "mejora respecto a A0 (solo imagen)."
    )
    best_i = int(df["AUC"].astype(float).idxmax())

    def _row_style(row):
        return ["background-color: %s; font-weight: 600;" % _HILITE
                if row.name == best_i else "" for _ in row]

    sty = (
        df.style
        .format({"AUC": "{:.3f}", "F1": "{:.3f}", "Acc": "{:.3f}"})
        .bar(subset=["AUC"], color=_HILITE_EDGE, vmin=0.5, vmax=1.0)
        .apply(_row_style, axis=1)
        .set_caption(cap)
        .hide(axis="index")
        .set_table_styles([
            {"selector": "caption",
             "props": [("caption-side", "top"), ("text-align", "left"),
                       ("font-size", "0.9rem"), ("color", _MUTED),
                       ("padding-bottom", "8px"), ("font-style", "italic")]},
            {"selector": "th",
             "props": [("background-color", "#f1f5f9"), ("color", SLATE),
                       ("font-weight", "600"), ("text-align", "center"),
                       ("border-bottom", "2px solid %s" % _MUTED)]},
            {"selector": "td", "props": [("text-align", "center"), ("padding", "4px 10px")]},
        ])
    )
    return sty


def cv_table(cv: Dict[str, Any], caption: Optional[str] = None):
    """Styler de la validación cruzada: media ± DE por métrica + valores por fold.

    Construye una fila por métrica (AUC, F1, Acc, Precisión, Sensibilidad) con la media,
    la DE, el rango [min, max] y el detalle por fold. Resalta la fila del AUC (estimador
    primario de discriminación). Lee SOLO `cv["aggregate_mean_std"]` y `cv["per_fold"]`.

    Devolver como última expresión de la celda para su renderizado con nbconvert.
    """
    import pandas as pd
    label = {"auc": "AUC", "f1": "F1", "accuracy": "Exactitud",
             "precision": "Precisión", "recall": "Sensibilidad"}
    order = ["auc", "f1", "accuracy", "precision", "recall"]
    agg = cv["aggregate_mean_std"]
    n_folds = cv.get("n_splits", len(cv.get("per_fold", [])))

    rows = []
    for key in order:
        if key not in agg:
            continue
        a = agg[key]
        vals = a.get("values") or [f[key] for f in cv["per_fold"]]
        rows.append({
            "Métrica": label.get(key, key.upper()),
            "Media ± DE": f"{a['mean']:.3f} ± {a['std']:.3f}",
            "Mín.": round(a["min"], 3),
            "Máx.": round(a["max"], 3),
            "Por fold": "  ·  ".join(f"{v:.3f}" for v in vals),
        })
    df = pd.DataFrame(rows)
    cap = caption or (
        f"Tabla 3. Validación cruzada estratificada (K={n_folds}, semilla "
        f"{cv.get('seed', '?')}) sobre el conjunto de desarrollo (n={cv.get('dev_set_size', '?')}). "
        f"Cada fold se entrena de cero; se reportan media ± DE. El holdout de prueba "
        f"(n={cv.get('test_holdout_size', '?')}) NO se utilizó (test_holdout_touched="
        f"{cv.get('test_holdout_touched')})."
    )
    auc_i = next((i for i, r in enumerate(rows) if r["Métrica"] == "AUC"), None)

    def _row_style(row):
        return ["background-color: %s; font-weight: 600;" % _HILITE
                if row.name == auc_i else "" for _ in row]

    sty = (
        df.style
        .apply(_row_style, axis=1)
        .set_caption(cap)
        .hide(axis="index")
        .set_table_styles([
            {"selector": "caption",
             "props": [("caption-side", "top"), ("text-align", "left"),
                       ("font-size", "0.9rem"), ("color", _MUTED),
                       ("padding-bottom", "8px"), ("font-style", "italic")]},
            {"selector": "th",
             "props": [("background-color", "#f1f5f9"), ("color", SLATE),
                       ("font-weight", "600"), ("text-align", "center"),
                       ("border-bottom", "2px solid %s" % _MUTED)]},
            {"selector": "td", "props": [("text-align", "center"), ("padding", "4px 10px")]},
        ])
    )
    return sty
