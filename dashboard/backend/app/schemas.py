"""Esquemas Pydantic v2 de la API de provenance (OE7).

El RecordIn refleja ProvenanceRecord de src.provenance (solo strings: contrato sin floats).
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class EnrollRequest(BaseModel):
    device_id: str = Field(min_length=1, max_length=128)
    # Una clave publica P-256 en PEM ocupa ~250 B; 4 KB deja margen amplio y frena DoS por payload.
    public_key_pem: str = Field(min_length=1, max_length=4096)


class EnrollResponse(BaseModel):
    device_id: str
    enrolled: bool


class RecordIn(BaseModel):
    # 'model_id'/'model_sha256' chocan con el namespace protegido 'model_' de pydantic v2
    model_config = ConfigDict(protected_namespaces=())

    # Limites de longitud (DoS por payload, hallazgo backend medio): el contrato sigue siendo
    # "solo strings"; aqui solo se acota el TAMANO maximo razonable de cada campo, sin imponer
    # formato (eso es un endurecimiento aparte). Los SHA-256 hex son 64 chars; se deja margen.
    record_id: str = Field(min_length=1, max_length=128)
    device_id: str = Field(min_length=1, max_length=128)
    timestamp: str = Field(min_length=1, max_length=64)
    image_sha256: str = Field(min_length=1, max_length=128)
    model_id: str = Field(min_length=1, max_length=128)
    model_sha256: str = Field(min_length=1, max_length=128)
    prediction: str = Field(min_length=1, max_length=32)
    probability: str = Field(min_length=1, max_length=32)


class BlockSubmit(BaseModel):
    index: int
    # Hashes SHA-256 (64 hex) y firma ECDSA P-256 (DER+base64, ~120 chars); se acota con margen
    # para frenar DoS por payload sin rechazar entradas validas (hallazgo backend medio).
    prev_hash: str = Field(min_length=1, max_length=128)
    record: RecordIn
    signature: str = Field(min_length=1, max_length=512)
    block_hash: str = Field(min_length=1, max_length=128)
    # Metadata de investigación (opcional, NO firmada): ubicación + código de caso anónimo.
    lat: Optional[float] = None
    lng: Optional[float] = None
    case_code: Optional[str] = Field(default=None, max_length=64)
    # PII OPCIONAL (vacío = anónimo): DNI y nombre del paciente. Longitudes alineadas con el
    # esquema ORM (dni VARCHAR(20), patient_name VARCHAR(160)).
    dni: Optional[str] = Field(default=None, max_length=20)
    patient_name: Optional[str] = Field(default=None, max_length=160)


class GeoPoint(BaseModel):
    lat: float
    lng: float
    prediction: str
    device_id: str
    timestamp: Optional[str] = None


class SubmitResponse(BaseModel):
    accepted: bool
    index: Optional[int] = None
    block_hash: Optional[str] = None
    reason: Optional[str] = None


class ChainResponse(BaseModel):
    device_id: str
    n_blocks: int
    blocks: List[BlockSubmit]


class VerifyResponse(BaseModel):
    valid: bool
    n_blocks: int
    errors: List[str]
    first_invalid_index: Optional[int] = None


class StatsResponse(BaseModel):
    devices: int
    blocks: int


class DeviceSummary(BaseModel):
    device_id: str
    enrolled_at: str
    n_blocks: int


# ---- Resumen agregado (1 request en vez de N cadenas; remedia el N+1 del dashboard) ----


class DeviceAgg(BaseModel):
    device_id: str
    enrolled_at: str
    total: int
    anemia: int
    normal: int


class RecentItem(BaseModel):
    device_id: str
    prediction: str
    probability: str
    timestamp: str


class SummaryResponse(BaseModel):
    total: int
    anemia: int
    normal: int
    devices: int
    per_device: List[DeviceAgg]
    recent: List[RecentItem]


# ---- Auth / usuarios (plataforma completa, ADR 0018) ----


class LoginRequest(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    full_name: str
    role: str


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    full_name: str = ""
    role: str = "promotor"


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    role: str
    is_active: bool


class ChangePassword(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6, max_length=128)
