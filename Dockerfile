# Imagen del servicio ml para el proyecto anemia-cnn-provenance (Ruta B)
# Base: TensorFlow 2.15.0 con GPU (CUDA 12.2, cuDNN 8.9)
# ADR 0001: Adoptar Docker para reproducibilidad bit-exact del lado Python

# BASE_IMAGE permite a la CI compilar la variante CPU (tensorflow/tensorflow:2.15.0)
# sin descargar el stack GPU, manteniendo GPU por defecto en local/compose.
# Para reproducibilidad mas estricta, anclar la base por digest, p.ej.:
#   tensorflow/tensorflow:2.15.0-gpu@sha256:<digest>
# (obtener con `docker buildx imagetools inspect tensorflow/tensorflow:2.15.0-gpu`).
ARG BASE_IMAGE=tensorflow/tensorflow:2.15.0-gpu
FROM ${BASE_IMAGE}

LABEL maintainer="UPeU Ingenieria de Sistemas"
LABEL project="anemia-cnn-provenance"
LABEL version="0.1.0"
LABEL description="CNN ligera + XAI + provenance criptografico para anemia conjuntival"

# Variables de entorno
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=America/Lima \
    PYTHONHASHSEED=42 \
    TF_CPP_MIN_LOG_LEVEL=2

# Dependencias del sistema operativo
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    git-lfs \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    ffmpeg \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Configurar git-lfs
RUN git lfs install --system

WORKDIR /workspace

# Requirements primero para aprovechar la cache de Docker
COPY requirements.txt .
RUN pip install --upgrade pip setuptools wheel && \
    pip install --no-cache-dir -r requirements.txt

# Verificar que TensorFlow detecta la GPU al construir la imagen
RUN python -c "import tensorflow as tf; print('TF version:', tf.__version__); print('GPUs:', tf.config.list_physical_devices('GPU'))"

# Copiar codigo fuente al final (para no invalidar la cache anterior)
COPY src/ ./src/
COPY pyproject.toml ./

# Por defecto deja el contenedor corriendo para docker compose exec
CMD ["tail", "-f", "/dev/null"]
