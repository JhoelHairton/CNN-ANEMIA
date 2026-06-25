# ADR 0004: ECDSA P-256 con Android Keystore en lugar de HMAC

- Fecha: 2026-05-28
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE6

## Contexto

Tras renombrar el módulo a "provenance criptográfico" (ADR 0003), se evaluaron mecanismos para firmar individualmente cada bloque de la cadena y proveer non-repudiation real. Las opciones consideradas fueron HMAC con clave compartida, ECDSA con clave per-device en software, y ECDSA con clave en hardware-backed Android Keystore.

El requisito clave es que la clave privada NO sea extraíble del dispositivo: aún con acceso root o flash del firmware, el atacante no debería poder generar firmas válidas.

## Decisión

Adoptar **ECDSA P-256 con Android Keystore** como mecanismo de firma per-device:

- Generación de par de claves en el primer arranque con `KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore")`.
- `KeyGenParameterSpec` con `setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))`.
- Intento de `setIsStrongBoxBacked(true)` con fallback a TEE estándar vía `try/catch StrongBoxUnavailableException`.
- La clave pública se envía al servidor en el enrollment del dispositivo.
- Cada `ProvenanceBlock` se firma con `Signature.getInstance("SHA256withECDSA")` sobre el JSON canónico.

## Consecuencias

### Positivas
- La clave privada **nunca sale del TEE** (Trusted Execution Environment).
- Non-repudiation real: el servidor verifica que solo el dispositivo específico generó el registro.
- Cierra el agujero pre-sync de la versión "blockchain" original.
- Funciona en Android 9+ (~95% del parque actual peruano).
- ECDSA P-256 firma rápida (5-15 ms por firma; no es cuello de botella).
- Cumplimiento de Ley 29733 sobre datos biométricos sensibles.

### Negativas
- Requiere Android API 24+ (Min SDK del proyecto, ya cumplido).
- Si el dispositivo se resetea de fábrica, la clave privada se pierde y los registros previos no son re-verificables (mitigación: política de retención + sync inmediato cuando posible).
- Persona B debe estudiar criptografía Android Keystore (~4-6 horas, distribuibles meses 1-4).

### Neutras
- StrongBox no es indispensable (solo Pixel 3+, Galaxy S20+); TEE estándar es suficiente para tesis.

## Alternativas consideradas

- **HMAC con clave compartida cliente-servidor**: rechazado por imposibilidad de non-repudiation (servidor también conoce la clave) y por dificultad de gestión segura de la clave en el APK.
- **ECDSA con clave en SharedPreferences cifradas**: rechazado por extraibilidad con acceso root.
- **RSA-2048**: viable pero ECDSA P-256 es más rápido y produce firmas más pequeñas.
- **Ed25519**: superior técnicamente, pero Android Keystore tiene soporte estable para P-256 desde API 23.

## Referencias

- Android Developer Docs: Android Keystore System. https://developer.android.com/privacy-and-security/keystore
- NIST FIPS 186-5: Digital Signature Standard (ECDSA).
- NIST SP 800-57 Part 1 Rev. 5. Recommendation for Key Management.
- ADR 0003 (relacionado: provenance en lugar de blockchain).
