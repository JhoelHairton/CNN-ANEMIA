"""Modelos ORM de provenance (OE7).

devices            : clave publica enrolada por dispositivo (ADR 0004).
provenance_blocks  : bloques firmados de la cadena, append-only por (device_id, block_index).
El record se guarda como JSON (texto) tal cual se firmo, para reconstruir el mensaje canonico
y re-verificar firma/hash sin ambiguedad.

Cifrado de PII en reposo (Ley 29733, A15): los campos `dni` y `patient_name` se cifran de forma
transparente con un tipo SQLAlchemy (`EncryptedPII`) que usa cifrado simetrico Fernet (AES-128-CBC
+ HMAC) con clave desde la variable de entorno PII_ENCRYPTION_KEY. Es RETROCOMPATIBLE: si no hay
clave configurada (p.ej. dev/tests) los valores se guardan/leen en claro, y al leer se toleran
valores en claro previos a la activacion del cifrado (no se asume que todo lo almacenado este
cifrado). Asi se logra simetria con el cifrado SQLCipher del cliente Android (ADR 0010) sin romper
los datos ya escritos.
"""
from __future__ import annotations

import os
from datetime import datetime
from functools import lru_cache
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

# Prefijo que marca un valor cifrado por este modulo. Permite distinguir de forma fiable un token
# Fernet (escrito tras activar el cifrado) de un valor en claro previo, sin intentar descifrar todo.
_PII_ENC_PREFIX = "enc::"


@lru_cache(maxsize=1)
def _get_fernet():
    """Devuelve un Fernet si PII_ENCRYPTION_KEY esta configurada, o None (modo claro retrocompatible).

    La clave debe ser una clave Fernet valida (urlsafe base64 de 32 bytes), p.ej. generada con
    `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
    Si la clave es invalida se ignora (modo claro) en lugar de impedir el arranque del servicio, ya
    que la PII es OPCIONAL y el resto de la API no debe caerse por una mala configuracion de cifrado.
    """
    key = os.environ.get("PII_ENCRYPTION_KEY", "").strip()
    if not key:
        return None
    try:
        from cryptography.fernet import Fernet  # import perezoso (ya es dependencia del backend)

        return Fernet(key.encode("utf-8"))
    except Exception:  # noqa: BLE001  clave mal formada -> degradar a modo claro, no romper arranque
        return None


def encrypt_pii(value: Optional[str]) -> Optional[str]:
    """Cifra un valor de PII si hay clave; en caso contrario lo deja en claro. None -> None."""
    if value is None:
        return None
    fernet = _get_fernet()
    if fernet is None:
        return value
    token = fernet.encrypt(value.encode("utf-8")).decode("ascii")
    return _PII_ENC_PREFIX + token


def decrypt_pii(value: Optional[str]) -> Optional[str]:
    """Descifra un valor marcado como cifrado; tolera valores en claro previos (retrocompatible)."""
    if value is None:
        return None
    if not value.startswith(_PII_ENC_PREFIX):
        return value  # valor en claro previo a la activacion del cifrado
    fernet = _get_fernet()
    if fernet is None:
        # Hay datos cifrados pero ya no hay clave: no podemos descifrar. Devolvemos el token tal cual
        # (sin romper la respuesta) en vez de propagar una excepcion.
        return value
    try:
        return fernet.decrypt(value[len(_PII_ENC_PREFIX):].encode("ascii")).decode("utf-8")
    except Exception:  # noqa: BLE001  token corrupto o clave rotada: devolver lo almacenado
        return value


class EncryptedPII(TypeDecorator):
    """Tipo SQLAlchemy que cifra/descifra PII de forma transparente en reposo (A15).

    Se almacena como TEXT porque un token Fernet (~100+ chars) excede las longitudes VARCHAR
    originales (dni 20, patient_name 160). En modo claro (sin clave) el valor se guarda tal cual.
    """

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):  # escribir -> cifrar
        return encrypt_pii(value)

    def process_result_value(self, value, dialect):  # leer -> descifrar (tolera claro)
        return decrypt_pii(value)


class User(Base):
    """Usuario humano del sistema (plataforma completa, ADR 0018).

    Roles: 'promotor' (móvil), 'supervisor' (web lectura), 'admin' (web + gestión).
    La contraseña se guarda hasheada con bcrypt (nunca en claro).
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    hashed_password: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="promotor")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Device(Base):
    __tablename__ = "devices"

    device_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    public_key_pem: Mapped[str] = mapped_column(Text, nullable=False)
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class BlockRow(Base):
    __tablename__ = "provenance_blocks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("devices.device_id"), index=True, nullable=False
    )
    block_index: Mapped[int] = mapped_column(Integer, nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    record_json: Mapped[str] = mapped_column(Text, nullable=False)
    signature: Mapped[str] = mapped_column(Text, nullable=False)
    block_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    # Metadata de investigación (NO firmada, todo opcional): ubicación + código de caso anónimo.
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    case_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # PII OPCIONAL (Ley 29733 / CEI): vacío = registro anónimo. Solo usar con consentimiento.
    # Cifrada en reposo con EncryptedPII (Fernet) cuando PII_ENCRYPTION_KEY esta configurada
    # (retrocompatible con valores en claro previos). Se usa TEXT por el tamano del token cifrado.
    dni: Mapped[str | None] = mapped_column(EncryptedPII, nullable=True)
    patient_name: Mapped[str | None] = mapped_column(EncryptedPII, nullable=True)

    __table_args__ = (UniqueConstraint("device_id", "block_index", name="uq_device_index"),)
