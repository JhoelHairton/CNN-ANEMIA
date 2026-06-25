"""Router de autenticación + gestión de usuarios (plataforma completa, ADR 0018).

Endpoints:
    POST /api/auth/login     login (JSON) -> JWT
    GET  /api/auth/me        usuario actual
    GET  /api/users          listar usuarios            (admin)
    POST /api/users          crear usuario              (admin)
    PATCH /api/users/{id}    actualizar usuario         (admin)
    DELETE /api/users/{id}   eliminar usuario           (admin)
"""
from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.schemas import ChangePassword, LoginRequest, Token, UserCreate, UserOut, UserUpdate
from app.security import (
    ROLE_LEVELS,
    create_access_token,
    get_current_user,
    hash_password,
    require_min_role,
    verify_password,
)

router = APIRouter(prefix="/api", tags=["auth"])


@router.post("/auth/login", response_model=Token)
def login(req: LoginRequest, db: Session = Depends(get_db)) -> Token:
    user = db.execute(select(User).where(User.username == req.username)).scalar_one_or_none()
    if user is None or not user.is_active or not verify_password(req.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="invalid_credentials")
    token = create_access_token(user.username, user.role)
    return Token(access_token=token, username=user.username, full_name=user.full_name, role=user.role)


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.post("/auth/change-password", status_code=204)
def change_password(
    req: ChangePassword,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """El usuario cambia su PROPIA contraseña (verifica la actual)."""
    if not verify_password(req.current_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="wrong_current_password")
    user.hashed_password = hash_password(req.new_password)
    db.commit()


@router.get("/users", response_model=List[UserOut])
def list_users(db: Session = Depends(get_db), _: User = Depends(require_min_role("admin"))) -> List[User]:
    return list(db.execute(select(User).order_by(User.id)).scalars().all())


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(
    req: UserCreate, db: Session = Depends(get_db), _: User = Depends(require_min_role("admin"))
) -> User:
    if req.role not in ROLE_LEVELS:
        raise HTTPException(status_code=422, detail="invalid_role")
    if db.execute(select(User).where(User.username == req.username)).scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="username_taken")
    user = User(
        username=req.username,
        full_name=req.full_name,
        hashed_password=hash_password(req.password),
        role=req.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    req: UserUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_min_role("admin")),
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="user_not_found")
    if req.full_name is not None:
        user.full_name = req.full_name
    if req.role is not None:
        if req.role not in ROLE_LEVELS:
            raise HTTPException(status_code=422, detail="invalid_role")
        user.role = req.role
    if req.is_active is not None:
        user.is_active = req.is_active
    if req.password:
        user.hashed_password = hash_password(req.password)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/users/{user_id}", status_code=204)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_min_role("admin")),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="user_not_found")
    if user.username == admin.username:
        raise HTTPException(status_code=400, detail="cannot_delete_self")
    db.delete(user)
    db.commit()
