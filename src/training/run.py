"""CLI orquestador de OE2: entrena una arquitectura sobre un espacio de color,
cuantiza a FP32/FP16/INT8 y evalua en test.

Uso:
    docker compose exec ml python -m src.training.run \\
        --arch mobilenet_v3_small \\
        --color-space rgb

Genera:
    models/<run_name>_best.h5
    models/<run_name>_{fp32,fp16,int8}.tflite
    results/reports/<run_name>_benchmark.json
    results/reports/<run_name>_history.json

run_name = "<arch>_<color_space>" (ej. "mobilenet_v3_small_rgb").
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import List

import numpy as np

from src.preprocessing.color_spaces import ColorSpace, to_color_space
from src.preprocessing.dataset import load_metadata
from src.training.benchmark import evaluate_tflite, summarize_benchmark
from src.training.data_pipeline import (
    build_dataset,
    labels_from_metadata,
    load_partition_json,
    representative_dataset,
)
from src.training.models import Architecture, build_model, count_parameters
from src.training.quantization import to_fp16, to_fp32, to_int8
from src.training.trainer import (
    TrainingConfig,
    compile_model,
    compute_class_weights,
    train_model,
)
from src.utils import fix_seeds, load_config


def _load_split_arrays(
    paths: List[str],
    labels: List[int],
    color_space: ColorSpace,
    target_size,
    dataset_root: Path,
):
    """Carga imagenes de un split como arrays uint8 (para benchmark TFLite)."""
    import cv2

    images = []
    for rel in paths:
        abs_path = dataset_root / rel
        img_bgr = cv2.imread(str(abs_path), cv2.IMREAD_COLOR)
        if img_bgr is None:
            raise FileNotFoundError(f"No se pudo leer {abs_path}")
        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        img_rgb = cv2.resize(img_rgb, target_size, interpolation=cv2.INTER_LINEAR)
        img_cs = to_color_space(img_rgb, color_space)
        images.append(img_cs.astype(np.uint8))
    return images, list(labels)


def run(
    arch: str,
    color_space: str,
    config_path: Path | None = None,
    epochs_override: int | None = None,
) -> dict:
    """Ejecuta el flujo completo OE2 para una (arquitectura, espacio de color)."""
    cfg = load_config(config_path) if config_path else load_config()
    seed = int(cfg["reproducibility"]["seed"])
    fix_seeds(seed)

    arch_enum = Architecture(arch)
    cs_enum = ColorSpace(color_space)
    run_name = f"{arch}_{color_space}"
    target_size = tuple(cfg["preprocessing"]["image_size"])

    dataset_root = Path(cfg["dataset"]["raw_path"])
    csv_path = dataset_root / "metadata.csv"
    partition_path = Path(cfg["dataset"]["partition_file"])

    print(f"=== OE2 run: {run_name} ===")
    print(f"Arquitectura: {arch} | Espacio color: {color_space} | seed={seed}")

    # 1. Cargar metadata + particion
    meta = load_metadata(csv_path)
    part = load_partition_json(partition_path)
    y_train = labels_from_metadata(meta.df, part["train"])
    y_val = labels_from_metadata(meta.df, part["val"])
    y_test = labels_from_metadata(meta.df, part["test"])
    print(f"Train: {len(part['train'])} | Val: {len(part['val'])} | Test: {len(part['test'])}")

    # Resolver rutas absolutas de imagenes
    train_paths = [str(dataset_root / p) for p in part["train"]]
    val_paths = [str(dataset_root / p) for p in part["val"]]

    # 2. Datasets tf.data (float32 para entrenamiento)
    bs = int(cfg["training"]["batch_size"])
    train_ds = build_dataset(
        train_paths, y_train, target_size=target_size, batch_size=bs,
        shuffle=True, dtype="float32", color_space=color_space, seed=seed,
    )
    val_ds = build_dataset(
        val_paths, y_val, target_size=target_size, batch_size=bs,
        dtype="float32", color_space=color_space,
    )

    # 3. Construir + compilar modelo
    model = build_model(arch_enum, input_shape=(*target_size, 3))
    compile_model(model, learning_rate=float(cfg["training"]["optimizer"]["learning_rate"]))
    params = count_parameters(model)
    print(f"Parametros: {params['total']:,} (entrenables {params['trainable']:,})")

    # 4. Entrenar
    tcfg = TrainingConfig(
        epochs_max=epochs_override or int(cfg["training"]["epochs_max"]),
        batch_size=bs,
        learning_rate=float(cfg["training"]["optimizer"]["learning_rate"]),
        early_stopping_patience=int(cfg["training"]["early_stopping"]["patience"]),
        seed=seed,
    )
    # A12: reponderacion 'balanced' calculada SOLO sobre y_train (sin fuga val/test).
    class_weight = compute_class_weights(y_train)
    print(f"class_weight (balanced, solo y_train): {class_weight}")
    result = train_model(
        model, train_ds, val_ds, run_name=run_name, config=tcfg, class_weight=class_weight
    )
    print(f"Mejor val_auc: {result.best_val_metric:.4f} (epoca {result.best_epoch})")

    # 5. Cuantizacion FP32 / FP16 / INT8
    models_dir = Path("models")
    print("\nCuantizacion:")
    rep_fn = lambda: representative_dataset(  # noqa: E731
        train_paths, target_size=target_size,
        n_samples=int(cfg["quantization"]["calibration_samples"]),
        color_space=color_space, seed=seed,
    )
    q_fp32 = to_fp32(result.model_path, models_dir / f"{run_name}_fp32.tflite")
    q_fp16 = to_fp16(result.model_path, models_dir / f"{run_name}_fp16.tflite")
    q_int8 = to_int8(result.model_path, models_dir / f"{run_name}_int8.tflite", rep_fn)
    for q in (q_fp32, q_fp16, q_int8):
        print(f"  {q.level.value}: {q.size_mb:.2f} MB ({q.inference_input_type} IO)")

    # 6. Benchmark en test set
    print("\nBenchmark sobre test set:")
    test_images, test_labels = _load_split_arrays(
        part["test"], y_test, cs_enum, target_size, dataset_root,
    )
    metrics_list = []
    for q in (q_fp32, q_fp16, q_int8):
        m = evaluate_tflite(
            q.output_path, test_images, test_labels,
            model_name=run_name, quant_level=q.level.value,
            warmup=int(cfg["devices_benchmark"]["measurements"]["warmup_runs"]),
            iterations=int(cfg["devices_benchmark"]["measurements"]["iterations"]),
        )
        metrics_list.append(m)

    print()
    print(summarize_benchmark(metrics_list))

    # 7. Guardar resultados
    reports_dir = Path("results/reports")
    reports_dir.mkdir(parents=True, exist_ok=True)

    (reports_dir / f"{run_name}_history.json").write_text(
        json.dumps(result.history, indent=2), encoding="utf-8"
    )
    benchmark_data = {
        "run_name": run_name,
        "arch": arch,
        "color_space": color_space,
        "seed": seed,
        "params": params,
        "best_val_auc": result.best_val_metric,
        "best_epoch": result.best_epoch,
        "quantization": {
            q.level.value: {"size_mb": q.size_mb, "io": q.inference_input_type}
            for q in (q_fp32, q_fp16, q_int8)
        },
        "test_metrics": [asdict(m) for m in metrics_list],
    }
    bench_path = reports_dir / f"{run_name}_benchmark.json"
    bench_path.write_text(json.dumps(benchmark_data, indent=2), encoding="utf-8")
    print(f"\nResultados guardados en {bench_path}")

    return benchmark_data


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="OE2 entrenamiento + cuantizacion + benchmark")
    parser.add_argument(
        "--arch",
        choices=[a.value for a in Architecture],
        default="mobilenet_v3_small",
    )
    parser.add_argument(
        "--color-space",
        choices=[c.value for c in ColorSpace],
        default="rgb",
    )
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--epochs", type=int, default=None, help="Override de epochs_max")
    args = parser.parse_args(argv)

    try:
        run(args.arch, args.color_space, args.config, args.epochs)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
