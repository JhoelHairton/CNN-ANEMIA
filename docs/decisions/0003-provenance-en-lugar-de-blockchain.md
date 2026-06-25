# ADR 0003: Renombrar "blockchain" a "provenance criptográfico"

- Fecha: 2026-05-28
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE6

## Contexto

La versión preliminar del proyecto denominaba al módulo de OE6 como "blockchain ligera". El módulo implementaba realmente una hash chain SHA-256 almacenada en SQLCipher local, sin red P2P, sin consenso distribuido, sin replicación. Una auditoría técnica detectó que llamar "blockchain" a esa primitiva es abuso terminológico que cualquier jurado con base en sistemas distribuidos cuestionará.

Adicionalmente, la hash chain sin firma per-device tiene un agujero conceptual: un atacante con acceso al dispositivo puede recalcular toda la cadena tras alterar un bloque, porque SHA-256 es una primitiva pública. No hay non-repudiation.

## Decisión

1. Renombrar el módulo de "blockchain" a "**provenance criptográfico**" o equivalentes técnicamente precisos: "tamper-evident audit log", "append-only hash chain con firma per-device", "cryptographic provenance chain".
2. Cerrar el agujero pre-sync agregando firma ECDSA P-256 con clave hardware-backed (ver ADR 0004).
3. Exportar los registros como recurso FHIR Provenance R4 para integración con sistemas HL7.

## Consecuencias

### Positivas
- Defensa técnica precisa ante jurado experto.
- Alineación con literatura académica (Crosby & Wallach USENIX 2009, RFC 6962).
- Integración con FHIR R4 abre puerta a interoperabilidad con HIS-MINSA en el futuro.
- Evita riesgo regulatorio (DIGEMID/FDA penalizan claims técnicos no sustentados).

### Negativas
- Reescritura de documentación previa (PPI, vault Obsidian) ya realizada en Ruta B.
- Términos más técnicos pueden requerir más explicación en presentaciones a públicos no técnicos.

## Alternativas consideradas

- **Mantener "blockchain ligera" + admitir limitaciones**: rechazado por riesgo académico real ante jurado informado.
- **Implementar blockchain real (Hyperledger Fabric)**: overkill operativo para tesis; requiere múltiples nodos.
- **Verifiable Credentials W3C (VC 2.0)**: maduro pero curva de aprendizaje alta y poco mainstream en salud pública.

## Referencias

- Crosby, S. & Wallach, D. (2009). Efficient Data Structures for Tamper-Evident Logging. USENIX Security.
- RFC 6962. Certificate Transparency.
- HL7 FHIR R4 Provenance: https://www.hl7.org/fhir/R4/provenance.html
- Wu & Wang (2024). Frontiers in Digital Health.
