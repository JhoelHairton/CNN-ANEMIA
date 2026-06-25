# Dashboard de provenance (OE7-frontend)

Interfaz web (React + Vite) que supervisa el backend de provenance (OE7): vigilancia
epidemiológica, dispositivos enrolados, registro auditable de clasificaciones, cadena firmada de
cada dispositivo, verificación de la cadena, export FHIR Provenance R4 y **gestión de usuarios**.

Es una **SPA multi-vista con autenticación** (login, roles y menú por área), no un demostrador de
solo lectura. Decisiones relevantes:

- **Autenticación JWT + roles jerárquicos** `promotor` < `supervisor` < `admin`
  ([ADR 0018](../../docs/decisions/0018-plataforma-auth-jwt-roles.md), supera al enrollment TOFU del
  [ADR 0017](../../docs/decisions/0017-autenticacion-backend-tofu.md)).
- **Dockerizado** con build de producción servido por nginx
  ([ADR 0015](../../docs/decisions/0015-dockerizar-frontend.md)); el desarrollo sigue siendo nativo
  con Vite.

> Nota: la vía de **escritura** (enroll/submit de bloques) está autenticada criptográficamente por
> la **firma ECDSA del dispositivo** (Android Keystore); el JWT controla el acceso a la API y el rol,
> no reemplaza la firma del dispositivo.

## Requisitos
- **Node.js 18+** (recomendado 20 LTS) y npm — solo para desarrollo nativo.
- **Backend OE7 corriendo** en `http://localhost:8000`:
  ```bash
  # desde la raíz del repo
  docker compose up -d db backend
  ```

## Uso (desarrollo con hot-reload)
```bash
cd dashboard/frontend
npm ci          # instala desde package-lock.json (reproducible); usa npm install solo para añadir deps
npm run dev
```
Abre **http://localhost:5173**. El dashboard hace fetch a `/api/*` y Vite lo **proxya** a
`http://localhost:8000` (ver `vite.config.js`), por lo que **no hace falta CORS** en desarrollo.

## Opción Docker (demo de un solo comando) — recomendada para defensa/despliegue
Build de producción servido por **nginx** (no el dev server). Desde la raíz del repo:
```bash
docker compose up -d db backend frontend
```
Abre **http://localhost:8080**. nginx sirve el SPA y **proxya `/api` al backend** por la red
interna de Docker (sin CORS, sin exponer puertos extra). Para **desarrollo con hot-reload**, usa
`npm run dev` (arriba); para demo/entrega, usa Docker.

## Acceso y roles

El acceso requiere **login** (`POST /api/auth/login`). El menú y las vistas se filtran según el rol
de la sesión (jerárquico: cada nivel incluye los permisos del inferior):

| Rol | Nivel | Qué puede hacer |
|---|---|---|
| `promotor` | 1 | Personal de salud (app móvil): vía de escritura (enroll/submit). En la web ve su perfil y configuración. |
| `supervisor` | 2 | Coordinador: lectura del dashboard — Resumen, Mapa, Evaluaciones, Dispositivos, Trazabilidad y FHIR. |
| `admin` | 3 | Investigador: todo lo anterior + **gestión de usuarios** (`/api/users`). |

El backend siembra un **usuario administrador inicial** a partir de las variables de entorno
`ADMIN_USERNAME` / `ADMIN_PASSWORD` (ver `.env.example` y
[ADR 0018](../../docs/decisions/0018-plataforma-auth-jwt-roles.md)). **Define una contraseña fuerte
en tu `.env` antes del primer arranque** y cámbiala tras el primer inicio de sesión si se usó un
valor por defecto.

## Qué muestra (vistas)

Menú agrupado por área (ver `App.jsx`, `NAV_GROUPS`):

**Vigilancia**
- **Resumen**: panorama general (nº de dispositivos y de bloques, estado/versión del backend,
  tarjetas de síntesis) — consume `/api/summary`.
- **Mapa**: distribución geográfica de la prevalencia (Leaflet), derivada de los registros con geo.
- **Evaluaciones**: registro auditable de clasificaciones (tabla por bloque, con export CSV/FHIR).
- **Dispositivos**: postas/equipos enrolados (`GET /api/devices`) con su conteo de bloques; clic
  para inspeccionar.

**Auditoría**
- **Trazabilidad**: cadena de bloques por dispositivo (índice, predicción, probabilidad, timestamp,
  `block_hash`, `prev_hash`) + badge de **verificación** (`/verify`) y export **FHIR Provenance R4**
  (`/{index}/fhir`).

**Administración**
- **Usuarios** (solo `admin`): alta/edición de cuentas y roles (`/api/users`).
- **Configuración**: información del sistema, modelo y seguridad.
- **Perfil**: datos de la cuenta y cierre de sesión.

Incluye además **tema claro/oscuro** (toggle en la cabecera) con paleta clínica.

## Build de producción
```bash
npm run build      # genera dist/
npm run preview    # sirve dist/ localmente
```
En despliegue real, `dist/` se sirve tras nginx (lo modela el contenedor `frontend`).

## Estructura
```
dashboard/frontend/
├─ index.html · package.json · package-lock.json · vite.config.js · Dockerfile · nginx.conf
└─ src/
   ├─ main.jsx · App.jsx · api.js · styles.css
   └─ components/
      ├─ Login.jsx          # autenticación (ADR 0018)
      ├─ Users.jsx          # gestión de cuentas/roles (solo admin)
      ├─ Profile.jsx        # perfil y sesión
      ├─ Configuracion.jsx  # sistema / modelo / seguridad
      ├─ Summary.jsx · StatsBar.jsx · StatCard.jsx   # vista Resumen
      ├─ Epidemiologia.jsx  # vista Mapa (Leaflet)
      ├─ Evaluaciones.jsx   # registro auditable + export
      ├─ Dispositivos.jsx · DeviceList.jsx           # dispositivos enrolados
      ├─ ChainView.jsx · FhirModal.jsx               # cadena + FHIR (Trazabilidad)
      ├─ ErrorBoundary.jsx  # fallback global de render
      └─ CopyButton.jsx · Icons.jsx                  # utilidades de UI
```

## Troubleshooting
- **"No se pudo conectar al backend"** → asegúrate de que `docker compose up -d db backend`
  está activo y responde en `http://localhost:8000/healthz`.
- **No puedo iniciar sesión** → verifica que el backend sembró el admin (variables `ADMIN_USERNAME`
  / `ADMIN_PASSWORD` en `.env`) y que `JWT_SECRET` está definido en el entorno.
- **Puerto 5173 ocupado** → Vite elegirá otro; o cambia `server.port` en `vite.config.js`.
