"""FastAPI app principal: backend del dashboard / provenance (OE7).

Envuelve la logica validada de src.provenance (OE6) en un servicio HTTP con persistencia
Postgres. La verificacion ECDSA + cadena es la misma de OE6 (no se reimplementa cripto).

Endpoints:
- GET  /healthz   liveness
- GET  /readyz    readiness (verifica conexion a la base de datos)
- GET  /version   metadata del build
- /api/*          provenance (ver app.provenance_api): devices, provenance, verify, fhir, stats
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.auth_api import router as auth_router
from app.db import SessionLocal, db_ping, engine, init_db
from app.provenance_api import router as provenance_router


def _migrate_geo_columns() -> None:
    """Migración ligera (sin Alembic): añade columnas de metadata opcional si faltan. Idempotente.

    NOTA (A15): dni y patient_name se crean como TEXT porque ahora se cifran en reposo (Fernet) y el
    token cifrado excede el VARCHAR(20)/VARCHAR(160) original. En una BD que YA tuviera esas columnas
    estrechas, este ALTER no las ensancha (solo crea las que faltan): ver needs_followup para la
    migración de ampliación de tipo en despliegues existentes.
    """
    cols = [
        ("lat", "DOUBLE PRECISION"),
        ("lng", "DOUBLE PRECISION"),
        ("case_code", "VARCHAR(64)"),
        ("dni", "TEXT"),
        ("patient_name", "TEXT"),
    ]
    for col, coltype in cols:
        try:
            with engine.begin() as conn:
                conn.execute(text(f"ALTER TABLE provenance_blocks ADD COLUMN {col} {coltype}"))
        except Exception:  # noqa: BLE001
            pass  # la columna ya existe


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Crea las tablas, migra columnas nuevas y siembra el admin inicial al arrancar (idempotente)."""
    init_db()
    _migrate_geo_columns()
    from app.security import seed_admin

    with SessionLocal() as db:
        seed_admin(db)
    yield


app = FastAPI(
    title="anemia-cnn-provenance backend",
    version="0.1.0",
    description="Backend del dashboard con verificacion ECDSA P-256 + FHIR Provenance R4",
    lifespan=lifespan,
)

# CORS para el dashboard web (OE7-frontend). Backend con PII de menores (Ley 29733): NO usar '*'.
# Los origenes permitidos se leen de CORS_ORIGINS (lista separada por comas); por defecto, los
# origenes de desarrollo local del dashboard (Vite). En produccion se define CORS_ORIGINS con el
# dominio real del dashboard. Metodos/headers se acotan a los que la API realmente usa.
_DEFAULT_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
_cors_origins = [
    o.strip()
    for o in os.environ.get("CORS_ORIGINS", _DEFAULT_CORS_ORIGINS).split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router)
app.include_router(provenance_router)


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    """Liveness probe."""
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> Dict[str, str]:
    """Readiness probe: verifica que la base de datos responde."""
    if db_ping():
        return {"status": "ok"}
    raise HTTPException(status_code=503, detail="db_unavailable")


@app.get("/version")
def version() -> Dict[str, Any]:
    """Metadata del build."""
    return {
        "version": "0.1.0",
        "project": "anemia-cnn-provenance",
        "ruta": "B",
        "python_hash_seed": os.environ.get("PYTHONHASHSEED"),
    }
