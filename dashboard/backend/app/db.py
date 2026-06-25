"""Configuracion de base de datos (SQLAlchemy 2.0) del backend de provenance (OE7).

DATABASE_URL desde entorno (docker-compose: postgresql://anemia:...@db:5432/anemia).
En tests se sobreescribe a SQLite. init_db() crea las tablas (sin Alembic para la tesis;
Alembic queda como trabajo futuro para migraciones versionadas).
"""
from __future__ import annotations

import os
from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:////tmp/provenance.db")
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL, connect_args=_connect_args, future=True, pool_pre_ping=True
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, class_=Session)


class Base(DeclarativeBase):
    """Base declarativa de los modelos ORM."""


def get_db() -> Iterator[Session]:
    """Dependency de FastAPI: una sesion por request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Crea las tablas si no existen (idempotente)."""
    from app import models  # noqa: F401  registra los modelos en Base.metadata

    Base.metadata.create_all(bind=engine)


def db_ping() -> bool:
    """True si la base de datos responde (para readiness probe)."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False
