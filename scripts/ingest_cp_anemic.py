"""Ingesta del dataset CP-AnemiC desde su estructura original.

Estructura de entrada (como se descarga de Mendeley):
    CP-AnemiC dataset/
        Anemia_Data_Collection_Sheet.xlsx
        Anemic/        (Image_001.png, Image_002.png, ...)
        Non-anemic/    (Image_003.png, Image_004.png, ...)

Estructura de salida (normalizada para el pipeline OE1):
    data/raw/cp-anemic/
        metadata.csv               # columnas canonicas
        manifest.json              # SHA-256 + conteos
        images/                    # COPIA de las 710 PNG
            Image_001.png
            Image_002.png
            ...

Por que copiar y no usar el original directamente:
    1. Path con espacio ("CP-AnemiC dataset") rompe CLI y docker bind mounts.
    2. La estructura aplanada en images/ es lo que espera load_metadata().
    3. Mantenemos los originales intactos para auditoria.

CC BY 4.0: Appiahene et al. (2023). Atribuir en uso derivado.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Dict, List

import pandas as pd

# Mapeo columnas Excel original -> canonico
COLUMN_MAP: Dict[str, str] = {
    "IMAGE_ID": "image_id",
    "HB_LEVEL": "hb",
    "Severity": "severity",
    "Age(Months)": "age_months",
    "GENDER": "gender",
    "REMARK": "remark",
    "HOSPITAL": "hospital",
    "CITY/TOWN": "city",
    "MUNICIPALITY/DISTRICT": "district",
    "REGION": "region",
    "COUNTRY": "country",
}


def _sha256_file(path: Path, chunk: int = 1 << 16) -> str:
    """SHA-256 de un archivo."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while data := fh.read(chunk):
            h.update(data)
    return h.hexdigest()


def _normalize_gender(g: object) -> str:
    """Female -> F, Male -> M."""
    s = str(g).strip().lower()
    if s.startswith("f"):
        return "F"
    if s.startswith("m"):
        return "M"
    return ""


def _normalize_anemia(remark: object) -> int:
    """Anemic -> 1, Non-anemic -> 0."""
    s = str(remark).strip().lower()
    if s.startswith("non"):
        return 0
    return 1


def _find_image(image_id: str, anemic_dir: Path, non_anemic_dir: Path) -> Path | None:
    """Busca la imagen por IMAGE_ID en ambas carpetas."""
    for d in (anemic_dir, non_anemic_dir):
        candidate = d / f"{image_id}.png"
        if candidate.exists():
            return candidate
        # tolerar mayusculas / extensiones distintas
        for ext in (".PNG", ".jpg", ".JPG", ".jpeg"):
            alt = d / f"{image_id}{ext}"
            if alt.exists():
                return alt
    return None


def ingest(
    source_dir: Path,
    output_dir: Path,
    excel_name: str = "Anemia_Data_Collection_Sheet.xlsx",
    anemic_subdir: str = "Anemic",
    non_anemic_subdir: str = "Non-anemic",
) -> dict:
    """Ingesta del CP-AnemiC original a la estructura normalizada.

    Args:
        source_dir: ruta a la carpeta descargada (ej "CP-AnemiC dataset/").
        output_dir: ruta destino (ej "data/raw/cp-anemic/").
        excel_name: nombre del archivo Excel dentro de source_dir.
        anemic_subdir, non_anemic_subdir: nombres de las carpetas de clase.

    Returns:
        Dict con resumen: conteos, paths generados, hashes.
    """
    src = Path(source_dir).resolve()
    dst = Path(output_dir).resolve()

    if not src.exists():
        raise FileNotFoundError(f"Source no existe: {src}")

    xlsx_path = src / excel_name
    if not xlsx_path.exists():
        raise FileNotFoundError(f"Excel no encontrado: {xlsx_path}")

    anemic_dir = src / anemic_subdir
    non_anemic_dir = src / non_anemic_subdir
    if not anemic_dir.exists() or not non_anemic_dir.exists():
        raise FileNotFoundError(
            f"Subcarpetas faltantes: {anemic_dir.exists()=} {non_anemic_dir.exists()=}"
        )

    images_dst = dst / "images"
    images_dst.mkdir(parents=True, exist_ok=True)

    print(f"[1/4] Leyendo Excel: {xlsx_path}")
    df_raw = pd.read_excel(xlsx_path)
    print(f"      Filas: {len(df_raw)} | Columnas: {len(df_raw.columns)}")

    # Renombrar a canonicas
    df = df_raw.rename(columns=COLUMN_MAP).copy()

    print("\n[2/4] Validando y copiando imagenes")
    rows: List[dict] = []
    missing: List[str] = []
    file_hashes: Dict[str, str] = {}

    for _, r in df.iterrows():
        image_id = str(r["image_id"]).strip()
        src_img = _find_image(image_id, anemic_dir, non_anemic_dir)
        if src_img is None:
            missing.append(image_id)
            continue

        dst_img = images_dst / f"{image_id}.png"
        if not dst_img.exists():
            shutil.copy2(src_img, dst_img)

        file_hashes[image_id] = _sha256_file(dst_img)

        rows.append(
            {
                "image_path": f"images/{image_id}.png",
                "image_id": image_id,
                "hb": float(r["hb"]) if pd.notna(r["hb"]) else None,
                "age_months": int(r["age_months"]) if pd.notna(r["age_months"]) else None,
                "gender": _normalize_gender(r["gender"]),
                "anemia": _normalize_anemia(r["remark"]),
                "severity": str(r.get("severity", "")).strip(),
                "hospital": str(r.get("hospital", "")).strip(),
                "region": str(r.get("region", "")).strip(),
                "country": str(r.get("country", "")).strip(),
            }
        )

    if missing:
        print(f"      ADVERTENCIA: {len(missing)} imagenes no encontradas:")
        for m in missing[:5]:
            print(f"        - {m}")
        if len(missing) > 5:
            print(f"        ... y {len(missing) - 5} mas")

    df_out = pd.DataFrame(rows)
    print(f"      Copiadas: {len(df_out)} | Faltantes: {len(missing)}")

    print("\n[3/4] Escribiendo metadata.csv")
    csv_path = dst / "metadata.csv"
    df_out.to_csv(csv_path, index=False)
    print(f"      {csv_path}")

    print("\n[4/4] Generando manifest.json (integridad)")
    class_dist = df_out["anemia"].value_counts().to_dict()
    gender_dist = df_out["gender"].value_counts().to_dict()
    severity_dist = df_out["severity"].value_counts().to_dict()
    age_stats = {
        "min": float(df_out["age_months"].min()),
        "max": float(df_out["age_months"].max()),
        "mean": round(float(df_out["age_months"].mean()), 2),
        "median": float(df_out["age_months"].median()),
    }
    hb_stats = {
        "min": round(float(df_out["hb"].min()), 2),
        "max": round(float(df_out["hb"].max()), 2),
        "mean": round(float(df_out["hb"].mean()), 2),
        "median": round(float(df_out["hb"].median()), 2),
    }

    # Hash agregado de todos los archivos (ordenado por image_id)
    agg = hashlib.sha256()
    for image_id in sorted(file_hashes):
        agg.update(image_id.encode())
        agg.update(file_hashes[image_id].encode())
    dataset_hash = agg.hexdigest()

    manifest = {
        "dataset": "CP-AnemiC",
        "version": "1.0",
        "source": "Appiahene, Asare, Donkoh (2023). DOI: 10.17632/m53vz6b7fx.1",
        "license": "CC BY 4.0",
        "n_total": len(df_out),
        "n_missing": len(missing),
        "class_distribution": {str(k): int(v) for k, v in class_dist.items()},
        "gender_distribution": {str(k): int(v) for k, v in gender_dist.items()},
        "severity_distribution": {str(k): int(v) for k, v in severity_dist.items()},
        "age_stats_months": age_stats,
        "hb_stats_g_dl": hb_stats,
        "aggregated_sha256": dataset_hash,
        "files": {k: v for k, v in sorted(file_hashes.items())},
    }
    manifest_path = dst / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"      {manifest_path}")
    print(f"      SHA-256 agregado: {dataset_hash}")

    print("\n=== Resumen ===")
    print(f"Total: {len(df_out)}")
    print(f"Distribucion clases (0=no_anemia, 1=anemia): {class_dist}")
    print(f"Distribucion genero: {gender_dist}")
    print(f"Severidad: {severity_dist}")
    print(f"Edad: {age_stats}")
    print(f"Hb: {hb_stats}")

    return {
        "n_total": len(df_out),
        "csv_path": str(csv_path),
        "manifest_path": str(manifest_path),
        "images_dir": str(images_dst),
        "dataset_hash": dataset_hash,
        "class_distribution": class_dist,
    }


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingesta CP-AnemiC -> data/raw/cp-anemic/")
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("CP-AnemiC dataset"),
        help="Carpeta descargada de Mendeley (default: 'CP-AnemiC dataset')",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/raw/cp-anemic"),
        help="Carpeta destino normalizada",
    )
    args = parser.parse_args(argv)

    try:
        ingest(args.source, args.output)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    print("\nIngesta completa. Siguiente paso:")
    print("  docker compose exec ml python -m src.preprocessing.pipeline \\")
    print("      --csv data/raw/cp-anemic/metadata.csv \\")
    print("      --output-dir data/processed/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
