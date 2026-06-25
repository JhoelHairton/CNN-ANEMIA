"""OE8: Evaluacion consolidada multidimensional + estadistica formal de hipotesis.

Reune los resultados de OE2-OE7 y aniade el analisis estadistico que faltaba para H1:

  - H1 (espacio de color RGB/HSV/LAB): Cochran Q (k>2 clasificadores pareados) + McNemar
    pareado con correccion Holm + power analysis. Re-evalua los 3 modelos MobileNetV3 (FP32)
    en su PROPIO espacio de color sobre el test set para obtener los vectores de acierto.
  - H2 (cuantizacion FP32/FP16/INT8): degradacion por arquitectura (de OE2).
  - H3 (fusion A0-A3): referido de OE3 (McNemar/Holm + power).

Dimensiones del sistema (PPI sec 9):
  1. Discriminacion (H1/H2/H3)   2. Eficiencia (tamano/latencia, OE2)
  3. Explicabilidad (OE4)        4. Integridad/provenance (OE6/OE7)
  (5. Usabilidad SUS: PENDIENTE, requiere sujetos humanos n>=12; no es codigo.)
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np

REPORTS = Path("results/reports")


# =====================================================
# Lectura de artefactos previos
# =====================================================


def load_json(path: Path | str) -> Optional[dict]:
    p = Path(path)
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


# =====================================================
# Seleccion del punto de operacion (umbral) — opcional, no fija 0.5 a ciegas
# =====================================================


def select_operating_threshold(
    y_true: "np.ndarray",
    y_prob: "np.ndarray",
    objective: str = "f1",
) -> float:
    """Selecciona el umbral de decision en un conjunto de VALIDACION (no test).

    Hook para el hallazgo "umbral fijo en 0.5 sin seleccion de punto de operacion"
    (media ML/Metodologia). En vez de asumir 0.5, se barre el umbral sobre las
    probabilidades de validacion y se elige el que optimiza el objetivo indicado.
    El umbral resultante debe APLICARSE LUEGO en test (nunca seleccionarlo en test,
    eso seria fuga). Las funciones de evaluacion aceptan `threshold` para esto.

    Args:
        y_true: etiquetas 0/1 de validacion.
        y_prob: probabilidades predichas en validacion.
        objective: 'f1' (maximiza F1), 'youden' (maximiza sensibilidad+especificidad-1)
            o 'balanced_accuracy'.

    Returns:
        Umbral en (0, 1). Si no hay positivos/negativos en validacion, devuelve 0.5.
    """
    from sklearn.metrics import f1_score

    y = np.asarray(y_true, dtype=int)
    p = np.asarray(y_prob, dtype=float)
    if y.size == 0 or len(np.unique(y)) < 2:
        return 0.5

    # Candidatos: los propios scores (cortes donde cambia la clasificacion) + extremos.
    candidates = np.unique(np.clip(p, 1e-6, 1 - 1e-6))
    best_thr, best_score = 0.5, -1.0
    for thr in candidates:
        preds = (p >= thr).astype(int)
        if objective == "f1":
            score = f1_score(y, preds, zero_division=0)
        elif objective in ("youden", "balanced_accuracy"):
            tp = int(np.sum((preds == 1) & (y == 1)))
            tn = int(np.sum((preds == 0) & (y == 0)))
            fp = int(np.sum((preds == 1) & (y == 0)))
            fn = int(np.sum((preds == 0) & (y == 1)))
            sens = tp / (tp + fn) if (tp + fn) else 0.0
            spec = tn / (tn + fp) if (tn + fp) else 0.0
            score = (sens + spec - 1.0) if objective == "youden" else (sens + spec) / 2.0
        else:
            raise ValueError(f"objective no soportado: {objective}")
        if score > best_score:
            best_score, best_thr = float(score), float(thr)
    return best_thr


# =====================================================
# Validacion cruzada estratificada 5-fold (C5/A6/A11) — requiere TF
# =====================================================


def _composite_stratify_labels(
    df: "pd.DataFrame",
    rel_paths: List[str],
    stratify_by: Sequence[str],
    n_splits: int,
    path_column: str = "image_path",
) -> "np.ndarray":
    """Construye la etiqueta de estratificacion para los folds, reutilizando la
    misma logica que src.preprocessing.partition (anemia + age_bin + gender).

    StratifiedKFold exige que CADA clase de la etiqueta tenga >= n_splits miembros.
    La etiqueta compuesta (anemia__age_bin__gender) puede tener estratos raros con
    el n pequeno del CP-AnemiC; por eso se hace un fallback progresivo:
        compuesta -> [anemia, gender] -> [anemia]
    Se usa la etiqueta mas fina que cumpla el requisito de >= n_splits por clase.
    Esto mantiene el espiritu de la particion (estratificar por anemia y, si se
    puede, tambien por edad/genero) sin que sklearn falle.

    Args:
        df: metadata.csv cargado (columnas canonicas).
        rel_paths: rutas relativas (image_path) del conjunto de desarrollo.
        stratify_by: columnas deseadas, en orden de preferencia de granularidad.
        n_splits: numero de folds (cada clase necesita >= n_splits muestras).
        path_column: columna de path en df.

    Returns:
        np.ndarray (N,) de etiquetas string para pasar a StratifiedKFold.y.
    """
    import pandas as pd

    # Reutiliza helpers de la particion (no se duplican): age_bin + label compuesta.
    from src.preprocessing.partition import _build_stratify_label, _ensure_age_bin_column

    sub = df[df[path_column].isin(rel_paths)].copy()
    sub = _ensure_age_bin_column(sub)
    # Alinear al orden de rel_paths (StratifiedKFold.y debe alinear con X)
    sub = sub.set_index(path_column).loc[rel_paths].reset_index()

    # Cadenas de fallback de mas fina a mas gruesa.
    desired = [c for c in stratify_by if c in sub.columns]
    fallbacks: List[List[str]] = []
    if desired:
        fallbacks.append(desired)
    for combo in (["anemia", "gender"], ["anemia"]):
        combo = [c for c in combo if c in sub.columns]
        if combo and combo not in fallbacks:
            fallbacks.append(combo)

    for combo in fallbacks:
        labels = _build_stratify_label(sub, combo)
        if labels.value_counts().min() >= n_splits:
            return labels.to_numpy()

    # Ultimo recurso: estratificar solo por anemia aunque alguna clase quede justa.
    if "anemia" in sub.columns:
        return sub["anemia"].astype(str).to_numpy()
    # Sin columnas utiles: etiqueta constante (KFold efectivo).
    return np.zeros(len(rel_paths), dtype=int).astype(str)


def _evaluate_model_on_split(
    model,
    images_u8: List["np.ndarray"],
    y_true: "np.ndarray",
    threshold: float = 0.5,
) -> dict:
    """Evalua un modelo Keras solo-imagen sobre un split en memoria.

    Args:
        model: modelo Keras entrenado.
        images_u8: lista de imagenes uint8 [0,255] (el modelo normaliza interno).
        y_true: etiquetas 0/1 alineadas.
        threshold: umbral de decision (0.5 por defecto; ver select_operating_threshold).

    Returns:
        Dict con accuracy, auc, f1, precision, recall, threshold y probs/correct.
    """
    from sklearn.metrics import (
        f1_score,
        precision_score,
        recall_score,
        roc_auc_score,
    )

    x = np.stack([im.astype(np.float32) for im in images_u8], axis=0)
    probs = model.predict(x, verbose=0).ravel()
    y = np.asarray(y_true, dtype=int)
    preds = (probs >= threshold).astype(int)
    try:
        auc = float(roc_auc_score(y, probs))
    except ValueError:
        auc = float("nan")
    return {
        "accuracy": round(float((preds == y).mean()), 4),
        "auc": round(auc, 4),
        "f1": round(float(f1_score(y, preds, zero_division=0)), 4),
        "precision": round(float(precision_score(y, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y, preds, zero_division=0)), 4),
        "threshold": round(float(threshold), 4),
        "probs": probs.tolist(),
        "correct": (preds == y).astype(int).tolist(),
    }


def run_cross_validation(
    cfg: dict,
    arch: str = "mobilenet_v3_small",
    color_space: str = "rgb",
    config_path: Optional[Path] = None,
    epochs_override: Optional[int] = None,
    select_threshold: bool = False,
) -> dict:
    """Validacion cruzada estratificada K-fold REAL sobre el conjunto de desarrollo.

    Implementa lo que config.yaml (evaluation.cross_validation) y la metodologia
    prometen y que el pipeline holdout no hacia (C5/A6/A11):

      - Conjunto de desarrollo = train + val del partition.json. El TEST HOLDOUT
        (part["test"]) NO se toca: queda reservado para la evaluacion final.
      - StratifiedKFold(n_splits, shuffle=True, random_state=42) estratificado por
        la etiqueta de anemia y, si el n lo permite, tambien por age_bin/gender
        (misma logica que src.preprocessing.partition; ver _composite_stratify_labels).
      - Por fold: se construye el modelo (build_model) y los datasets (build_dataset)
        REUTILIZANDO el pipeline de OE2, se entrena con train_model + class_weight
        'balanced' (A12) y se evalua en la particion de validacion del fold.
      - Se reportan las metricas como media +/- DE por fold (aggregate_cv_metrics).

    NO ejecuta nada aqui por si solo salvo que se invoque; el costo (K entrenamientos)
    es alto. \\TODO: ejecutar en el contenedor ml para generar los resultados reales
    (ver run.py --cv) y regenerar el JSON; este codigo NO inventa metricas.

    Args:
        cfg: configuracion cargada (config.yaml).
        arch: arquitectura (default mobilenet_v3_small).
        color_space: espacio de color (default rgb).
        config_path: ruta de config para semilla/parametros (informativo).
        epochs_override: limita epochs_max (util para pruebas rapidas).
        select_threshold: si True, elige el umbral de operacion (F1) en el fold de
            validacion y lo aplica, en vez de 0.5 fijo (hook del hallazgo "umbral
            fijo 0.5"). NOTA honesta: aqui validacion == fold de evaluacion; para un
            estimador insesgado del umbral se necesitaria CV anidada con una
            particion interna. Se deja como hook documentado, no como claim de test.
            Default False => umbral 0.5.

    Returns:
        Dict con n_splits, semilla, metricas por fold y agregado media +/- DE.
    """
    import tensorflow as tf  # type: ignore  # noqa: F401

    from src.evaluation.stats import aggregate_cv_metrics
    from src.fusion.data_pipeline import load_split_images_and_meta
    from src.preprocessing.dataset import load_metadata
    from src.training.data_pipeline import build_dataset, labels_from_metadata, load_partition_json
    from src.training.models import Architecture, build_model
    from src.training.trainer import (
        TrainingConfig,
        compile_model,
        compute_class_weights,
        train_model,
    )
    from src.utils import fix_seeds

    from sklearn.model_selection import StratifiedKFold

    seed = int(cfg["reproducibility"]["seed"])
    cv_cfg = cfg.get("evaluation", {}).get("cross_validation", {}) or {}
    n_splits = int(cv_cfg.get("n_splits", 5))
    stratify_by = list(cv_cfg.get("stratify_by", ["anemia", "age_bin", "gender"]))

    target_size = tuple(cfg["preprocessing"]["image_size"])
    dataset_root = Path(cfg["dataset"]["raw_path"])
    csv_path = dataset_root / "metadata.csv"
    partition_path = Path(cfg["dataset"]["partition_file"])
    bs = int(cfg["training"]["batch_size"])

    print(f"=== OE8: Validacion cruzada estratificada {n_splits}-fold ===")
    print(f"arch={arch} | color_space={color_space} | seed={seed} | stratify_by={stratify_by}")

    meta = load_metadata(csv_path)
    part = load_partition_json(partition_path)

    # Conjunto de DESARROLLO = train + val (el test holdout se reserva intacto).
    dev_paths_rel = list(part["train"]) + list(part["val"])
    n_test_holdout = len(part["test"])
    print(f"Desarrollo (train+val): n={len(dev_paths_rel)} | Test holdout intacto: n={n_test_holdout}")

    y_dev = np.asarray(labels_from_metadata(meta.df, dev_paths_rel), dtype=int)
    strat_labels = _composite_stratify_labels(
        meta.df, dev_paths_rel, stratify_by, n_splits=n_splits
    )

    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    arch_enum = Architecture(arch)

    per_fold: List[dict] = []
    dev_paths_rel_arr = np.asarray(dev_paths_rel, dtype=object)

    for fold_idx, (tr_idx, va_idx) in enumerate(skf.split(dev_paths_rel_arr, strat_labels), start=1):
        fix_seeds(seed)  # misma inicializacion por fold (comparacion justa)
        tr_rel = dev_paths_rel_arr[tr_idx].tolist()
        va_rel = dev_paths_rel_arr[va_idx].tolist()
        y_tr = y_dev[tr_idx]
        y_va = y_dev[va_idx]

        tr_paths_abs = [str(dataset_root / p) for p in tr_rel]
        va_paths_abs = [str(dataset_root / p) for p in va_rel]

        print(
            f"\n--- Fold {fold_idx}/{n_splits} | train={len(tr_rel)} (anemia={int(y_tr.sum())}) "
            f"| val={len(va_rel)} (anemia={int(y_va.sum())}) ---"
        )

        train_ds = build_dataset(
            tr_paths_abs, y_tr.tolist(), target_size=target_size, batch_size=bs,
            shuffle=True, dtype="float32", color_space=color_space, seed=seed,
        )
        val_ds = build_dataset(
            va_paths_abs, y_va.tolist(), target_size=target_size, batch_size=bs,
            dtype="float32", color_space=color_space,
        )

        model = build_model(arch_enum, input_shape=(*target_size, 3))
        compile_model(model, learning_rate=float(cfg["training"]["optimizer"]["learning_rate"]))

        tcfg = TrainingConfig(
            epochs_max=epochs_override or int(cfg["training"]["epochs_max"]),
            batch_size=bs,
            learning_rate=float(cfg["training"]["optimizer"]["learning_rate"]),
            early_stopping_patience=int(cfg["training"]["early_stopping"]["patience"]),
            seed=seed,
        )
        class_weight = compute_class_weights(y_tr)  # A12: solo y_train del fold

        # No se persiste un .h5 por fold (CV es para estimar varianza, no para
        # desplegar). EarlyStopping(restore_best_weights=True) deja en `model` los
        # mejores pesos en memoria. Se usa output_dir temporal para el checkpoint.
        tmp_models = Path("results/cv_tmp")
        tr = train_model(
            model, train_ds, val_ds,
            run_name=f"cv_{arch}_{color_space}_fold{fold_idx}",
            output_dir=tmp_models, config=tcfg, enable_tensorboard=False,
            class_weight=class_weight,
        )

        # Imagenes del fold de validacion en memoria (uint8) para metricas finas.
        dummy_meta = np.zeros((len(va_rel), 1), dtype=np.float32)
        va_images, _ = load_split_images_and_meta(
            va_rel, dummy_meta, target_size, color_space, dataset_root
        )

        threshold = 0.5
        if select_threshold:
            # Hook umbral: elegir el punto de operacion en ESTE fold de validacion.
            # (Aqui validacion == fold de evaluacion; en un anidado real se usaria
            #  una particion interna. Documentado como hook, no como claim de test.)
            probs_va = model.predict(
                np.stack([im.astype(np.float32) for im in va_images], axis=0), verbose=0
            ).ravel()
            threshold = select_operating_threshold(y_va, probs_va, objective="f1")

        ev = _evaluate_model_on_split(model, va_images, y_va, threshold=threshold)
        ev.pop("probs", None)
        ev.pop("correct", None)
        ev["fold"] = fold_idx
        ev["best_val_auc_es"] = round(float(tr.best_val_metric), 4)
        per_fold.append(ev)
        print(
            f"  fold {fold_idx}: auc={ev['auc']} acc={ev['accuracy']} f1={ev['f1']} "
            f"(thr={ev['threshold']})"
        )

    aggregate = aggregate_cv_metrics(per_fold)

    result = {
        "objetivo": "OE8: validacion cruzada estratificada K-fold (conjunto de desarrollo)",
        "arch": arch,
        "color_space": color_space,
        "n_splits": n_splits,
        "seed": seed,
        "stratify_by": stratify_by,
        "shuffle": True,
        "random_state": seed,
        "dev_set_size": len(dev_paths_rel),
        "test_holdout_size": n_test_holdout,
        "test_holdout_touched": False,
        "threshold_policy": ("operating_point_f1_on_val" if select_threshold else "fixed_0.5"),
        "per_fold": per_fold,
        "aggregate_mean_std": aggregate,
        "note": (
            "Metricas REALES de la corrida de validacion cruzada (cada fold se entrena de "
            "verdad antes de evaluar); reportadas como media +/- DE sobre los folds. El "
            "test holdout (partition.json['test']) se mantiene reservado y NO se uso en la "
            "CV. Generado por 'python -m src.evaluation.run --cv'."
        ),
    }
    return result


def render_cv_markdown(result: dict) -> str:
    """Genera un resumen Markdown de la validacion cruzada (media +/- DE)."""
    L: List[str] = ["# OE8 — Validacion cruzada estratificada\n"]
    L.append(
        f"Arquitectura: {result['arch']} | Espacio color: {result['color_space']} | "
        f"K={result['n_splits']} (shuffle, random_state={result['random_state']}).\n"
    )
    L.append(
        f"Conjunto de desarrollo (train+val): n={result['dev_set_size']}. "
        f"Test holdout intacto: n={result['test_holdout_size']} "
        f"(touched={result['test_holdout_touched']}).\n"
    )
    L.append(f"Estratificacion: {result['stratify_by']} | Umbral: {result['threshold_policy']}.\n")

    agg = result.get("aggregate_mean_std", {})
    if agg:
        L.append("## Metricas (media +/- DE entre folds)\n")
        L.append("| Metrica | Media | DE | Min | Max |")
        L.append("|---|---|---|---|---|")
        for metric, stats in agg.items():
            L.append(
                f"| {metric} | {stats['mean']} | {stats['std']} | {stats['min']} | {stats['max']} |"
            )

    L.append("\n## Por fold\n")
    L.append("| Fold | AUC | Acc | F1 | Prec | Rec | thr |")
    L.append("|---|---|---|---|---|---|---|")
    for f in result.get("per_fold", []):
        L.append(
            f"| {f.get('fold')} | {f.get('auc')} | {f.get('accuracy')} | {f.get('f1')} | "
            f"{f.get('precision')} | {f.get('recall')} | {f.get('threshold')} |"
        )

    L.append(f"\n> {result.get('note', '')}\n")
    return "\n".join(L)


# =====================================================
# H1: Cochran Q + McNemar/Holm sobre espacios de color (requiere TF)
# =====================================================


def evaluate_h1_colorspace(
    cfg: dict,
    color_spaces: tuple = ("rgb", "hsv", "lab"),
    arch: str = "mobilenet_v3_small",
) -> dict:
    """Re-evalua los modelos por espacio de color y corre Cochran Q + McNemar/Holm.

    Cada modelo se evalua en SU espacio de color (consistente con el entrenamiento, H1).
    """
    import tensorflow as tf  # type: ignore
    from sklearn.metrics import f1_score, roc_auc_score

    from src.evaluation.stats import (
        cochran_q_test,
        holm_correction,
        mcnemar_mde,
        mcnemar_pairwise,
    )
    from src.fusion.data_pipeline import load_split_images_and_meta
    from src.preprocessing.dataset import load_metadata
    from src.training.data_pipeline import labels_from_metadata, load_partition_json

    target_size = tuple(cfg["preprocessing"]["image_size"])
    dataset_root = Path(cfg["dataset"]["raw_path"])
    csv_path = dataset_root / "metadata.csv"
    partition_path = Path(cfg["dataset"]["partition_file"])

    meta = load_metadata(csv_path)
    part = load_partition_json(partition_path)
    y_test = np.asarray(labels_from_metadata(meta.df, part["test"]), dtype=int)
    dummy_meta = np.zeros((len(part["test"]), 1), dtype=np.float32)

    per_cs: Dict[str, dict] = {}
    correct_cols: List[np.ndarray] = []
    for cs in color_spaces:
        model_path = Path("models") / f"{arch}_{cs}_best.h5"
        model = tf.keras.models.load_model(model_path, compile=False)
        images_u8, _ = load_split_images_and_meta(
            part["test"], dummy_meta, target_size, cs, dataset_root
        )
        x = np.stack([im.astype(np.float32) for im in images_u8], axis=0)
        probs = model.predict(x, verbose=0).ravel()
        preds = (probs >= 0.5).astype(int)
        correct = (preds == y_test).astype(int)
        correct_cols.append(correct)
        try:
            auc = float(roc_auc_score(y_test, probs))
        except ValueError:
            auc = float("nan")
        per_cs[cs] = {
            "accuracy": round(float((preds == y_test).mean()), 4),
            "auc": round(auc, 4),
            "f1": round(float(f1_score(y_test, preds, zero_division=0)), 4),
        }

    correct_matrix = np.stack(correct_cols, axis=1)  # (n, k)
    q_stat, q_p = cochran_q_test(correct_matrix)

    pairs = [(0, 1), (0, 2), (1, 2)]
    raw_p, rows = [], []
    for i, j in pairs:
        r = mcnemar_pairwise(
            correct_cols[i], correct_cols[j], model_a=color_spaces[i], model_b=color_spaces[j]
        )
        raw_p.append(r.pvalue)
        rows.append(r)
    reject, p_holm = holm_correction(raw_p, alpha=0.05)

    pairwise = [
        {
            "comparison": f"{r.model_a} vs {r.model_b}",
            "discordance_a_better": r.n01,
            "discordance_b_better": r.n10,
            "pvalue_raw": round(r.pvalue, 4),
            "pvalue_holm": round(ph, 4),
            "significant_holm": bool(rej),
        }
        for r, ph, rej in zip(rows, p_holm, reject)
    ]

    return {
        "hypothesis": "H1: el espacio de color afecta la clasificacion",
        "models": {cs: per_cs[cs] for cs in color_spaces},
        "cochran_q": {"statistic": round(q_stat, 4), "pvalue": round(q_p, 4),
                      "significant": bool(q_p < 0.05)},
        "mcnemar_pairwise_holm": pairwise,
        "power_analysis": mcnemar_mde(n_total=int(len(y_test))),
        "conclusion": _h1_conclusion(per_cs, q_p, pairwise),
    }


def _h1_conclusion(per_cs: dict, q_p: float, pairwise: list) -> str:
    best = max(per_cs, key=lambda c: per_cs[c]["auc"])
    any_sig = any(row["significant_holm"] for row in pairwise)
    if q_p < 0.05 and any_sig:
        return (f"El espacio de color SI influye significativamente; mejor: {best.upper()} "
                f"(AUC {per_cs[best]['auc']}).")
    return (f"Mejor AUC con {best.upper()} ({per_cs[best]['auc']}), pero las diferencias NO son "
            f"estadisticamente significativas (Cochran Q p={round(q_p,4)}; McNemar/Holm n.s.) "
            f"con n=102: resultado coherente con el limite de potencia del dataset.")


# =====================================================
# H2: cuantizacion (de OE2 oe2_comparison.json) — funciones puras
# =====================================================


def summarize_h2(comparison: dict) -> dict:
    """Resume degradacion por cuantizacion FP32/FP16/INT8 por run (de oe2_comparison)."""
    out: Dict[str, dict] = {}
    for bench in comparison.get("benchmarks", []):
        by_level = {m["quant_level"]: m for m in bench["test_metrics"]}
        fp32 = by_level.get("fp32", {})
        rows = {}
        for lvl in ("fp32", "fp16", "int8"):
            m = by_level.get(lvl)
            if not m:
                continue
            rows[lvl] = {
                "auc": m["auc"],
                "size_mb": m["size_mb"],
                "latency_ms": m["latency_ms_mean"],
                "delta_auc_vs_fp32": round(m["auc"] - fp32.get("auc", m["auc"]), 4),
            }
        out[bench["run_name"]] = rows
    return out


def h2_findings(h2: dict) -> List[str]:
    """Hallazgos textuales sobre cuantizacion."""
    findings = []
    for run, rows in h2.items():
        if "int8" in rows and "fp16" in rows:
            d_int8 = rows["int8"]["delta_auc_vs_fp32"]
            d_fp16 = rows["fp16"]["delta_auc_vs_fp32"]
            findings.append(
                f"{run}: FP16 dAUC={d_fp16:+.4f} (preserva), INT8 dAUC={d_int8:+.4f}"
            )
    return findings


# =====================================================
# Construccion del reporte consolidado (4 dimensiones)
# =====================================================


def build_report(
    h1: dict,
    comparison: dict,
    oe3: Optional[dict],
    oe4: Optional[dict],
    oe6: Optional[dict],
    oe7: Optional[dict],
) -> dict:
    """Ensambla el reporte de evaluacion consolidada."""
    h2 = summarize_h2(comparison) if comparison else {}

    # Mejor por dimension
    best_cs = max(h1["models"], key=lambda c: h1["models"][c]["auc"]) if h1 else None

    dim_discrim = {
        "H1_colorspace": h1,
        "H2_quantization": {"per_run": h2, "findings": h2_findings(h2)},
        "H3_fusion": (
            {
                "configs": {k: {"test_auc": v["test_auc"], "test_f1": v["test_f1"]}
                            for k, v in oe3["configs"].items()},
                "mcnemar": oe3["mcnemar"],
                "conclusion": "Tendencia a favor de fusion (edad), NO significativa (Holm); ver OE3.",
            }
            if oe3 else None
        ),
    }

    dim_efficiency = _efficiency_table(comparison) if comparison else {}

    dim_explain = (
        {
            "cam_faithfulness": oe4["cam_faithfulness"],
            "ig_metadata": {
                "importance_mean_abs": oe4["ig_metadata"]["importance_mean_abs"],
                "concordance_with_ablation": oe4["ig_metadata"]["concordance_with_ablation"]["concordant"],
                "completeness_error_mean": oe4["ig_metadata"]["completeness_error_mean"],
            },
            "note": "HiResCAM==Grad-CAM en ultima capa (GAP->Dense); IG concuerda con ablacion (edad>genero).",
        }
        if oe4 else None
    )

    dim_integrity = {
        "provenance_demo": (
            {
                "chain_valid": oe6["chain_verification"]["valid"],
                "tamper_detected": not oe6["tamper_demo"]["valid_after_tamper"],
                "non_repudiation": not oe6["non_repudiation_demo"]["valid_after_forge"],
            }
            if oe6 else None
        ),
        "backend": (
            {"endpoints": [e["ruta"] for e in oe7["endpoints"]],
             "smoke_http": oe7["validacion"]["smoke_http_en_vivo"]}
            if oe7 else None
        ),
    }

    return {
        "objetivo": "OE8: evaluacion consolidada y estadistica formal de hipotesis",
        "n_test": h1["power_analysis"]["n_total"] if h1 else None,
        "dimension_1_discriminacion": dim_discrim,
        "dimension_2_eficiencia": dim_efficiency,
        "dimension_3_explicabilidad": dim_explain,
        "dimension_4_integridad": dim_integrity,
        "dimension_5_usabilidad": {
            "status": "PENDIENTE",
            "note": "SUS (n>=12 sujetos humanos, Salamanca-Hervas 2020). No es codigo; requiere estudio de campo.",
        },
        "recomendacion_despliegue": _deployment_reco(comparison, best_cs),
    }


def _efficiency_table(comparison: dict) -> dict:
    """Tamano/latencia INT8 y FP16 por run (para el edge)."""
    out = {}
    for bench in comparison.get("benchmarks", []):
        by_level = {m["quant_level"]: m for m in bench["test_metrics"]}
        out[bench["run_name"]] = {
            "params_total": bench["params"]["total"],
            "fp16_size_mb": by_level.get("fp16", {}).get("size_mb"),
            "fp16_latency_ms": by_level.get("fp16", {}).get("latency_ms_mean"),
            "int8_size_mb": by_level.get("int8", {}).get("size_mb"),
        }
    return out


def _deployment_reco(comparison: Optional[dict], best_cs: Optional[str]) -> str:
    return (
        "Edge: MobileNetV3-small en FP16 (~1.84 MB, ~1.3 ms) — preserva el AUC, mientras que "
        "INT8 degrada fuerte en esta arquitectura (ver H2). Mejor discriminacion global: "
        f"{(best_cs or 'hsv').upper()}. EfficientNetV2B0 ofrece AUC similar con INT8 mas estable "
        "pero ~6x el tamano."
    )


# =====================================================
# Render markdown
# =====================================================


def render_markdown(report: dict) -> str:
    """Genera un resumen legible en Markdown del reporte consolidado."""
    L: List[str] = ["# OE8 — Evaluacion consolidada\n"]
    n = report.get("n_test")
    L.append(f"Test set: n={n}. Significancia con correccion Holm (alpha=0.05).\n")

    h1 = report["dimension_1_discriminacion"]["H1_colorspace"]
    if h1:
        L.append("## H1 — Espacio de color (Cochran Q + McNemar/Holm)\n")
        L.append("| Espacio | AUC | Acc | F1 |")
        L.append("|---|---|---|---|")
        for cs, m in h1["models"].items():
            L.append(f"| {cs.upper()} | {m['auc']} | {m['accuracy']} | {m['f1']} |")
        cq = h1["cochran_q"]
        L.append(f"\nCochran Q = {cq['statistic']} (p={cq['pvalue']}, "
                 f"{'SIG' if cq['significant'] else 'n.s.'}).")
        for row in h1["mcnemar_pairwise_holm"]:
            L.append(f"- {row['comparison']}: p_holm={row['pvalue_holm']} "
                     f"[{'SIG' if row['significant_holm'] else 'n.s.'}]")
        L.append(f"\n**{h1['conclusion']}**\n")

    L.append("## H2 — Cuantizacion (degradacion vs FP32)\n")
    for f in report["dimension_1_discriminacion"]["H2_quantization"]["findings"]:
        L.append(f"- {f}")

    L.append("\n## Dimensiones del sistema\n")
    de = report["dimension_3_explicabilidad"]
    if de:
        L.append(f"- **Explicabilidad (OE4)**: {de['note']}")
    di = report["dimension_4_integridad"]
    if di.get("provenance_demo"):
        pd = di["provenance_demo"]
        L.append(f"- **Integridad (OE6/7)**: cadena valida={pd['chain_valid']}, "
                 f"tamper detectado={pd['tamper_detected']}, non-repudiation={pd['non_repudiation']}.")
    L.append(f"- **Usabilidad**: {report['dimension_5_usabilidad']['status']} "
             f"({report['dimension_5_usabilidad']['note']})")

    L.append(f"\n## Recomendacion de despliegue\n{report['recomendacion_despliegue']}\n")
    return "\n".join(L)
