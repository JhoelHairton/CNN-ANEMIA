# ADR 0002: No dockerizar el desarrollo Android

- Fecha: 2026-05-28
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE0, OE5, OE6

## Contexto

Tras decidir adoptar Docker para el lado Python (ADR 0001), surgió la pregunta de si el desarrollo Android (OE5 app, OE6 provenance) también debería dockerizarse para máxima uniformidad del entorno.

## Decisión

NO dockerizar Android Studio ni el ciclo de desarrollo Kotlin. Persona B trabaja con Android Studio Hedgehog 2023.1+ nativamente en su máquina anfitriona.

## Consecuencias

### Positivas
- Persona B no necesita aprender Docker para hacer su trabajo.
- ADB, emulador y dispositivos físicos por USB funcionan sin capa adicional.
- Compilación con Gradle es CPU-intensiva pero rápida en sistema nativo.
- Reduce el coste de adopción del equipo en ~4-6 horas.

### Negativas
- El entorno Android no es bit-exact reproducible como el de Python.
- Persona B tiene que documentar manualmente versiones de Android Studio, SDK, NDK, Gradle.

### Neutras
- El SDK Android tiene su propio versionado vía sdkmanager y build.gradle, que ya proporciona reproducibilidad razonable.
- El APK final se versiona con SHA-256 como entregable bit-identificable.

## Alternativas consideradas

- **Imagen Docker con Android SDK + emulador**: rechazado por overhead de USB passthrough, emuladores anidados y necesidad de drivers Android Studio en la imagen.
- **Vagrant con VM Linux + Android Studio**: rechazado por consumo de RAM (~8 GB para la VM) y curva de aprendizaje similar a Docker.
- **GitHub Codespaces con Android dev container**: rechazado por costo en plan estudiantil y por la necesidad de dispositivos físicos para benchmarking.

## Referencias

- Android Developer Docs: https://developer.android.com/studio
- ADR 0001 (relacionado: Docker para Python)
- Discusión en docs/decisions/ del repo de CommCare sobre stack mobile sin Docker
