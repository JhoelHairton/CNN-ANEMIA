"""Autenticación y autorización del backend (plataforma completa, ADR 0018).

JWT (HS256) para sesiones de usuarios humanos (personal de salud / supervisores / admin) +
control de acceso por rol jerárquico (promotor < supervisor < admin).

NOTA DE DISEÑO (defendible en la tesis): la VÍA DE ESCRITURA de provenance (enroll/submit) está
autenticada criptográficamente por la firma ECDSA del dispositivo (Android Keystore) — no
repudiable y más fuerte que un bearer token. El JWT de aquí controla el ACCESO a la API (quién
puede consumirla) y el ROL; no reemplaza la firma del dispositivo.

Hashing: `bcrypt` directo (instalado vía passlib[bcrypt]) para evitar el warning de detección de
versión de passlib 1.7.4 con bcrypt 4.x. Tokens: python-jose. Secreto desde JWT_SECRET (env).
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Callable

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User

JWT_SECRET = os.environ.get("JWT_SECRET", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))  # 12 h

# Jerarquía de roles (mayor = más permisos).
ROLE_LEVELS = {"promotor": 1, "supervisor": 2, "admin": 3}

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=True)


def hash_password(password: str) -> str:
    # bcrypt limita a 72 bytes; truncamos para evitar el ValueError de bcrypt 4.x.
    return bcrypt.hashpw(password.encode("utf-8")[:72], bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8")[:72], hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(username: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": username, "role": role, "exp": expire}, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    cred_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="invalid_credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        username = payload.get("sub")
        if not username:
            raise cred_exc
    except JWTError as exc:
        raise cred_exc from exc
    user = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
    if user is None or not user.is_active:
        raise cred_exc
    return user


def require_min_role(min_role: str) -> Callable[..., User]:
    """Dependency factory: exige al menos `min_role` (jerárquico)."""
    min_level = ROLE_LEVELS[min_role]

    def _dep(user: User = Depends(get_current_user)) -> User:
        if ROLE_LEVELS.get(user.role, 0) < min_level:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="insufficient_role")
        return user

    return _dep


def seed_admin(db: Session) -> None:
    """Crea un admin inicial si la tabla de usuarios está vacía (idempotente)."""
    if db.execute(select(User).limit(1)).scalar_one_or_none() is not None:
        return
    username = os.environ.get("ADMIN_USERNAME", "admin")
    password = os.environ.get("ADMIN_PASSWORD", "admin123")
    db.add(
        User(
            username=username,
            full_name="Administrador",
            hashed_password=hash_password(password),
            role="admin",
        )
    )
    db.commit()
