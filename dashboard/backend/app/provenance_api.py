"""Router FastAPI de provenance (OE7): enrollment + ingesta verificada + consulta + FHIR.

La VERIFICACION (firma ECDSA + enlace + hash) reutiliza la MISMA funcion validada de
src.provenance.server.verify_block_for_append que usa el servidor en memoria de OE6. La
persistencia es Postgres (SQLAlchemy). Asi el backend no reimplementa cripto: solo orquesta.

Endpoints:
    POST /api/devices                       enrolar clave publica del dispositivo
    POST /api/provenance                    enviar un bloque firmado (verifica + guarda)
    GET  /api/provenance/{device_id}        cadena completa
    GET  /api/provenance/{device_id}/verify re-verificar toda la cadena
    GET  /api/provenance/{device_id}/{i}/fhir   recurso FHIR Provenance R4 del bloque i
    GET  /api/stats                         conteos
"""
from __future__ import annotations

import json
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Integer, func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import BlockRow, Device, User
from app.schemas import (
    BlockSubmit,
    ChainResponse,
    DeviceAgg,
    DeviceSummary,
    EnrollRequest,
    EnrollResponse,
    GeoPoint,
    RecentItem,
    StatsResponse,
    SubmitResponse,
    SummaryResponse,
    VerifyResponse,
)
from app.security import require_min_role
from src.provenance.canonical import GENESIS_HASH
from src.provenance.chain import ProvenanceBlock, ProvenanceChain, ProvenanceRecord
from src.provenance.fhir import block_to_fhir_provenance
from src.provenance.keys import load_public_key_pem
from src.provenance.server import verify_block_for_append

router = APIRouter(prefix="/api", tags=["provenance"])

# Roles (ADR 0018): la vía de escritura (enroll/submit) la usa el móvil (promotor+); la lectura del
# dashboard (devices/chain/verify/fhir/stats) requiere supervisor+. La integridad de la escritura ya
# la garantiza la firma ECDSA del dispositivo; el rol controla el acceso a la API.
_writer = Depends(require_min_role("promotor"))
_reader = Depends(require_min_role("supervisor"))


# ---- Minimización de PII en lectura (A11, Ley 29733) -----------------------------------------
# La PII (dni, patient_name) NO se devuelve completa a cualquier lector. Solo el rol 'admin' ve el
# dato completo; el resto (p.ej. 'supervisor') recibe una versión enmascarada (DNI parcial / iniciales
# del nombre), suficiente para trabajo epidemiológico sin exponer la identidad del menor. El dato en
# la BD sigue cifrado en reposo (models.EncryptedPII); esto es la capa de minimización en la salida.


def _mask_dni(dni: str | None) -> str | None:
    """Enmascara un DNI dejando visibles solo los últimos 4 dígitos (p.ej. ``****5678``)."""
    if not dni:
        return dni
    visible = dni[-4:]
    return ("*" * max(0, len(dni) - len(visible))) + visible


def _mask_name(name: str | None) -> str | None:
    """Reduce el nombre a las iniciales de cada token (p.ej. ``Nino Ejemplo`` -> ``N. E.``)."""
    if not name:
        return name
    initials = [t[0].upper() + "." for t in name.split() if t]
    return " ".join(initials) if initials else name


def _can_view_full_pii(user: User) -> bool:
    """Solo 'admin' puede ver la PII completa; el resto recibe valores enmascarados."""
    return getattr(user, "role", None) == "admin"


def _to_block(payload: BlockSubmit) -> ProvenanceBlock:
    return ProvenanceBlock(
        index=payload.index,
        prev_hash=payload.prev_hash,
        record=ProvenanceRecord(**payload.record.model_dump()),
        signature=payload.signature,
        block_hash=payload.block_hash,
    )


def _row_to_block(row: BlockRow) -> ProvenanceBlock:
    return ProvenanceBlock(
        index=row.block_index,
        prev_hash=row.prev_hash,
        record=ProvenanceRecord(**json.loads(row.record_json)),
        signature=row.signature,
        block_hash=row.block_hash,
    )


def _load_chain(db: Session, device_id: str) -> ProvenanceChain:
    rows = (
        db.execute(
            select(BlockRow)
            .where(BlockRow.device_id == device_id)
            .order_by(BlockRow.block_index)
        )
        .scalars()
        .all()
    )
    return ProvenanceChain([_row_to_block(r) for r in rows])


@router.post("/devices", response_model=EnrollResponse, status_code=201)
def enroll_device(req: EnrollRequest, db: Session = Depends(get_db), _auth=_writer) -> EnrollResponse:
    """Registra la clave publica del dispositivo (ADR 0004) con trust-on-first-use (ADR 0017).

    Re-enrolar con la MISMA clave es idempotente (la app lo hace en cada sync). Intentar
    REEMPLAZAR la clave de un device ya enrolado por otra distinta se RECHAZA (409): sin
    autenticacion, permitir el reemplazo dejaria secuestrar la identidad del dispositivo y forjar
    su cadena. La autenticacion completa de la API queda como trabajo futuro (ADR 0017).
    """
    try:
        load_public_key_pem(req.public_key_pem)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail="invalid_public_key") from exc

    device = db.get(Device, req.device_id)
    if device is None:
        db.add(Device(device_id=req.device_id, public_key_pem=req.public_key_pem))
    elif device.public_key_pem != req.public_key_pem:
        raise HTTPException(status_code=409, detail="device_already_enrolled_with_different_key")
    # clave identica -> idempotente (no se modifica nada)
    db.commit()
    return EnrollResponse(device_id=req.device_id, enrolled=True)


@router.get("/devices", response_model=List[DeviceSummary])
def list_devices(db: Session = Depends(get_db), _auth=_reader) -> List[DeviceSummary]:
    """Lista dispositivos enrolados + conteo de bloques (para el dashboard, OE7-frontend)."""
    rows = db.execute(
        select(Device.device_id, Device.enrolled_at, func.count(BlockRow.id))
        .outerjoin(BlockRow, BlockRow.device_id == Device.device_id)
        .group_by(Device.device_id, Device.enrolled_at)
        .order_by(Device.enrolled_at)
    ).all()
    return [
        DeviceSummary(device_id=r[0], enrolled_at=str(r[1]), n_blocks=int(r[2]))
        for r in rows
    ]


@router.post("/provenance", response_model=SubmitResponse, status_code=201)
def submit_block(payload: BlockSubmit, db: Session = Depends(get_db), _auth=_writer) -> SubmitResponse:
    """Verifica un bloque firmado y, si es valido, lo anexa (append-only)."""
    device_id = payload.record.device_id
    device = db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="unknown_device")

    block = _to_block(payload)
    tail = (
        db.execute(
            select(BlockRow)
            .where(BlockRow.device_id == device_id)
            .order_by(BlockRow.block_index.desc())
        )
        .scalars()
        .first()
    )
    expected_index = (tail.block_index + 1) if tail else 0
    expected_prev = tail.block_hash if tail else GENESIS_HASH

    pub = load_public_key_pem(device.public_key_pem)
    result = verify_block_for_append(block, expected_index, expected_prev, pub)
    if not result.accepted:
        raise HTTPException(status_code=422, detail=result.reason)

    db.add(
        BlockRow(
            device_id=device_id,
            block_index=block.index,
            prev_hash=block.prev_hash,
            record_json=json.dumps(block.record.to_dict()),
            signature=block.signature,
            block_hash=block.block_hash,
            lat=payload.lat,
            lng=payload.lng,
            case_code=payload.case_code,
            dni=payload.dni,
            patient_name=payload.patient_name,
        )
    )
    db.commit()
    return SubmitResponse(**result.to_dict())


@router.get("/provenance/{device_id}", response_model=ChainResponse)
def get_chain(device_id: str, db: Session = Depends(get_db), user: User = _reader) -> ChainResponse:
    if db.get(Device, device_id) is None:
        raise HTTPException(status_code=404, detail="unknown_device")
    rows = (
        db.execute(
            select(BlockRow).where(BlockRow.device_id == device_id).order_by(BlockRow.block_index)
        )
        .scalars()
        .all()
    )
    # A11: solo 'admin' obtiene la PII completa; al resto se le enmascara (no se filtra PII de menores
    # a cualquier supervisor/lector). El record FIRMADO (8 campos) no contiene PII, así que la
    # integridad de la cadena no se ve afectada por este enmascarado.
    full_pii = _can_view_full_pii(user)
    blocks = [
        BlockSubmit(
            index=r.block_index,
            prev_hash=r.prev_hash,
            record=json.loads(r.record_json),
            signature=r.signature,
            block_hash=r.block_hash,
            lat=r.lat,
            lng=r.lng,
            case_code=r.case_code,
            dni=r.dni if full_pii else _mask_dni(r.dni),
            patient_name=r.patient_name if full_pii else _mask_name(r.patient_name),
        )
        for r in rows
    ]
    return ChainResponse(device_id=device_id, n_blocks=len(blocks), blocks=blocks)


@router.get("/provenance/{device_id}/verify", response_model=VerifyResponse)
def verify_chain(device_id: str, db: Session = Depends(get_db), _auth=_reader) -> VerifyResponse:
    device = db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="unknown_device")
    chain = _load_chain(db, device_id)
    pub = load_public_key_pem(device.public_key_pem)
    vr = chain.verify(lambda d: pub if d == device_id else None)
    return VerifyResponse(**vr.to_dict())


@router.get("/provenance/{device_id}/{index}/fhir")
def get_fhir(device_id: str, index: int, db: Session = Depends(get_db), _auth=_reader) -> dict:
    row = (
        db.execute(
            select(BlockRow).where(
                BlockRow.device_id == device_id, BlockRow.block_index == index
            )
        )
        .scalars()
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="block_not_found")
    return block_to_fhir_provenance(_row_to_block(row))


@router.get("/stats", response_model=StatsResponse)
def stats(db: Session = Depends(get_db), _auth=_reader) -> StatsResponse:
    n_devices = db.scalar(select(func.count()).select_from(Device)) or 0
    n_blocks = db.scalar(select(func.count()).select_from(BlockRow)) or 0
    return StatsResponse(devices=int(n_devices), blocks=int(n_blocks))


@router.get("/summary", response_model=SummaryResponse)
def summary(db: Session = Depends(get_db), _auth=_reader) -> SummaryResponse:
    """Resumen agregado para el dashboard en UNA sola respuesta (remedia el N+1: antes el cliente
    descargaba la cadena COMPLETA de cada dispositivo solo para contar/listar). La agregación de
    conteos se hace en SQL; solo la 'actividad reciente' lee la predicción del record_json.
    """
    # Conteo anemia/normal por dispositivo, en SQL (sin traer los bloques). Portátil PG/SQLite:
    # cuenta por substring sobre record_json. submit_block lo guarda con json.dumps por defecto
    # ("prediction": "anemia", CON espacio tras los dos puntos), así que el patrón incluye el espacio.
    is_anemia = func.sum(
        func.cast(BlockRow.record_json.like('%"prediction": "anemia"%'), Integer)
    )
    rows = db.execute(
        select(
            Device.device_id,
            Device.enrolled_at,
            func.count(BlockRow.id),
            is_anemia,
        )
        .outerjoin(BlockRow, BlockRow.device_id == Device.device_id)
        .group_by(Device.device_id, Device.enrolled_at)
        .order_by(Device.enrolled_at)
    ).all()

    per_device: List[DeviceAgg] = []
    total = anemia = 0
    for did, enrolled, n, n_anemia in rows:
        n = int(n or 0)
        a = int(n_anemia or 0)
        per_device.append(
            DeviceAgg(device_id=did, enrolled_at=str(enrolled), total=n, anemia=a, normal=n - a)
        )
        total += n
        anemia += a
    per_device.sort(key=lambda d: d.total, reverse=True)

    # Actividad reciente: las 8 evaluaciones más nuevas (por created_at), con su predicción/prob.
    recent_rows = (
        db.execute(select(BlockRow).order_by(BlockRow.created_at.desc()).limit(8)).scalars().all()
    )
    recent: List[RecentItem] = []
    for r in recent_rows:
        rec = json.loads(r.record_json)
        recent.append(
            RecentItem(
                device_id=r.device_id,
                prediction=rec.get("prediction", ""),
                probability=rec.get("probability", "0"),
                timestamp=rec.get("timestamp", ""),
            )
        )

    return SummaryResponse(
        total=total,
        anemia=anemia,
        normal=total - anemia,
        devices=len(per_device),
        per_device=per_device,
        recent=recent,
    )


@router.get("/geo", response_model=List[GeoPoint])
def geo_points(db: Session = Depends(get_db), _auth=_reader) -> List[GeoPoint]:
    """Tamizajes con ubicación (lat/lng) para el mapa epidemiológico. La ubicación es metadata de
    investigación NO firmada (el record firmado conserva sus 8 campos)."""
    rows = (
        db.execute(select(BlockRow).where(BlockRow.lat.is_not(None), BlockRow.lng.is_not(None)))
        .scalars()
        .all()
    )
    points: List[GeoPoint] = []
    for r in rows:
        rec = json.loads(r.record_json)
        points.append(
            GeoPoint(
                lat=float(r.lat),
                lng=float(r.lng),
                prediction=rec.get("prediction", ""),
                device_id=r.device_id,
                timestamp=rec.get("timestamp"),
            )
        )
    return points
