# ADR 0010: Migrar a net.zetetic:sqlcipher-android (no android-database-sqlcipher)

- Fecha: 2026-05-28
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE5

## Contexto

La versión preliminar declaraba la dependencia:

```
implementation 'net.zetetic:android-database-sqlcipher:4.5.4'
```

Una auditoría de dependencias detectó que:

1. **Zetetic deprecó el artifact `android-database-sqlcipher`** y migró oficialmente a `net.zetetic:sqlcipher-android` desde la versión 4.5.4+.
2. La versión 4.5.4 antigua contiene OpenSSL upstream con CVEs conocidos (CVE-2022-24329 y posteriores).
3. La nueva línea `sqlcipher-android` 4.6.x trae fixes de seguridad y compatibilidad con Android 14+.

Para un proyecto que almacena datos biométricos sensibles de menores bajo Ley 29733, mantener una librería con CVEs conocidos sería una vulnerabilidad regulatoria.

## Decisión

Migrar la dependencia Gradle a:

```
implementation 'net.zetetic:sqlcipher-android:4.6.1'
```

Y actualizar imports del namespace Kotlin a `net.zetetic.database.sqlcipher.*` (la API es compatible).

## Consecuencias

### Positivas
- CVEs upstream corregidos.
- Compatibilidad con Android 14+ asegurada.
- Soporte activo de Zetetic.
- Cumplimiento legal con Ley 29733 sobre datos sensibles.

### Negativas
- Cambio de imports requiere ~1-2 horas de migración.
- Algunos métodos pueden tener firmas ligeramente distintas (revisar release notes).

### Neutras
- Persona B debe revisar la documentación de migración oficial Zetetic.

## Alternativas consideradas

- **Mantener android-database-sqlcipher:4.5.4**: rechazado por CVEs.
- **Android nativo + EncryptedFile + EncryptedSharedPreferences**: viable para datos no relacionales pero no provee SQL completo.
- **Realm con cifrado**: rechazado por curva de aprendizaje y diferencias semánticas con SQL.

## Referencias

- Zetetic SQLCipher Android Migration Guide: https://www.zetetic.net/sqlcipher/sqlcipher-for-android/
- CVE-2022-24329 OpenSSL: https://nvd.nist.gov/vuln/detail/CVE-2022-24329
- Ley 29733 Protección de Datos Personales Perú: https://www.gob.pe/institucion/minjus
- ADR 0004 (relacionado: ECDSA Android Keystore).
