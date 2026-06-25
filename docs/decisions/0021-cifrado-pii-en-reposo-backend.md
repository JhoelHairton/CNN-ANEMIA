# ADR 0021: Cifrar la PII de menores en reposo en el backend (simetría con SQLCipher)

- Fecha: 2026-06-02
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE7

## Contexto

La auditoría (hallazgo ALTO A15/#20, componente Ética/Legal) detectó una **protección asimétrica** de
los datos personales de menores: el lado Android cifra **toda** la base local con SQLCipher AES-256
(ADR 0010), pero el backend almacena `dni` y `patient_name` en **texto plano** en PostgreSQL
(`dashboard/backend/app/models.py`). La PII viaja así desde un almacén cifrado en el dispositivo a un
almacén en claro en el servidor; cualquier dump de la base o lectura por el rol `supervisor` expone
DNI y nombre completos de menores, en tensión con la minimización exigida por la Ley 29733 y con la
política del proyecto ("DNI OPCIONAL, anónimo por defecto").

## Decisión

1. **Cifrar en reposo** los campos PII (`dni`, `patient_name`) en el backend, de forma simétrica con
   la decisión SQLCipher de Android (ADR 0010): cifrado a nivel de columna con clave gestionada por
   entorno (o `pgcrypto`).
2. **Minimizar la exposición en las respuestas**: por defecto **no** devolver `dni`/`patient_name` en
   los GET; revelarlos solo bajo rol/permiso explícito (ver también el enmascarado en cliente del
   componente Frontend) y, cuando se revelen, registrar el acceso.
3. Mantener la **alternativa de seudonimización** (hash con sal del DNI) si el caso de uso no requiere
   el dato en claro.

> **Estado de implementación.** Este ADR fija la decisión y el modelo de protección PII
> servidor↔cliente; la implementación (cifrado columnar / `pgcrypto`, gestión de clave, migración de
> esquema) corresponde a los componentes Backend y DevOps.
> `\TODO(OE7-PII)`: cifrar `dni`/`patient_name` en reposo y gatear su devolución por rol. La
> **migración de datos existentes** y la **gestión/rotación de la clave de cifrado** requieren al
> orquestador (no se realizan en docs).

## Consecuencias

### Positivas

- Cierra la asimetría de protección móvil↔servidor; coherente con Ley 29733 y con ADR 0010.
- Un dump de la base ya no expone PII de menores en claro.

### Negativas

- Introduce gestión de clave de cifrado en el backend (custodia y rotación) y coste por cifra/descifra.
- Los campos cifrados no son directamente consultables/indexables (impacto en búsquedas por DNI;
  mitigable con un hash determinista con sal para igualdad exacta si se necesita).

### Neutras

- No cambia el modelo de provenance (la firma ECDSA del bloque es independiente del almacenamiento de
  la PII); afecta solo a cómo se guarda y se devuelve la PII.

## Alternativas consideradas

- **Dejar la PII en texto plano**: rechazado — incoherente con SQLCipher de Android y con la
  minimización exigida para datos sensibles de salud de menores.
- **Cifrado a nivel de disco/volumen únicamente**: insuficiente — no protege frente a lecturas
  autorizadas de la base ni frente a un dump lógico; el cifrado a nivel de columna es más granular.
- **No almacenar nunca PII (solo seudónimo)**: viable y deseable cuando el caso de uso lo permita; se
  conserva como opción (punto 3), pero el cifrado en reposo cubre el caso en que el dato sí se requiere.

## Referencias

- Hallazgo de auditoría (2026-06-02): DNI/nombre de menores en texto plano en Postgres (A15).
- ADR 0010 (SQLCipher en Android), ADR 0018 (auth + roles), ADR 0003/0004 (provenance).
- `dashboard/backend/app/models.py`, `dashboard/backend/app/provenance_api.py`.
- Ley N.º 29733 (Protección de Datos Personales, Perú); categoría de datos sensibles de salud.
