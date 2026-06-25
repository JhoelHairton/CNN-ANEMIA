# ADR 0022: Consentimiento explícito y reducción de precisión del GPS

- Fecha: 2026-06-02
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE5, OE7

## Contexto

La auditoría (hallazgo ALTO A16/#21, componente Ética/Legal) detectó que la app captura **GPS de
precisión fina de forma automática** al abrir la pantalla de evaluación
(`MainActivity.kt`, `LaunchedEffect` → `lastLocation`), **antes de cualquier acción del usuario**, y
lo adjunta a **cada** registro: el gate `if (consent)` solo cubría `dni`/`patientName`, **no** el GPS.
Las coordenadas se almacenan y comparten con ~5 decimales (≈1 m de precisión). Para un menor evaluado
en una posta rural pequeña, una coordenada de ~1 m + fecha + resultado puede **re-identificar** al
individuo, contradiciendo la "anonimización por defecto" que declara la metodología y la minimización
exigida por la Ley 29733 para datos sensibles de salud de menores.

## Decisión

1. **No capturar GPS automáticamente**: solicitarlo de forma **explícita** con su propio
   consentimiento, o dejarlo **desactivado por defecto**.
2. **Reducir la precisión** almacenada/transmitida: truncar a 2–3 decimales o **agregar por
   región/distrito**, suficiente para la vigilancia epidemiológica (mapa) sin geolocalización
   individual.
3. **Tratar `lat`/`lng` como PII**: no adjuntarlas a registros marcados como anónimos; aplicarles las
   mismas salvaguardas de consentimiento que a `dni`/`patient_name`.
4. **Reflejar** esta salvaguarda en la sección ética de la tesis/paper.

> **Estado de implementación.** Este ADR fija la decisión; los cambios en la app
> (`android-app/.../MainActivity.kt`: gate de consentimiento para GPS, no auto-captura, truncado de
> precisión) y en el backend (validación/rango y, si aplica, agregación) corresponden a los
> componentes Android, Ética/Legal y Backend. `\TODO(OE5-GPS)`: condicionar la captura a consentimiento
> explícito y reducir la precisión almacenada/compartida.

## Consecuencias

### Positivas

- Refuerza la **anonimización por defecto** y la minimización de datos (Ley 29733) para menores.
- Reduce el riesgo de re-identificación en postas pequeñas, manteniendo utilidad epidemiológica
  (prevalencia por zona) en el mapa del dashboard.

### Negativas

- La granularidad del mapa baja de punto exacto a zona/distrito (deseado por privacidad, pero menos
  fino para análisis espacial individual).
- Requiere un paso de consentimiento adicional en el flujo de captura.

### Neutras

- No afecta al modelo de provenance ni a la clasificación; cambia qué metadatos de ubicación se
  capturan, con qué precisión y bajo qué consentimiento.

## Alternativas consideradas

- **Mantener auto-captura de GPS fino**: rechazado — incumple consentimiento y minimización para datos
  sensibles de menores y habilita re-identificación.
- **Eliminar el GPS por completo**: rechazado — la vigilancia epidemiológica por zona es un objetivo
  legítimo del sistema; basta con consentimiento + precisión reducida/agregada.
- **Anonimizar solo en el cliente al compartir**: insuficiente — el dato fino seguiría almacenándose y
  transmitiéndose; la reducción debe aplicarse en captura/almacenamiento.

## Referencias

- Hallazgo de auditoría (2026-06-02): GPS de precisión fina capturado automáticamente sin
  consentimiento y adjuntado a registros "anónimos" (A16).
- ADR 0010 (cifrado en Android), ADR 0021 (cifrado de PII en backend), ADR 0018 (auth + roles).
- `android-app/app/src/main/java/pe/edu/upeu/anemia/MainActivity.kt`;
  `dashboard/backend/app/provenance_api.py`.
- Ley N.º 29733 (Protección de Datos Personales, Perú); principios de finalidad y minimización.
