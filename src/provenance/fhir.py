"""Exportacion de un ProvenanceBlock a recurso FHIR Provenance R4 (OE6, ADR 0003).

Se construye el JSON segun la spec HL7 FHIR R4 (https://hl7.org/fhir/R4/provenance.html)
sin libreria externa. Permite interoperar con HIS/MINSA a futuro. Campos clave:
    - target   : a que apunta (la prediccion / Observation).
    - recorded : cuando se registro.
    - agent    : quien (el dispositivo, via identifier).
    - entity   : insumos (imagen por hash, modelo por id@hash) -> trazabilidad.
    - signature: firma ECDSA-SHA256, data en base64.

Conformidad R4 (corrige desviaciones detectadas en auditoria):
    - signature.type: Coding(1..*) del value set R4 `signature-type`
      (system urn:iso-astm:E1762-95:2013). Describe el PROPOSITO de la firma
      ("Author's Signature", OID 1.2.840.10065.1.12.1.1), NO el algoritmo.
    - El algoritmo de firma (ecdsa-with-SHA256, OID 1.2.840.10045.4.3.2) NO es
      un elemento de Signature en R4; se publica como extension propia
      (signature.extension/signatureAlgorithm) y via signature.sigFormat.
    - entity.role: code del value set requerido R4 `provenance-entity-role`
      ("source" es un code valido del set {derivation|revision|quotation|source|removal}).
    - agent.type: CodeableConcept del value set R4 `provenance-agent-type`
      (code "author", system provenance-participant-type).
El enlace de cadena (prev_hash/block_hash) se adjunta como extension.
"""
from __future__ import annotations

import base64

from src.provenance.chain import ProvenanceBlock

# Algoritmo de firma (ecdsa-with-SHA256). En FHIR R4 el recurso Signature NO tiene
# elemento de algoritmo; se expone como extension propia y via sigFormat (no en .type).
_ECDSA_SHA256_OID = "1.2.840.10045.4.3.2"  # ecdsa-with-SHA256 (RFC 5758)
# Proposito de la firma segun ISO ASTM E1762-95:2013 (value set R4 `signature-type`).
_SIGTYPE_SYSTEM = "urn:iso-astm:E1762-95:2013"
_SIGTYPE_AUTHOR_CODE = "1.2.840.10065.1.12.1.1"  # Author's Signature
_SIGTYPE_AUTHOR_DISPLAY = "Author's Signature"
_EXT_BASE = "https://github.com/UPeU/anemia-cnn-provenance/fhir/StructureDefinition"


def block_to_fhir_provenance(block: ProvenanceBlock) -> dict:
    """Convierte un bloque firmado en un recurso FHIR Provenance R4 (dict)."""
    rec = block.record
    sig_b64 = base64.b64encode(bytes.fromhex(block.signature)).decode("ascii")

    return {
        "resourceType": "Provenance",
        "id": rec.record_id,
        "meta": {"profile": [f"{_EXT_BASE}/AnemiaProvenance"]},
        "target": [
            {
                "reference": f"Observation/{rec.record_id}",
                "display": f"Clasificacion de anemia ({rec.prediction}, p={rec.probability})",
            }
        ],
        "recorded": rec.timestamp,
        "agent": [
            {
                "type": {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/provenance-participant-type",
                            "code": "author",
                            "display": "Author",
                        }
                    ]
                },
                "who": {
                    "identifier": {"system": "urn:anemia:device", "value": rec.device_id}
                },
            }
        ],
        "entity": [
            {
                "role": "source",
                "what": {
                    "identifier": {
                        "system": "urn:anemia:image-sha256",
                        "value": rec.image_sha256,
                    },
                    "display": "Imagen conjuntival (hash SHA-256)",
                },
            },
            {
                "role": "source",
                "what": {
                    "identifier": {
                        "system": "urn:anemia:model",
                        "value": f"{rec.model_id}@{rec.model_sha256}",
                    },
                    "display": "Modelo TFLite (id@sha256)",
                },
            },
        ],
        "signature": [
            {
                # R4: Signature.type = PROPOSITO de la firma (no el algoritmo).
                # Code del value set `signature-type` (ISO ASTM E1762-95:2013).
                "type": [
                    {
                        "system": _SIGTYPE_SYSTEM,
                        "code": _SIGTYPE_AUTHOR_CODE,
                        "display": _SIGTYPE_AUTHOR_DISPLAY,
                    }
                ],
                "when": rec.timestamp,
                "who": {
                    "identifier": {"system": "urn:anemia:device", "value": rec.device_id}
                },
                # El algoritmo no es un elemento de Signature en R4: se declara como
                # extension propia (Coding con el OID ecdsa-with-SHA256) y via sigFormat.
                "extension": [
                    {
                        "url": f"{_EXT_BASE}/signatureAlgorithm",
                        "valueCoding": {
                            "system": "urn:ietf:rfc:5758",
                            "code": _ECDSA_SHA256_OID,
                            "display": "ecdsa-with-SHA256",
                        },
                    }
                ],
                "sigFormat": "application/octet-stream",
                "data": sig_b64,
            }
        ],
        "extension": [
            {"url": f"{_EXT_BASE}/blockIndex", "valueInteger": block.index},
            {"url": f"{_EXT_BASE}/prevHash", "valueString": block.prev_hash},
            {"url": f"{_EXT_BASE}/blockHash", "valueString": block.block_hash},
        ],
    }
