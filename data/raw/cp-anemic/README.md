# CP-AnemiC ingestado (data/raw/cp-anemic/)

Esta carpeta contiene el dataset **CP-AnemiC** despues de pasar por el script
`scripts/ingest_cp_anemic.py`, que toma la estructura original descargada de
Mendeley y la normaliza para el pipeline OE1.

## Estructura

```text
data/raw/cp-anemic/
├── metadata.csv      # 710 filas con columnas canonicas
├── manifest.json     # SHA-256 agregado + distribuciones
├── README.md         # este archivo
└── images/           # NO commiteado, generado por la ingesta
    ├── Image_001.png
    ├── Image_002.png
    └── ... (708 mas)
```

## metadata.csv (canonico)

| Columna | Tipo | Descripcion |
|---|---|---|
| `image_path` | str | Ruta relativa: `images/Image_XXX.png` |
| `image_id` | str | `Image_XXX` |
| `hb` | float | Hemoglobina en g/dL |
| `age_months` | int | Edad en meses (6-60) |
| `gender` | str | `M` / `F` |
| `anemia` | int | `0` no anemia / `1` anemia (cutoff OMS) |
| `severity` | str | `Non-Anemic` / `Mild` / `Moderate` / `Severe` |
| `hospital` | str | Hospital de origen |
| `region` | str | Region de Ghana |
| `country` | str | Pais (Ghana) |

## manifest.json

Contiene:

- `dataset`, `version`, `source`, `license`
- Conteos: `n_total`, `class_distribution`, `gender_distribution`, `severity_distribution`
- Estadisticas: `age_stats_months`, `hb_stats_g_dl`
- **`aggregated_sha256`**: hash unico de todo el dataset (para reproducibilidad)
- `files`: dict `image_id -> sha256` para auditoria por imagen

## Reproducir la ingesta

1. Descargar CP-AnemiC desde Mendeley:
   <https://data.mendeley.com/datasets/m53vz6b7fx/1>

2. Extraer en la raiz del repo como `CP-AnemiC dataset/`

3. Ejecutar dentro del contenedor `ml`:

   ```bash
   docker compose exec ml python scripts/ingest_cp_anemic.py
   ```

4. Comparar el `aggregated_sha256` del `manifest.json` generado con el
   reportado en la tesis para verificar bit-exactitud.

## Atribucion (obligatoria CC BY 4.0)

> Appiahene, P., Asare, J. W., & Donkoh, E. T. (2023).
> *CP-AnemiC: A conjunctival pallor dataset and benchmark for anemia detection in children*.
> Medicine in Novel Technology and Devices, 18, 100244.
> DOI: <https://doi.org/10.1016/j.medntd.2023.100244>
> Licencia: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
