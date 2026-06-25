# ADR 0017: Endurecimiento de enrollment (trust-on-first-use) y autenticación de API como trabajo futuro

- Fecha: 2026-05-31
- Estado: reemplazado por ADR-0018
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE6, OE7

## Contexto

Una auditoría de seguridad detectó (severidad ALTA, confirmada por dos auditores independientes)
que el backend de provenance **no implementa autenticación** en los endpoints `/api`. En
particular, `POST /api/devices` permitía **reemplazar la clave pública** de un dispositivo ya
enrolado, lo que abriría un secuestro de identidad: un atacante podría sustituir la clave de un
dispositivo legítimo y, con ella, firmar y enviar bloques que el servidor aceptaría como suyos.
El `JWT_SECRET` está declarado en el entorno (docker-compose / .env) pero nunca se implementó.

Importante: la garantía criptográfica de **non-repudiation a nivel de firma se mantiene** — la
firma ECDSA prueba que quien posee la clave privada firmó el bloque; el TEE del dispositivo no la
expone. El gap es de **control de acceso a la API**, no de la primitiva criptográfica.

## Decisión

1. **Trust-on-first-use (TOFU)** en el enrollment: una vez que un `device_id` queda enrolado con
   una clave pública, **no se permite reemplazarla por otra distinta** sin autenticación; el
   intento devuelve `409 Conflict`. Re-enrolar con la **misma** clave sigue siendo idempotente
   (la app lo hace en cada sync). Esto **cierra el ataque más dañino** (secuestro de la clave de
   un dispositivo existente) con coste casi nulo.
2. **Autenticación completa de la API = trabajo futuro**, documentado explícitamente: para un
   despliegue real, los endpoints de escritura (`/devices`, `/provenance`) requerirían
   autenticación (p.ej. JWT por operador, *device attestation* de Play Integrity, o mTLS), y los
   de lectura podrían restringirse al origen del dashboard.

## Consecuencias

### Positivas
- Se elimina el vector de reemplazo de clave (lo más grave) de inmediato y con un test.
- Honestidad: la limitación de autenticación queda declarada como alcance de prototipo.
- La app no se ve afectada (re-enrola siempre con su misma clave del Keystore → idempotente).

### Negativas
- Persiste la ausencia de autenticación en `POST /api/provenance` y en las consultas: en una red
  abierta, un atacante aún podría enrolar dispositivos NUEVOS o consultar cadenas. Aceptable para
  un **prototipo académico en red local controlada**, NO para producción.

### Neutras
- CORS abierto y `usesCleartextTraffic` (HTTP) son coherentes con el mismo alcance de prototipo
  (ver hallazgos de auditoría); en producción se usarían HTTPS y orígenes restringidos.

## Alternativas consideradas

- **Implementar JWT/auth completo ahora**: rechazado por alcance — excede el foco de la tesis
  (la contribución es el provenance criptográfico, ya validado e2e) y el prototipo corre en red
  local. Queda como trabajo futuro priorizado.
- **API key compartida**: mitigación parcial; no da identidad por dispositivo ni resuelve el
  reemplazo de clave de forma más fuerte que TOFU.
- **No cambiar nada**: rechazado — el reemplazo de clave es un riesgo real y barato de cerrar.

## Referencias

- Hallazgo de auditoría (2026-05-31): backend sin autenticación; `POST /api/devices` sobrescribe clave.
- ADR 0003 (provenance criptográfico), ADR 0004 (ECDSA + Keystore).
- Implementación: `dashboard/backend/app/provenance_api.py` (enroll_device, 409) + test.
