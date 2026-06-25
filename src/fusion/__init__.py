"""OE3: Fusion tardia con metadatos clinicos y estudio de ablacion A0-A3.

Contrato de metadata (ADR 0004): 3 dims = edad Z-score + genero one-hot (2 dims).
El mean/std de la edad se calcula SOBRE EL TRAIN y se guarda en
metadata_contract.json para que Android use EXACTAMENTE esos valores.

Configuraciones de ablacion (responden H3):
    A0: solo imagen (baseline)        A2: imagen + genero
    A1: imagen + edad                 A3: imagen + edad + genero

Comparacion estadistica: McNemar pareado con correccion Holm + power analysis.
"""
from src.fusion.ablation import AblationConfigResult, run_ablation
from src.fusion.metadata import (
    ABLATION_CONFIGS,
    MetadataStats,
    build_metadata_matrix,
    build_metadata_vector,
    compute_metadata_stats,
    metadata_dims,
    save_metadata_contract,
)
from src.fusion.models import build_fusion_model, is_fusion_config

__all__ = [
    "ABLATION_CONFIGS",
    "MetadataStats",
    "AblationConfigResult",
    "build_fusion_model",
    "is_fusion_config",
    "build_metadata_matrix",
    "build_metadata_vector",
    "compute_metadata_stats",
    "metadata_dims",
    "save_metadata_contract",
    "run_ablation",
]
