"""Configuracion de pytest del backend.

Fuerza SQLite ANTES de que cualquier modulo de test importe la app (el engine de
SQLAlchemy se crea al importar app.db, leyendo DATABASE_URL). conftest.py lo carga pytest
antes de colectar los tests, por lo que garantiza el orden correcto aunque otro test
(p.ej. test_health) importe la app primero.
"""
import os
import pathlib

os.environ["DATABASE_URL"] = "sqlite:////tmp/test_provenance_api.db"
pathlib.Path("/tmp/test_provenance_api.db").unlink(missing_ok=True)
