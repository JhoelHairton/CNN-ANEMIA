# anemia-cnn-provenance

> Sistema móvil offline con CNN ligera explicable y provenance criptográfico para clasificación de anemia infantil por imagen conjuntival.

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Docker](https://img.shields.io/badge/docker-tensorflow%2F2.15.0-blue.svg)](Dockerfile)
[![FHIR R4](https://img.shields.io/badge/FHIR-R4-orange.svg)](https://www.hl7.org/fhir/R4/)
[![Reproducible](https://img.shields.io/badge/reproducible-por%20semilla%20(seed%3D42)-green.svg)](docs/decisions/0012-feature-extraction-y-preprocessing-interno.md)

Tesis de Ingeniería de Sistemas, Universidad Peruana Unión (UPeU), 2026.

## Aporte

Sistema que integra cinco componentes que la literatura primaria sobre anemia conjuntival nunca combina:

1. **CNN ligera con cuantización multinivel** (MobileNetV3-small + EfficientNetV2B0 + baseline, PTQ FP32/FP16/INT8; ADR 0013)
2. **Fusión tardía de metadatos clínicos** (edad Z-score + género one-hot) con estudio de ablación A0-A3
3. **XAI moderna**: HiResCAM (Draelos & Carin 2020) + Integrated Gradients, implementados en **TensorFlow nativo** (ADR 0014) + métricas de fidelidad (deletion/insertion AUC)
4. **Provenance criptográfico**: ECDSA P-256 con Android Keystore + FHIR Provenance R4 export
5. **Evaluación de sistema multi-dimensional**: estadística formal (McNemar, Cochran Q, Holm) + recomendación de despliegue (usabilidad SUS n>=12 como trabajo futuro)

## Reproducibilidad por semilla (seed=42)

Cualquier revisor académico reproduce los experimentos con:

```bash
git clone https://github.com/UPeU/anemia-cnn-provenance
cd anemia-cnn-provenance
cp .env.example .env            # crear credenciales locales (requerido por docker compose)
git lfs pull                    # trae los artefactos versionados en LFS (no los modelos: ver nota)
docker compose up -d ml
# OE2 (entrena + cuantiza + benchmark) · OE3 (ablación) · OE4 (XAI) · OE6 (provenance) · OE8 (evaluación)
docker compose exec ml python -m src.training.run   --arch mobilenet_v3_small --color-space rgb
docker compose exec ml python -m src.fusion.run     --color-space rgb
docker compose exec ml python -m src.xai.run        --color-space rgb
docker compose exec ml python -m src.provenance.run --n-records 5
docker compose exec ml python -m src.evaluation.run
```

Todos los runs usan `seed: 42` (config.yaml). La partición del dataset y el preprocesamiento
(CPU, semilla fija) son **bit-exact**; el **entrenamiento en GPU** es reproducible por semilla pero
no bit-exact a nivel de operación (el determinismo de ops GPU se sacrifica por las BatchNorm
congeladas, ver ADR 0012). La imagen `anemia-ml:0.1.0` está identificada por digest SHA-256 verificable.

> **Modelos (`models/`).** Los pesos `.h5`/`.tflite` **no se descargan con `git lfs pull`**: se
> **regeneran** de forma determinista con los comandos de arriba (mismo `seed: 42`). Para verificar
> que los artefactos regenerados coinciden con los del autor, compara su SHA-256 contra
> `models/CHECKSUMS.sha256` (p.ej. `sha256sum -c models/CHECKSUMS.sha256`). Esto da trazabilidad de
> provenance sobre los pesos sin depender del presupuesto de Git LFS.

## Visualización de resultados (notebooks)

La **lógica reproducible** vive en `src/` (ejecutable por CLI y cubierta por tests); la **capa de
presentación** son *thin notebooks* en `notebooks/` que **importan de `src/viz.py` y leen los JSON
de `results/reports/`** — nunca recalculan un experimento (patrón Cookiecutter Data Science:
*"notebooks para comunicar, código fuente para repetir"*). Así el jurado ve tablas y figuras sin
sacrificar la reproducibilidad.

```bash
docker compose up -d ml          # Jupyter Lab en http://localhost:8888 (token: ruta_b_dev)
# notebooks/ (ejecutar "Restart & Run All"):
#   01_audit_dataset.ipynb        EDA del dataset CP-AnemiC (OE1)
#   02_resultados_cnn.ipynb       tabla cuantización + matriz de confusión + ROC con IC + curvas
#   03_ablacion_fusion.ipynb      ablación A0–A3 + McNemar/Holm
#   04_explicabilidad_xai.ipynb   paneles HiResCAM/Grad-CAM + fidelidad
#   05_evaluacion_consolidada.ipynb  H1/H2/H3 + recomendación de despliegue
```

Los notebooks se (re)generan con `python notebooks/_gen_notebooks.py`. El módulo `src/viz.py`
(matriz de confusión, ROC con IC95% de Hanley–McNeil, curvas de entrenamiento, compromiso de
cuantización) es importable y testeable.

## Acceso al dashboard (plataforma de usuarios)

El backend (OE7) y el dashboard web incorporan una **plataforma de usuarios** con autenticación
**JWT** y **roles jerárquicos** (`promotor` < `supervisor` < `admin`), detallada en
[ADR 0018](docs/decisions/0018-plataforma-auth-jwt-roles.md) (supera al enrollment TOFU del
[ADR 0017](docs/decisions/0017-autenticacion-backend-tofu.md)). La **vía de escritura**
(enroll/submit) sigue autenticada **criptográficamente por la firma ECDSA del dispositivo**; el JWT
controla el acceso a la API y el rol, no reemplaza la firma. La app Android también pasa por login.

Al arrancar, el backend siembra un **usuario administrador inicial** cuyo usuario y contraseña se
toman de las variables de entorno `ADMIN_USERNAME` / `ADMIN_PASSWORD` (ver `.env.example`). Define
estas variables en tu `.env` con una contraseña fuerte antes del primer arranque; el dashboard queda
en `http://localhost:8080` (build dockerizado con nginx, [ADR 0015](docs/decisions/0015-dockerizar-frontend.md)).

## Estructura del repositorio

```
anemia-cnn-provenance/
├── Dockerfile                  # imagen del servicio ml
├── docker-compose.yml          # orquesta ml + backend + db
├── .dockerignore
├── .gitignore
├── .env.example
├── .pre-commit-config.yaml
├── pyproject.toml
├── requirements.txt
├── src/                        # OE1-OE4, OE6, OE8
│   ├── preprocessing/          # OE1
│   ├── training/               # OE2
│   ├── fusion/                 # OE3
│   ├── xai/                    # OE4 (HiResCAM + Integrated Gradients TF-nativo + Quantus opcional)
│   ├── provenance/             # OE6 (ECDSA P-256 + hash chain + FHIR Provenance R4)
│   ├── evaluation/             # OE8
│   ├── viz.py                  # capa de visualización (figuras/tablas para notebooks)
│   └── utils/
├── dashboard/
│   ├── backend/                # OE7 FastAPI + ECDSA verifier + auth JWT/roles (ADR 0018)
│   └── frontend/               # OE7 React (dockerizado con nginx, ADR 0015)
├── android-app/                # OE5, OE6 (NO dockerizado)
├── data/                       # bind-mount; NO comiteado
├── models/                     # bind-mount; regenerables (SHA-256 en models/CHECKSUMS.sha256)
├── results/
├── docs/
│   ├── decisions/              # ADRs (Architecture Decision Records)
│   └── uml/                    # Diagramas Mermaid
├── tests/
├── .github/
│   └── workflows/
│       └── ci.yml              # pytest + flake8 + docker build
├── LICENSE                     # Apache 2.0
├── CITATION.cff
└── README.md
```

## Requisitos

- Docker Desktop 4.x
- Para GPU: NVIDIA Container Toolkit + WSL2 (Windows) o driver nativo (Linux)
- Git 2.30+ con Git LFS 3.x
- Android Studio Hedgehog 2023.1+ (solo para `android-app/`)
- 16 GB RAM recomendado, 15 GB disco

## Dataset

CP-AnemiC v1 (Appiahene et al., 2023):
- DOI: 10.17632/m53vz6b7fx.1
- Licencia: CC BY 4.0
- 710 imágenes pediátricas (6-59 meses), Ghana
- Descarga manual a `data/raw/` (NO comiteado al repo)
- SHA-256 del ZIP documentado en `data/raw/CHECKSUMS.txt`

## Decisiones técnicas

Cada decisión arquitectónica relevante está documentada como ADR en `docs/decisions/`.
La tabla canónica y siempre actualizada vive en [docs/decisions/README.md](docs/decisions/README.md);
abajo se resumen los **22 ADRs** del proyecto.

**ADRs base (OE0):**

- [ADR 0001](docs/decisions/0001-adoptar-docker-python.md): Adoptar Docker para el lado Python
- [ADR 0002](docs/decisions/0002-no-dockerizar-android.md): No dockerizar Android Studio
- [ADR 0003](docs/decisions/0003-provenance-en-lugar-de-blockchain.md): Renombrar blockchain a provenance criptográfico
- [ADR 0004](docs/decisions/0004-ecdsa-android-keystore.md): ECDSA P-256 con Android Keystore
- [ADR 0005](docs/decisions/0005-hirescam-en-lugar-de-gradcam.md): HiResCAM en lugar de Grad-CAM
- [ADR 0006](docs/decisions/0006-captum-ig-en-lugar-de-shap.md): Integrated Gradients (la librería se revisa en ADR 0014)
- [ADR 0007](docs/decisions/0007-eliminar-int4-trabajo-futuro.md): Eliminar INT4 del estudio principal
- [ADR 0008](docs/decisions/0008-matriz-slr-separada.md): Separar matriz SLR en primarios + referencias
- [ADR 0009](docs/decisions/0009-pdfbox-en-lugar-de-itext.md): PDFBox en lugar de iText
- [ADR 0010](docs/decisions/0010-sqlcipher-android-migracion.md): Migrar sqlcipher-android

**ADRs surgidos durante la implementación (validados ejecutando):**

- [ADR 0011](docs/decisions/0011-qc-thresholds-cp-anemic.md): Umbrales de control de calidad ajustados a CP-AnemiC
- [ADR 0012](docs/decisions/0012-feature-extraction-y-preprocessing-interno.md): Fine-tuning con BatchNorm congeladas + preprocesamiento interno
- [ADR 0013](docs/decisions/0013-efficientnetv2b0-en-lugar-de-lite0.md): EfficientNetV2B0 en lugar de EfficientNet-Lite0
- [ADR 0014](docs/decisions/0014-xai-tf-nativo-en-lugar-de-pytorch.md): HiResCAM/IG nativos en TensorFlow (no Captum/PyTorch)
- [ADR 0015](docs/decisions/0015-dockerizar-frontend.md): Dockerizar el frontend (build + nginx), dev nativo
- [ADR 0016](docs/decisions/0016-no-data-augmentation-en-runs-principales.md): No aplicar data augmentation en los runs principales
- [ADR 0017](docs/decisions/0017-autenticacion-backend-tofu.md): Enrollment trust-on-first-use (reemplazado por ADR 0018)
- [ADR 0018](docs/decisions/0018-plataforma-auth-jwt-roles.md): Plataforma de usuarios: autenticación JWT + roles

**ADRs surgidos en la auditoría (2026-06):**

- [ADR 0019](docs/decisions/0019-validacion-cruzada-5fold.md): Validación cruzada estratificada 5-fold (decisión de implementarla)
- [ADR 0020](docs/decisions/0020-cors-restringido-por-entorno.md): Restringir CORS por entorno en el backend
- [ADR 0021](docs/decisions/0021-cifrado-pii-en-reposo-backend.md): Cifrar la PII de menores en reposo (simetría con SQLCipher)
- [ADR 0022](docs/decisions/0022-consentimiento-y-precision-gps.md): Consentimiento explícito y reducción de precisión del GPS

## Disclaimer

Esta aplicación es un **prototipo académico de investigación** desarrollado en la UPeU.

- **NO es un dispositivo médico registrado ante DIGEMID Perú.**
- **NO sustituye el diagnóstico ni la atención de un profesional de salud.**
- Los resultados son orientativos y NO deben usarse para decisiones clínicas reales.
- Ante sospecha de anemia, acuda a su establecimiento MINSA más cercano.

## Cumplimiento legal

- Dataset CP-AnemiC usado bajo CC BY 4.0 con atribución completa.
- Datos personales sensibles tratados conforme a Ley 29733 (Perú).
- Aprobación CEI UPeU para evaluación SUS con voluntarios (vía expedita).

## Cita

Si usas este software, por favor cita usando los metadatos de [CITATION.cff](CITATION.cff).

## Licencia

Apache License 2.0 - ver [LICENSE](LICENSE) para detalles.

## Autores

- Fran Franklin Calizaya Apaza
- Jhoel Hairton Apaza Quispe

Asesor: Mg. Fredy Abel Huanca Torres

Universidad Peruana Unión - Filial Juliaca, Perú
