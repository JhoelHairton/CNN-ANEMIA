"""Inspecciona partition.json + quality_report.csv y reporta distribucion."""
from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    base = Path("data/processed")
    if not (base / "partition.json").exists():
        print("ERROR: ejecute primero el pipeline OE1.", file=sys.stderr)
        return 1

    part = json.loads((base / "partition.json").read_text(encoding="utf-8"))
    meta = part["metadata"]
    print("=== Resumen de la particion ===")
    print(f"Seed: {meta['seed']}")
    print(f"Estratificado por: {meta['stratify_columns']}")
    print()
    print("--- Distribucion por split ---")
    print(f"{'split':6s} {'n':>5s} {'no_anemia':>10s} {'anemia':>7s} {'% anemia':>9s}")
    total = 0
    for split in ("train", "val", "test"):
        n = len(part[split])
        total += n
        dist = meta["class_distribution_per_split"].get(split, {})
        no_an = int(dist.get("0", 0))
        an = int(dist.get("1", 0))
        pct = 100 * an / n if n else 0
        print(f"{split:6s} {n:5d} {no_an:10d} {an:7d} {pct:8.1f}%")
    print(f"{'total':6s} {total:5d}")

    # Quality report
    import pandas as pd
    qc = pd.read_csv(base / "quality_report.csv")
    rejected = qc[~qc["qc_passed"]]
    print()
    print(f"--- Imagenes descartadas por QC: {len(rejected)} / {len(qc)} ---")
    print(f"  por focus < 100: {(rejected['focus'] < 100).sum()}")
    print(f"  por overexposure > 5%: {(rejected['overexposure_pct'] > 5).sum()}")
    print(f"  por underexposure > 90%: {(rejected['underexposure_pct'] > 90).sum()}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
