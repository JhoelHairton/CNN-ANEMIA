"""Estudio de ablacion de fusion tardia (OE3): A0, A1, A2, A3 + McNemar.

Entrena las 4 configuraciones con la MISMA particion y semilla, evalua en test,
y compara con McNemar pareado (correccion Holm). Responde H3:
    - A0 vs A1: contribucion de la edad
    - A0 vs A2: contribucion del genero
    - A0 vs A3: contribucion conjunta
    - A1 vs A3, A2 vs A3: efectos sinergicos

Si ninguna diferencia es significativa, el resultado negativo bien documentado
TAMBIEN es una contribucion (PPI / Analisis Critico): demuestra cuando la fusion
no aporta con este tamano de dataset.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from src.evaluation.stats import holm_correction, mcnemar_mde, mcnemar_pairwise
from src.fusion.data_pipeline import build_fusion_dataset, load_split_images_and_meta
from src.fusion.metadata import (
    ABLATION_CONFIGS,
    build_metadata_matrix,
    compute_metadata_stats,
    metadata_dims,
    save_metadata_contract,
)
from src.fusion.models import build_fusion_model, is_fusion_config
from src.preprocessing.dataset import load_metadata
from src.training.data_pipeline import build_dataset, labels_from_metadata, load_partition_json
from src.training.trainer import (
    TrainingConfig,
    compile_model,
    compute_class_weights,
    train_model,
)
from src.utils import fix_seeds, load_config


@dataclass
class AblationConfigResult:
    """Resultado de una configuracion de ablacion."""

    config: str
    metadata_dims: int
    best_val_auc: float
    test_accuracy: float
    test_auc: float
    test_f1: float
    correct_vector: List[int]  # 1 si acerto cada muestra de test (para McNemar)


def _evaluate_keras(model, images, metadata, labels, is_fusion: bool) -> dict:
    """Evalua un modelo Keras en test. Devuelve metricas + vector de aciertos."""
    from sklearn.metrics import f1_score, roc_auc_score

    x_img = np.stack([img.astype(np.float32) for img in images], axis=0)
    if is_fusion:
        probs = model.predict([x_img, metadata], verbose=0).ravel()
    else:
        probs = model.predict(x_img, verbose=0).ravel()

    y = np.asarray(labels, dtype=int)
    preds = (probs >= 0.5).astype(int)
    correct = (preds == y).astype(int)

    try:
        auc = float(roc_auc_score(y, probs))
    except ValueError:
        auc = float("nan")
    return {
        "accuracy": float((preds == y).mean()),
        "auc": auc,
        "f1": float(f1_score(y, preds, zero_division=0)),
        "correct": correct.tolist(),
    }


def run_ablation(
    config_path: Optional[Path] = None,
    color_space: str = "rgb",
    epochs_override: Optional[int] = None,
) -> dict:
    """Ejecuta el estudio de ablacion completo A0-A3.

    Returns:
        Dict con resultados por config, matriz McNemar, power analysis.
    """
    cfg = load_config(config_path) if config_path else load_config()
    seed = int(cfg["reproducibility"]["seed"])
    fix_seeds(seed)

    target_size = tuple(cfg["preprocessing"]["image_size"])
    dataset_root = Path(cfg["dataset"]["raw_path"])
    csv_path = dataset_root / "metadata.csv"
    partition_path = Path(cfg["dataset"]["partition_file"])
    bs = int(cfg["training"]["batch_size"])

    print("=== OE3: Estudio de ablacion de fusion tardia ===")
    meta = load_metadata(csv_path)
    part = load_partition_json(partition_path)

    # Stats de metadata SOBRE EL TRAIN (contrato Kotlin)
    stats = compute_metadata_stats(meta.df, part["train"])
    contract_path = save_metadata_contract(stats, "data/processed/metadata_contract.json")
    print(f"Metadata stats (train): age_mean={stats.age_mean}, age_std={stats.age_std}")
    print(f"Contrato guardado: {contract_path}")

    y_train = labels_from_metadata(meta.df, part["train"])
    y_val = labels_from_metadata(meta.df, part["val"])
    y_test = labels_from_metadata(meta.df, part["test"])
    train_paths = [str(dataset_root / p) for p in part["train"]]
    val_paths = [str(dataset_root / p) for p in part["val"]]

    # A12: reponderacion 'balanced' (solo y_train) compartida por las 4 configs,
    # para una comparacion justa A0-A3 bajo el mismo desbalance ~60%.
    class_weight = compute_class_weights(y_train)
    print(f"class_weight (balanced, solo y_train): {class_weight}")

    # Imagenes de test en memoria (compartidas por todas las configs)
    test_meta_full = build_metadata_matrix(meta.df, part["test"], "A3", stats)
    test_images, _ = load_split_images_and_meta(
        part["test"], test_meta_full, target_size, color_space, dataset_root
    )

    results: Dict[str, AblationConfigResult] = {}
    tcfg = TrainingConfig(
        epochs_max=epochs_override or int(cfg["training"]["epochs_max"]),
        batch_size=bs,
        learning_rate=float(cfg["training"]["optimizer"]["learning_rate"]),
        early_stopping_patience=int(cfg["training"]["early_stopping"]["patience"]),
        seed=seed,
    )

    for config in ("A0", "A1", "A2", "A3"):
        print(f"\n--- Config {config} (metadata dims={metadata_dims(config)}) ---")
        fix_seeds(seed)  # misma inicializacion por config (comparacion justa)
        model = build_fusion_model(config, input_shape=(*target_size, 3))
        compile_model(model, learning_rate=tcfg.learning_rate)

        fusion = is_fusion_config(config)
        if fusion:
            meta_train = build_metadata_matrix(meta.df, part["train"], config, stats)
            meta_val = build_metadata_matrix(meta.df, part["val"], config, stats)
            train_ds = build_fusion_dataset(
                train_paths, meta_train, y_train, target_size=target_size,
                batch_size=bs, shuffle=True, color_space=color_space, seed=seed,
            )
            val_ds = build_fusion_dataset(
                val_paths, meta_val, y_val, target_size=target_size,
                batch_size=bs, color_space=color_space,
            )
        else:
            train_ds = build_dataset(
                train_paths, y_train, target_size=target_size, batch_size=bs,
                shuffle=True, color_space=color_space, seed=seed,
            )
            val_ds = build_dataset(
                val_paths, y_val, target_size=target_size, batch_size=bs,
                color_space=color_space,
            )

        tr = train_model(model, train_ds, val_ds, run_name=f"fusion_{config}_{color_space}",
                         config=tcfg, enable_tensorboard=False, class_weight=class_weight)

        # train_model usa EarlyStopping(restore_best_weights=True): el objeto `model`
        # en memoria ya tiene los pesos del mejor epoch (no hace falta recargar el .h5).
        test_meta = build_metadata_matrix(meta.df, part["test"], config, stats) if fusion else None
        ev = _evaluate_keras(model, test_images, test_meta, y_test, fusion)
        results[config] = AblationConfigResult(
            config=config,
            metadata_dims=metadata_dims(config),
            best_val_auc=tr.best_val_metric,
            test_accuracy=round(ev["accuracy"], 4),
            test_auc=round(ev["auc"], 4),
            test_f1=round(ev["f1"], 4),
            correct_vector=ev["correct"],
        )
        print(f"  val_auc={tr.best_val_metric:.4f} | test_acc={ev['accuracy']:.4f} "
              f"| test_auc={ev['auc']:.4f}")

    # McNemar pareado entre pares de interes
    pairs = [("A0", "A1"), ("A0", "A2"), ("A0", "A3"), ("A1", "A3"), ("A2", "A3")]
    mcnemar_raw = []
    pvals = []
    for a, b in pairs:
        r = mcnemar_pairwise(
            results[a].correct_vector, results[b].correct_vector, model_a=a, model_b=b
        )
        mcnemar_raw.append(r)
        pvals.append(r.pvalue)

    reject, pvals_holm = holm_correction(pvals, alpha=0.05)
    power = mcnemar_mde(n_total=len(y_test), alpha=0.05, power=0.80)

    mcnemar_table = []
    for r, p_holm, rej in zip(mcnemar_raw, pvals_holm, reject):
        mcnemar_table.append({
            "comparison": f"{r.model_a} vs {r.model_b}",
            "discordance_a_better": r.n01,
            "discordance_b_better": r.n10,
            "pvalue_raw": round(r.pvalue, 4),
            "pvalue_holm": round(p_holm, 4),
            "significant_holm": bool(rej),
        })

    summary = {
        "color_space": color_space,
        "seed": seed,
        "metadata_stats": stats.to_dict(),
        "configs": {k: asdict(v) for k, v in results.items()},
        "mcnemar": mcnemar_table,
        "power_analysis": power,
    }
    # Quitar los vectores largos del JSON resumen (quedan en configs)
    out_dir = Path("results/reports")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"oe3_ablation_{color_space}.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Impresion legible
    print("\n=== Tabla de ablacion (test) ===")
    print(f"{'Config':6s} {'dims':>4s} {'val_auc':>8s} {'acc':>7s} {'auc':>7s} {'f1':>7s}")
    for c in ("A0", "A1", "A2", "A3"):
        r = results[c]
        print(f"{c:6s} {r.metadata_dims:>4d} {r.best_val_auc:>8.4f} "
              f"{r.test_accuracy:>7.4f} {r.test_auc:>7.4f} {r.test_f1:>7.4f}")

    print("\n=== McNemar pareado (Holm) ===")
    for row in mcnemar_table:
        sig = "SIG" if row["significant_holm"] else "ns"
        print(f"{row['comparison']:12s} p_raw={row['pvalue_raw']:.4f} "
              f"p_holm={row['pvalue_holm']:.4f} [{sig}]")

    print(f"\nPower: {power['note']}")
    print(f"\nResultados: {out_path}")
    return summary
