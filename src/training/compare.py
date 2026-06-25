"""Consolida los benchmarks de OE2 en tablas comparativas para H1 y H2.

Lee todos los results/reports/<run>_benchmark.json y genera:
    - Tabla H2: arquitectura x nivel de cuantizacion (sobre RGB)
    - Tabla H1: espacio de color (sobre la arquitectura principal)
    - results/reports/oe2_comparison.json (consolidado)
    - results/reports/oe2_comparison.md (tablas legibles)

Uso:
    docker compose exec ml python -m src.training.compare
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List


def load_all_benchmarks(reports_dir: Path) -> List[dict]:
    """Carga todos los *_benchmark.json del directorio."""
    benchmarks = []
    for p in sorted(reports_dir.glob("*_benchmark.json")):
        benchmarks.append(json.loads(p.read_text(encoding="utf-8")))
    return benchmarks


def _md_table(headers: List[str], rows: List[List[str]]) -> str:
    """Genera una tabla markdown."""
    line = "| " + " | ".join(headers) + " |"
    sep = "|" + "|".join("---" for _ in headers) + "|"
    body = "\n".join("| " + " | ".join(r) + " |" for r in rows)
    return f"{line}\n{sep}\n{body}"


def build_h2_table(benchmarks: List[dict], color_space: str = "rgb") -> str:
    """Tabla H2: arquitectura x nivel de cuantizacion (mismo espacio de color)."""
    rows: List[List[str]] = []
    for b in benchmarks:
        if b["color_space"] != color_space:
            continue
        for m in b["test_metrics"]:
            rows.append([
                b["arch"],
                m["quant_level"].upper(),
                f"{m['accuracy']:.3f}",
                f"{m['f1']:.3f}",
                f"{m['auc']:.3f}",
                f"{m['latency_ms_mean']:.2f}",
                f"{m['size_mb']:.2f}",
            ])
    headers = ["Arquitectura", "Nivel", "Acc", "F1", "AUC", "Lat ms", "MB"]
    return _md_table(headers, rows)


def build_h1_table(benchmarks: List[dict], arch: str = "mobilenet_v3_small",
                   quant: str = "fp32") -> str:
    """Tabla H1: espacio de color (misma arquitectura y nivel)."""
    rows: List[List[str]] = []
    for b in benchmarks:
        if b["arch"] != arch:
            continue
        for m in b["test_metrics"]:
            if m["quant_level"] != quant:
                continue
            rows.append([
                b["color_space"].upper(),
                f"{b['best_val_auc']:.3f}",
                f"{m['accuracy']:.3f}",
                f"{m['f1']:.3f}",
                f"{m['auc']:.3f}",
            ])
    headers = ["Espacio color", "val_auc", "Acc test", "F1 test", "AUC test"]
    return _md_table(headers, rows)


def main() -> int:
    reports_dir = Path("results/reports")
    benchmarks = load_all_benchmarks(reports_dir)
    if not benchmarks:
        print("No hay benchmarks. Ejecuta src.training.run primero.")
        return 1

    print(f"Benchmarks encontrados: {len(benchmarks)}")
    runs = [f"{b['arch']}_{b['color_space']}" for b in benchmarks]
    print("Runs:", ", ".join(runs))

    h2 = build_h2_table(benchmarks, color_space="rgb")
    h1 = build_h1_table(benchmarks, arch="mobilenet_v3_small", quant="fp32")

    md = (
        "# OE2 - Tablas comparativas\n\n"
        "## H2: Arquitectura x Cuantizacion (espacio RGB)\n\n"
        f"{h2}\n\n"
        "## H1: Espacio de color (MobileNetV3-small, FP32)\n\n"
        f"{h1}\n\n"
        "_Generado por src.training.compare_\n"
    )
    out_md = reports_dir / "oe2_comparison.md"
    out_md.write_text(md, encoding="utf-8")

    out_json = reports_dir / "oe2_comparison.json"
    out_json.write_text(json.dumps({
        "n_runs": len(benchmarks),
        "runs": runs,
        "benchmarks": benchmarks,
    }, indent=2), encoding="utf-8")

    print()
    print("=== H2: Arquitectura x Cuantizacion (RGB) ===")
    print(h2)
    print()
    print("=== H1: Espacio de color (MobileNetV3, FP32) ===")
    print(h1)
    print()
    print(f"Guardado: {out_md} y {out_json}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
