# Imagen del servicio backend FastAPI para anemia-cnn-provenance (Ruta B)
# OE7: Dashboard backend con verificacion ECDSA + FHIR R4 export

# Para reproducibilidad mas estricta, anclar la base por digest, p.ej.:
#   FROM python:3.10-slim@sha256:<digest>
# (obtener con `docker buildx imagetools inspect python:3.10-slim`).
FROM python:3.10-slim

LABEL maintainer="UPeU Ingenieria de Sistemas"
LABEL project="anemia-cnn-provenance"
LABEL component="backend"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=America/Lima

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY . .

# Usuario no-root: el servicio de red no corre con privilegios.
# Se crea tras el COPY y se asigna la propiedad de /app para que pueda
# leer el codigo y escribir la BD SQLite de desarrollo si aplica.
RUN useradd --system --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -fsS http://localhost:8000/healthz || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
