"""CLI orquestador de OE4: XAI sobre el clasificador de anemia.

Genera, sobre el test set:
    - HiResCAM y Grad-CAM (comparacion) del modelo solo-imagen -> paneles PNG.
    - Metricas de fidelidad deletion/insertion AUC + sparseness (HiResCAM vs Grad-CAM).
    - Integrated Gradients sobre la metadata del modelo de fusion A3 (edad vs genero),
      con verificacion de completeness y concordancia con la ablacion OE3 (ADR 0006).

Uso:
    docker compose exec ml python -m src.xai.run --color-space rgb --n-panels 8

Genera:
    results/figures/xai/xai_<cs>_<i>.png
    results/reports/oe4_xai_<cs>.json

Modelos requeridos (de OE2/OE3):
    models/mobilenet_v3_small_<cs>_best.h5   (CAM, solo imagen)
    models/fusion_A3_<cs>_best.h5            (IG, imagen + metadata)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import tensorflow as tf  # type: ignore

from src.fusion.data_pipeline import load_split_images_and_meta
from src.fusion.metadata import MetadataStats, build_metadata_matrix
from src.preprocessing.dataset import load_metadata
from src.training.data_pipeline import labels_from_metadata, load_partition_json
from src.xai.cam import build_grad_model, explain_cam
from src.xai.integrated_gradients import (
    aggregate_attributions,
    completeness_error,
    concordance_with_ablation,
    integrated_gradients_batch,
)
from src.xai.metrics import aggregate_faithfulness, faithfulness, make_predict_fn
from src.xai.overlay import save_panel
from src.utils import fix_seeds, load_config


def _load_stats_from_contract(path: Path) -> MetadataStats:
    """Carga el contrato de metadata (fuente de verdad, ADR 0004)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return MetadataStats(age_mean=float(data["age_mean"]), age_std=float(data["age_std"]))


def run_xai(
    config_path: Optional[Path] = None,
    color_space: str = "rgb",
    n_panels: int = 8,
    n_faith: int = 20,
    ig_steps: int = 64,
) -> dict:
    """Ejecuta el pipeline XAI completo de OE4."""
    cfg = load_config(config_path) if config_path else load_config()
    seed = int(cfg["reproducibility"]["seed"])
    fix_seeds(seed)

    target_size = tuple(cfg["preprocessing"]["image_size"])
    dataset_root = Path(cfg["dataset"]["raw_path"])
    csv_path = dataset_root / "metadata.csv"
    partition_path = Path(cfg["dataset"]["partition_file"])

    print("=== OE4: XAI (HiResCAM + Grad-CAM + Integrated Gradients) ===")
    meta = load_metadata(csv_path)
    part = load_partition_json(partition_path)
    y_test = labels_from_metadata(meta.df, part["test"])

    # Contrato de metadata (mean/std del train) -> matriz A3 para IG
    stats = _load_stats_from_contract(Path("data/processed/metadata_contract.json"))
    test_meta_a3 = build_metadata_matrix(meta.df, part["test"], "A3", stats)  # (N,3)

    # Imagenes de test (uint8 RGB para display + float32 [0,255] para el modelo)
    images_u8, _ = load_split_images_and_meta(
        part["test"], test_meta_a3, target_size, color_space, dataset_root
    )
    images = np.stack([im.astype(np.float32) for im in images_u8], axis=0)
    n_test = len(images)
    print(f"Test: {n_test} imagenes | paneles={n_panels} | faithfulness={n_faith} | IG steps={ig_steps}")

    # Modelos
    img_model_path = Path("models") / f"mobilenet_v3_small_{color_space}_best.h5"
    a3_model_path = Path("models") / f"fusion_A3_{color_space}_best.h5"
    print(f"Modelo imagen (CAM): {img_model_path}")
    print(f"Modelo fusion (IG):  {a3_model_path}")
    img_model = tf.keras.models.load_model(img_model_path, compile=False)
    a3_model = tf.keras.models.load_model(a3_model_path, compile=False)

    # --- CAM: HiResCAM + Grad-CAM ---
    grad_model, feat_layer = build_grad_model(img_model)
    print(f"Capa objetivo CAM: {feat_layer}")
    probs = img_model.predict(images, verbose=0).ravel()
    hires = explain_cam(img_model, images, method="hirescam", grad_model=grad_model)
    gradc = explain_cam(img_model, images, method="gradcam", grad_model=grad_model)

    fig_dir = Path("results/figures/xai")
    panels = []
    for i in range(min(n_panels, n_test)):
        sid = Path(part["test"][i]).stem
        p = save_panel(
            fig_dir / f"xai_{color_space}_{i:03d}.png",
            images_u8[i],
            {"HiResCAM": hires[i], "Grad-CAM": gradc[i]},
            prob=float(probs[i]),
            label=int(y_test[i]),
            sample_id=sid,
        )
        panels.append(str(p))
    print(f"Paneles guardados: {len(panels)} en {fig_dir}")

    # --- Fidelidad: deletion/insertion AUC + sparseness ---
    predict_fn = make_predict_fn(img_model)
    fa_hires, fa_grad = [], []
    n_f = min(n_faith, n_test)
    for i in range(n_f):
        fa_hires.append(faithfulness(predict_fn, images[i], hires[i]))
        fa_grad.append(faithfulness(predict_fn, images[i], gradc[i]))
    agg_hires = aggregate_faithfulness(fa_hires)
    agg_grad = aggregate_faithfulness(fa_grad)

    # --- Integrated Gradients sobre metadata (A3) ---
    print("Integrated Gradients sobre metadata (edad/genero)...")
    ig = integrated_gradients_batch(a3_model, images, test_meta_a3, steps=ig_steps)  # (N,3)
    comp_errs = [
        completeness_error(a3_model, images[i], test_meta_a3[i], ig[i])
        for i in range(min(10, n_test))
    ]
    importance = aggregate_attributions(ig, {"edad": [0], "genero": [1, 2]})

    # Concordancia con la ablacion OE3 (utilidad por covariable = delta AUC vs A0)
    abl_delta = None
    concord = None
    abl_path = Path("results/reports") / f"oe3_ablation_{color_space}.json"
    if abl_path.exists():
        abl = json.loads(abl_path.read_text(encoding="utf-8"))["configs"]
        a0 = abl["A0"]["test_auc"]
        abl_delta = {
            "edad": round(abl["A1"]["test_auc"] - a0, 4),
            "genero": round(abl["A2"]["test_auc"] - a0, 4),
        }
        concord = concordance_with_ablation(importance, abl_delta)

    summary = {
        "color_space": color_space,
        "seed": seed,
        "n_test": n_test,
        "n_panels": len(panels),
        "n_faithfulness": n_f,
        "ig_steps": ig_steps,
        "image_model": str(img_model_path),
        "fusion_model": str(a3_model_path),
        "cam_target_layer": feat_layer,
        "cam_faithfulness": {"hirescam": agg_hires, "gradcam": agg_grad},
        "ig_metadata": {
            "importance_mean_abs": importance,
            "completeness_error_mean": round(float(np.mean(comp_errs)), 6),
            "ablation_delta_auc": abl_delta,
            "concordance_with_ablation": concord,
        },
        "panels": panels,
    }

    out_dir = Path("results/reports")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"oe4_xai_{color_space}.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Impresion legible
    print("\n=== Fidelidad (media test) ===")
    print(f"{'metodo':10s} {'deletion(↓)':>12s} {'insertion(↑)':>13s} {'sparseness':>11s}")
    print(f"{'HiResCAM':10s} {agg_hires['deletion_auc_mean']:>12.4f} "
          f"{agg_hires['insertion_auc_mean']:>13.4f} {agg_hires['sparseness_gini_mean']:>11.4f}")
    print(f"{'Grad-CAM':10s} {agg_grad['deletion_auc_mean']:>12.4f} "
          f"{agg_grad['insertion_auc_mean']:>13.4f} {agg_grad['sparseness_gini_mean']:>11.4f}")

    print("\n=== Integrated Gradients (metadata) ===")
    print(f"Importancia media |IG|: edad={importance['edad']:.4f} | genero={importance['genero']:.4f}")
    print(f"Completeness error medio: {summary['ig_metadata']['completeness_error_mean']:.2e}")
    if concord:
        print(f"Ranking IG: {concord['ig_ranking']} | ablacion: {concord['ablation_ranking']} "
              f"-> concordante={concord['concordant']}")

    print(f"\nResultados: {out_path}")
    return summary


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="OE4 XAI: HiResCAM + Grad-CAM + Integrated Gradients")
    parser.add_argument("--color-space", default="rgb", choices=["rgb", "hsv", "lab"])
    parser.add_argument("--n-panels", type=int, default=8, help="Imagenes para figuras")
    parser.add_argument("--n-faith", type=int, default=20, help="Imagenes para deletion/insertion")
    parser.add_argument("--ig-steps", type=int, default=64, help="Pasos de Riemann en IG")
    parser.add_argument("--config", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        run_xai(
            config_path=args.config,
            color_space=args.color_space,
            n_panels=args.n_panels,
            n_faith=args.n_faith,
            ig_steps=args.ig_steps,
        )
    except Exception as e:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
