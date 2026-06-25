"""ECDSA P-256 (secp256r1): keygen, firma y verificacion (OE6, ADR 0004).

Interoperabilidad con Android Keystore (clave hardware-backed, no extraible):
    - Android: Signature.getInstance("SHA256withECDSA") -> firma DER (ASN.1 SEQUENCE r,s).
    - Android: clave publica exportada como X.509 SubjectPublicKeyInfo (DER/PEM).
    - `cryptography` usa exactamente esos formatos, por lo que el servidor Python verifica
      firmas generadas por el dispositivo Android (non-repudiation real).

La clave privada del servidor (si la hubiera) NO interviene en la verificacion: el servidor
solo guarda la clave PUBLICA enrolada por dispositivo. La privada vive en el TEE del telefono.
"""
from __future__ import annotations

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

_SIGN_ALGO = ec.ECDSA(hashes.SHA256())  # "SHA256withECDSA"


def generate_keypair() -> ec.EllipticCurvePrivateKey:
    """Genera un par de claves ECDSA secp256r1 (simula la generacion en el dispositivo)."""
    return ec.generate_private_key(ec.SECP256R1())


def public_key_pem(private_key: ec.EllipticCurvePrivateKey) -> str:
    """Clave publica en PEM X.509 (lo que el dispositivo envia al enrolarse)."""
    return (
        private_key.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("ascii")
    )


def load_public_key_pem(pem: str) -> ec.EllipticCurvePublicKey:
    """Carga una clave publica PEM X.509 enrolada."""
    key = serialization.load_pem_public_key(pem.encode("ascii"))
    if not isinstance(key, ec.EllipticCurvePublicKey):
        raise ValueError("La clave enrolada no es ECDSA.")
    return key


def sign(private_key: ec.EllipticCurvePrivateKey, data: bytes) -> bytes:
    """Firma DER (ASN.1) de `data` con SHA256withECDSA."""
    return private_key.sign(data, _SIGN_ALGO)


def verify(public_key: ec.EllipticCurvePublicKey, signature: bytes, data: bytes) -> bool:
    """Verifica una firma DER. Devuelve True/False (no lanza)."""
    try:
        public_key.verify(signature, data, _SIGN_ALGO)
        return True
    except InvalidSignature:
        return False


def sign_hex(private_key: ec.EllipticCurvePrivateKey, data: bytes) -> str:
    """Firma DER en hexadecimal (para almacenar en JSON)."""
    return sign(private_key, data).hex()


def verify_hex(public_key: ec.EllipticCurvePublicKey, signature_hex: str, data: bytes) -> bool:
    """Verifica una firma DER dada en hexadecimal."""
    try:
        return verify(public_key, bytes.fromhex(signature_hex), data)
    except ValueError:
        return False
