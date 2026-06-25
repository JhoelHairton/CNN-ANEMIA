# data/raw/

Carpeta para el dataset original CP-AnemiC.

**NO se commitea al repositorio** (ver `.gitignore`).

## Descarga

1. Ir a Mendeley Data: <https://data.mendeley.com/datasets/m53vz6b7fx/1>
2. Descargar el ZIP completo
3. Verificar SHA-256 antes de extraer:

   ```bash
   python scripts/verify_dataset.py <ruta_al_zip>
   ```

4. Copiar el hash a `config.yaml` -> `dataset.sha256_zip`
5. Extraer en esta carpeta (`data/raw/cp-anemic/`)

## Estructura esperada

```text
data/raw/cp-anemic/
├── metadata.csv         # 710 filas
├── images/
│   ├── 00001.jpg
│   ├── 00002.jpg
│   └── ...              # 710 imagenes
└── README_original.txt
```

## Atribución (CC BY 4.0)

Appiahene, P., Asare, J. W., & Donkoh, E. T. (2023).
*CP-AnemiC: A conjunctival pallor dataset and benchmark for anemia detection in children*.
Medicine in Novel Technology and Devices, 18, 100244.
DOI: 10.1016/j.medntd.2023.100244
