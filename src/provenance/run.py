"""CLI demo de OE6: provenance criptografico de extremo a extremo.

Simula el flujo real:
    1. El dispositivo genera su par ECDSA P-256 (en Android: Keystore, clave no extraible).
    2. Enrolamiento: la clave publica se registra en el servidor.
    3. Por cada inferencia se crea un ProvenanceRecord (hash REAL de la imagen + del modelo
       .tflite desplegado + prediccion) y se firma como bloque encadenado.
    4. El servidor verifica firma + enlace + secuencia y lo anexa (append-only).
    5. Se exporta un bloque a FHIR Provenance R4.
    6. Se demuestra deteccion de manipulacion (tampering) y non-repudiation.

Uso:
    docker compose exec ml python -m src.provenance.run --n-records 5

Genera:
    data/processed/provenance_contract.json   (contrato cripto/canonico para Kotlin)
    results/reports/oe6_provenance_demo.json   (resultado de la demo)
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import List, Optional

import numpy as np

from src.provenance.canonical import (
    GENESIS_HASH,
    sha256_file,
    sha256_hex,
    format_float,
    canonical_bytes,
)
from src.provenance.chain import (
    ProvenanceChain,
    ProvenanceRecord,
    block_message,
    new_record_id,
    utc_now_iso,
)
from src.provenance.fhir import block_to_fhir_provenance
from src.provenance.keys import generate_keypair, public_key_pem, sign_hex
from src.provenance.server import ProvenanceServer
from src.utils.config import load_config

# Fuente unica de verdad del model_id: el modelo realmente DESPLEGADO y FIRMADO en el
# dispositivo Android (app/src/main/assets/mobilenet_v3_small_rgb_fp16.tflite,
# AnemiaClassifier.MODEL_ASSET / Provenance.MODEL_ID). El provenance debe nombrar el modelo
# que produjo la inferencia firmada; por eso la demo y el contrato usan este mismo id (FP16),
# no el INT8 (que en este proyecto degrada el AUC y no es el desplegado en el cliente).
DEPLOYED_MODEL_ID = "mobilenet_v3_small_rgb_fp16"


def deployed_model_id(color_space: str = "rgb", precision: str = "fp16") -> str:
    """model_id canonico del modelo desplegado (debe coincidir con Android Provenance.MODEL_ID)."""
    return f"mobilenet_v3_small_{color_space}_{precision}"


def provenance_contract() -> dict:
    """Contrato cripto/canonico para reproducir en Android (Kotlin)."""
    return {
        "signature_algorithm": "ECDSA",
        "curve": "secp256r1 (NIST P-256)",
        "hash": "SHA-256",
        "android_algorithm": "SHA256withECDSA",
        "signature_encoding": "DER (ASN.1 SEQUENCE r,s), almacenado en hex",
        "public_key_format": "X.509 SubjectPublicKeyInfo (PEM)",
        "canonicalization": (
            "json sort_keys=True (orden por code-point), separators=(',',':'), "
            "ensure_ascii=False, UTF-8; claves del payload ASCII; "
            "PROHIBIDO float (probabilidad como string de 6 decimales)"
        ),
        "block_message": "canonical({'index','prev_hash','record'})",
        "block_hash": "SHA-256(block_message) en hex",
        "genesis_prev_hash": GENESIS_HASH,
        # model_id que el dispositivo firma (debe ser identico en Android Provenance.MODEL_ID).
        "model_id": DEPLOYED_MODEL_ID,
        "fhir": (
            "Provenance R4; signature.type = proposito (Author's Signature, "
            "OID 1.2.840.10065.1.12.1.1); algoritmo ecdsa-with-SHA256 "
            "(OID 1.2.840.10045.4.3.2) en signature.extension/signatureAlgorithm"
        ),
        "note": "La clave privada vive en el TEE (Android Keystore); el servidor solo guarda la publica (ADR 0004).",
    }


def _safe_file_hash(path: Path, fallback_tag: str) -> str:
    """SHA-256 de un archivo real; si no existe, hash de un placeholder (demo robusta)."""
    try:
        if path.exists():
            return sha256_file(str(path))
    except OSError:
        pass
    return sha256_hex(f"placeholder:{fallback_tag}".encode("utf-8"))


def run_demo(
    config_path: Optional[Path] = None,
    n_records: int = 5,
    color_space: str = "rgb",
) -> dict:
    """Ejecuta la demo de provenance criptografico de OE6."""
    cfg = load_config(config_path) if config_path else load_config()
    dataset_root = Path(cfg["dataset"]["raw_path"])
    partition_path = Path(cfg["dataset"]["partition_file"])
    rng = np.random.default_rng(int(cfg["reproducibility"]["seed"]))

    print("=== OE6: Provenance criptografico (ECDSA P-256 + cadena tamper-evident + FHIR) ===")

    # Contrato para Kotlin
    contract = provenance_contract()
    contract_path = Path("data/processed/provenance_contract.json")
    contract_path.parent.mkdir(parents=True, exist_ok=True)
    contract_path.write_text(json.dumps(contract, indent=2), encoding="utf-8")
    print(f"Contrato cripto guardado: {contract_path}")

    # 1-2. Dispositivo + enrolamiento
    device_id = "device-demo-001"
    private_key = generate_keypair()
    pub_pem = public_key_pem(private_key)
    server = ProvenanceServer()
    server.enroll(device_id, pub_pem)
    print(f"Dispositivo {device_id} enrolado (clave publica P-256 registrada).")

    # Hashes reales: modelo .tflite desplegado + imagenes de test.
    # Se usa la misma precision (FP16) que el modelo firmado en el dispositivo Android,
    # para que el model_id del provenance sea consistente cross-platform (Android/contrato/demo).
    model_id = deployed_model_id(color_space, precision="fp16")
    model_path = Path("models") / f"{model_id}.tflite"
    model_hash = _safe_file_hash(model_path, model_id)
    print(f"Modelo: {model_id} sha256={model_hash[:16]}...")

    test_paths: List[str] = []
    if partition_path.exists():
        test_paths = json.loads(partition_path.read_text(encoding="utf-8")).get("test", [])

    # 3-4. Crear, firmar y submitir bloques
    client_chain = ProvenanceChain()
    submissions = []
    for i in range(n_records):
        rel = test_paths[i] if i < len(test_paths) else f"synthetic_{i}.jpg"
        image_hash = _safe_file_hash(dataset_root / rel, rel)
        prob = float(rng.uniform(0.05, 0.95))
        record = ProvenanceRecord(
            record_id=new_record_id(),
            device_id=device_id,
            timestamp=utc_now_iso(),
            image_sha256=image_hash,
            model_id=model_id,
            model_sha256=model_hash,
            prediction="anemia" if prob >= 0.5 else "normal",
            probability=format_float(prob),
        )
        block = client_chain.append_record(record, private_key)  # dispositivo firma
        res = server.submit_block(block)  # servidor verifica + anexa
        submissions.append(res.to_dict())
    print(f"{n_records} bloques creados, firmados y enviados. Aceptados: "
          f"{sum(1 for s in submissions if s['accepted'])}/{n_records}")

    # 5. Verificacion completa de la cadena del servidor
    vr = server.verify_device_chain(device_id)
    print(f"Verificacion cadena servidor: valid={vr.valid}, n_blocks={vr.n_blocks}, "
          f"errores={len(vr.errors)}")

    # 6a. Manipulacion simple: alterar un record -> block_hash + firma fallan
    tampered = ProvenanceChain.from_dict(copy.deepcopy(server.get_chain(device_id).to_dict()))
    object.__setattr__(tampered.blocks[1].record, "prediction",
                       "normal" if tampered.blocks[1].record.prediction == "anemia" else "anemia")
    vr_tamper = tampered.verify(server.resolver)

    # 6b. Non-repudiation: el atacante recalcula block_hash para que cuadre, pero NO puede
    # re-firmar sin la clave privada del TEE -> la firma sigue fallando.
    forged = ProvenanceChain.from_dict(copy.deepcopy(server.get_chain(device_id).to_dict()))
    b = forged.blocks[1]
    object.__setattr__(b.record, "probability", "0.123456")
    new_msg = block_message(b.index, b.prev_hash, b.record)
    object.__setattr__(b, "block_hash", sha256_hex(new_msg))  # recalcula hash (SHA256 publico)
    vr_forge = forged.verify(server.resolver)

    # FHIR del primer bloque
    fhir_resource = block_to_fhir_provenance(server.get_chain(device_id).blocks[0])

    summary = {
        "device_id": device_id,
        "model_id": model_id,
        "model_sha256": model_hash,
        "n_records": n_records,
        "submissions": submissions,
        "chain_verification": vr.to_dict(),
        "tamper_demo": {
            "altered_field": "record.prediction (bloque 1)",
            "valid_after_tamper": vr_tamper.valid,
            "errors": vr_tamper.errors,
        },
        "non_repudiation_demo": {
            "attack": "alterar record + recalcular block_hash (sin clave privada)",
            "valid_after_forge": vr_forge.valid,
            "errors": vr_forge.errors,
        },
        "fhir_provenance_sample": fhir_resource,
        "contract_path": str(contract_path),
    }

    out_dir = Path("results/reports")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "oe6_provenance_demo.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Impresion legible
    print("\n=== Resultados ===")
    print(f"Cadena integra (sin tocar):        valid={vr.valid}")
    print(f"Tras alterar un record:            valid={vr_tamper.valid} "
          f"(detectado: {vr_tamper.errors[0] if vr_tamper.errors else '-'})")
    print(f"Tras alterar + recalcular hash:    valid={vr_forge.valid} "
          f"(detectado: {vr_forge.errors[0] if vr_forge.errors else '-'})")
    print(f"FHIR Provenance R4: recurso de ejemplo generado ({fhir_resource['resourceType']}).")
    print(f"\nResultados: {out_path}")
    return summary


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="OE6 demo provenance criptografico")
    parser.add_argument("--n-records", type=int, default=5)
    parser.add_argument("--color-space", default="rgb", choices=["rgb", "hsv", "lab"])
    parser.add_argument("--config", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        run_demo(config_path=args.config, n_records=args.n_records, color_space=args.color_space)
    except Exception as e:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
