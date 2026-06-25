# ADR 0018: Plataforma de usuarios — autenticación JWT + roles (supera ADR 0017)

- Fecha: 2026-05-31
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE7 (backend/dashboard), OE5 (móvil)
- Supersede: ADR 0017 (auth como trabajo futuro / TOFU)

## Contexto

La auditoría multi-agente marcó como hallazgo ALTO que el backend no tenía autenticación: cualquiera
podía leer el dashboard y `POST /api/devices` permitía sobreescribir la clave de un dispositivo
(mitigado parcialmente con trust-on-first-use, ADR 0017). Además, el usuario pidió que la app y la
web funcionen como una **aplicación real** (usuarios, login, menús, roles), no como un demostrador.

Importante: la garantía criptográfica de **non-repudiation a nivel de firma se mantiene** — la firma
ECDSA prueba que quien posee la clave privada (en el TEE del dispositivo, no exportable) firmó el
bloque. El gap que cierra este ADR es de **control de acceso a la API y de gestión de usuarios**, no
de la primitiva criptográfica.

## Decisión

Implementar una **plataforma de usuarios** con autenticación **JWT (HS256)** y **control de acceso
por rol jerárquico**, conservando el modelo criptográfico de provenance ya existente.

1. **Roles jerárquicos:** `promotor` (1) < `supervisor` (2) < `admin` (3).
   - **promotor** — personal de salud (app móvil): vía de escritura (enroll/submit).
   - **supervisor** — coordinador (web): lectura del dashboard (stats, dispositivos, cadenas, FHIR).
   - **admin** — investigador (web): lo anterior + gestión de usuarios.
2. **Modelo de seguridad:** la **vía de escritura** (`POST /api/devices`, `POST /api/provenance`)
   está autenticada **criptográficamente por la firma ECDSA del dispositivo** (Android Keystore) —
   no repudiable y más fuerte que un bearer token. El **JWT controla el acceso a la API y el rol**,
   no reemplaza la firma del dispositivo. Así, comprometer una sesión web no permite forjar bloques
   (haría falta la clave privada del Keystore, no exportable).
3. **Implementación (backend):**
   - `app/security.py`: hashing **bcrypt directo** (evita el warning de passlib 1.7.4 + bcrypt 4.x;
     trunca a 72 bytes), tokens con `python-jose`, `get_current_user` y `require_min_role(...)`.
   - `app/models.py`: tabla `users` (username único, hashed_password, role, is_active).
   - `app/auth_api.py`: `POST /api/auth/login`, `GET /api/auth/me`, CRUD `/api/users` (admin).
   - `provenance_api.py`: enroll/submit → `promotor+`; stats/devices/chain/verify/fhir → `supervisor+`.
   - Seed de un **admin inicial** al arrancar, tomando usuario y contraseña de las variables de
     entorno `ADMIN_USERNAME` / `ADMIN_PASSWORD`.
   - Secreto de firma desde la variable de entorno `JWT_SECRET`.

## Consecuencias

### Positivas

- Cierra el hallazgo ALTO de la auditoría: el acceso al dashboard queda autenticado y por rol.
- Sin dependencias nuevas (`python-jose`, `passlib[bcrypt]`, `python-multipart` ya estaban).
- 27 tests del backend en verde (login, `/me`, RBAC, CRUD, protección de endpoints); validado en vivo.
- Mantiene intacta la garantía de provenance: la escritura sigue atada a la firma ECDSA del dispositivo.

### Negativas

- La app Android (build anterior) y la web sin login dejan de sincronizar/leer hasta añadirles login.
- Introduce gestión de cuentas de personal de salud → datos personales (Ley 29733): contraseñas
  hasheadas y mínimo necesario, pero amplía la superficie a proteger.

### Neutras

- Las credenciales del admin inicial y el `JWT_SECRET` se gestionan vía entorno (`.env`), no en código;
  su endurecimiento (secreto obligatorio, contraseña forzada, rotación) se aborda fuera de este ADR.

## Alternativas consideradas

- **Mantener solo TOFU (ADR 0017) sin login:** rechazado — no satisface el requisito de "aplicación
  real" con usuarios/roles ni protege la lectura del dashboard (PII de menores accesible sin auth).
- **API key compartida:** rechazado — no da identidad por usuario ni control de acceso por rol;
  mitigación más débil que JWT + RBAC.
- **OAuth2/OIDC con proveedor externo (Keycloak/Auth0):** rechazado por alcance — añade
  infraestructura y dependencias desproporcionadas para un prototipo académico en red local.

## Referencias

- ADR 0017 (enrollment TOFU; reemplazado por este ADR), ADR 0003 (provenance criptográfico),
  ADR 0004 (ECDSA + Keystore), ADR 0015 (frontend dockerizado).
- Hallazgo de auditoría (2026-05-31): backend sin autenticación; acceso al dashboard sin control.
- Implementación: `dashboard/backend/app/security.py`, `app/auth_api.py`, `app/models.py`,
  `app/provenance_api.py`.

## Trabajo futuro (fuera de este ADR)

Refresh tokens, recuperación de contraseña, bloqueo por intentos de login, registro de auditoría de
accesos, multi-establecimiento, rotación de `JWT_SECRET` y expiración configurable por política.
