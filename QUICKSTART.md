# Quickstart — anemia-cnn-provenance

## Requisitos previos verificados

- [x] Docker Desktop 4.x con WSL2 backend
- [x] NVIDIA driver instalado (RTX 4060 8GB)
- [x] Git 2.30+ + Git LFS 3.x
- [x] Python host 3.10+ (solo necesario para scripts auxiliares fuera del contenedor)
- [ ] NVIDIA Container Toolkit dentro de WSL2 (verificar con `make gpu`)
- [ ] GitHub CLI `gh` (opcional, para crear repo desde terminal)

## Inicio rápido (primera vez)

```bash
# 1. Copiar plantilla de credenciales
cp .env.example .env
# Editar .env con valores reales

# 2. Build de las imagenes Docker
docker compose build
# o: make build

# 3. Levantar servicios
docker compose up -d
# o: make up

# 4. Verificar GPU (debe listar RTX 4060)
docker compose exec ml python scripts/smoke_test_gpu.py

# 5. Verificar stack XAI
docker compose exec ml python scripts/smoke_test_xai.py

# 6. Verificar backend
curl http://localhost:8000/healthz
# Debe responder: {"status":"ok"}

# 7. Ejecutar tests
docker compose exec ml pytest tests/ -v
docker compose exec backend pytest app/tests/ -v
```

## Acceso al dashboard (login y roles)

El backend y el dashboard web usan una **plataforma de usuarios** con autenticación JWT y roles
jerárquicos `promotor` < `supervisor` < `admin` (ver
[ADR 0018](docs/decisions/0018-plataforma-auth-jwt-roles.md)). La app Android también requiere login.

```bash
# Levantar el stack web completo (db + backend + frontend dockerizado con nginx, ADR 0015)
docker compose up -d db backend frontend
# Dashboard disponible en http://localhost:8080
```

Al primer arranque, el backend siembra un **usuario administrador inicial** tomando su usuario y
contraseña de las variables `ADMIN_USERNAME` / `ADMIN_PASSWORD` del archivo `.env` (ver
`.env.example`). **Define una contraseña fuerte en tu `.env` antes del primer arranque** y, si se usó
un valor por defecto, cámbiala tras el primer inicio de sesión. La vía de escritura (enroll/submit)
sigue autenticada por la **firma ECDSA del dispositivo**; el JWT solo controla el acceso a la API y el rol.

## Siguiente paso: descargar el dataset CP-AnemiC

```bash
# Descargar manualmente desde
# https://data.mendeley.com/datasets/m53vz6b7fx/1
# Guardar el ZIP en una carpeta cualquiera

# Calcular SHA-256
python scripts/verify_dataset.py /ruta/al/cp-anemic.zip

# Copiar el hash impreso a config.yaml -> dataset.sha256_zip

# Extraer en data/raw/cp-anemic/
unzip /ruta/al/cp-anemic.zip -d data/raw/cp-anemic/
```

## Estructura del repositorio

```
anemia-cnn-provenance/
├── Dockerfile               # servicio ml (TensorFlow 2.15 GPU)
├── docker-compose.yml       # orquesta ml + backend + db
├── requirements.txt
├── config.yaml              # configuracion global del proyecto
├── pyproject.toml
├── Makefile                 # comandos comunes
├── .gitignore               # excluye datos, modelos, .env
├── .gitattributes           # Git LFS para .tflite, .h5, PDFs
├── .pre-commit-config.yaml  # hooks: black, isort, flake8
├── .env.example
├── src/
│   ├── preprocessing/       # OE1
│   ├── training/            # OE2
│   ├── fusion/              # OE3
│   ├── xai/                 # OE4 (HiResCAM + Integrated Gradients TF-nativo + Quantus opcional)
│   ├── provenance/          # OE6 (ECDSA P-256 + hash chain + FHIR Provenance R4)
│   ├── evaluation/          # OE8
│   └── utils/               # seed, config
├── tests/                   # tests Python
├── dashboard/
│   ├── backend/             # OE7 FastAPI + verify ECDSA + auth JWT/roles (ADR 0018)
│   └── frontend/            # OE7 React (dockerizado con nginx, ADR 0015)
├── android-app/             # OE5, OE6 (NO dockerizado)
├── data/raw/                # CP-AnemiC (NO comiteado)
├── models/                  # bind-mount; regenerables (SHA-256 en models/CHECKSUMS.sha256)
├── results/
├── scripts/                 # utilidades (verify_dataset, smoke_test)
├── docs/
│   ├── decisions/           # 22 ADRs (ver docs/decisions/README.md)
│   └── uml/                 # 8 diagramas Mermaid
├── .github/workflows/ci.yml # pytest + flake8 + docker build
├── LICENSE                  # Apache 2.0
├── CITATION.cff
└── README.md
```

## Comandos frecuentes

```bash
make help              # listar todos los comandos
make build             # build de imagenes
make up                # levantar servicios
make down              # detener servicios
make gpu               # verificar GPU
make ml-shell          # bash dentro del contenedor ml
make ml-jupyter        # iniciar Jupyter Lab en :8888
make ml-test           # tests Python
make backend-test      # tests backend
make lint              # black + isort + flake8
make format            # formatear codigo
make verify            # build + lint + tests
```

## Workflow Git (Conventional Commits)

```bash
# Crear branch de feature
git checkout -b feature/A-oe1-quality-control

# Hacer cambios y commit con scope OE
git add src/preprocessing/quality_control.py
git commit -m "feat(oe1): add laplacian variance quality filter"

# Push y abrir PR
git push -u origin feature/A-oe1-quality-control

# Despues de merge, tag al completar OE
git tag -a v0.1-OE1 -m "OE1 completado: preprocesamiento + particion"
git push origin v0.1-OE1
```

## Resolución de problemas

### GPU no detectada

```bash
# Verificar driver host
nvidia-smi.exe

# Verificar NVIDIA Container Toolkit dentro de WSL2
docker run --rm --gpus all nvidia/cuda:12.2.0-base-ubuntu22.04 nvidia-smi

# Si falla: instalar nvidia-container-toolkit en WSL2 Ubuntu
# https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html
```

### Conflicto de puertos

Si los puertos 8000, 8888, 5432 o 6006 ya estan ocupados, editar `docker-compose.yml`.

### Cache de pip

```bash
# Limpiar y reconstruir
make clean-all
make build
```

## Hitos del proyecto (histórico)

El proyecto ya superó el scaffolding inicial (OE0) y avanza por OE1–OE8 (ver `docs/decisions/`
para las decisiones de cada etapa). Como referencia, el primer hito se etiquetó así:

```bash
# OE0 (ya completado) — scaffolding Docker + Git profesional + ADRs base
git tag -a v0.0-setup -m "OE0 completado: setup Docker + Git profesional + ADRs base"
```

Cada OE completado se marca con su propio tag (`v0.1-OE1`, etc.), siguiendo la convención de la
sección **Workflow Git** de arriba.
