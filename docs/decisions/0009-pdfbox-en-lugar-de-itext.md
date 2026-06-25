# ADR 0009: PDFBox 3.x en lugar de iText 5/7/8

- Fecha: 2026-05-28
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: OE5, OE6

## Contexto

La versión preliminar del proyecto usaba `com.itextpdf:itextpdf:5.5.13.3` para generar reportes PDF firmados con el resultado de la clasificación, el mapa Grad-CAM y el hash del bloque de provenance.

Una revisión de licencias detectó que **iText 5 está bajo licencia AGPLv3**. AGPLv3 es una licencia copyleft fuerte que obliga a:

1. Publicar todo el código fuente de la aplicación distribuida bajo AGPL.
2. Compartir el código incluso con usuarios que solo "interactúan" con el software vía red.
3. Para uso comercial sin AGPL, pagar licencia de iText 7/8 (miles de USD/año).

Para una tesis académica esto es viable, pero **bloquea adopción futura por MINSA, ONGs o cualquier organización que no pueda publicar su código completo**.

## Decisión

Reemplazar iText 5 por **Apache PDFBox 3.x** bajo licencia **Apache 2.0**. PDFBox soporta firma PAdES embebida usando BouncyCastle.

## Consecuencias

### Positivas
- Licencia Apache 2.0 es permisiva y compatible con todo uso (académico, comercial, gubernamental).
- Adoptable por MINSA u ONGs sin obligación de publicar código.
- Comunidad activa, soporte estable, ejemplos abundantes.
- PAdES B-B / B-T (firmas básicas y con timestamp) soportadas.
- Integración con BouncyCastle para firma con clave Android Keystore (vía export como X.509).

### Negativas
- Migración del código existente de iText a PDFBox (~10-15 horas).
- API de PDFBox es más verbose que iText para algunos casos.

### Neutras
- OpenPDF (LGPL, fork de iText 4) era alternativa válida pero PDFBox tiene mayor comunidad.
- `android.graphics.pdf.PdfDocument` nativo es viable para PDFs simples sin firma; PDFBox es necesario para firma PAdES.

## Alternativas consideradas

- **iText 5 AGPL**: rechazado por bloqueo de adopción no académica.
- **iText 7/8 comercial**: rechazado por costo prohibitivo para tesis y adopción futura.
- **OpenPDF (LGPL)**: viable pero menos features de firma; PDFBox es estándar industria.
- **PdfDocument nativo Android**: rechazado por no soportar firma PAdES embebida.

## Referencias

- Apache PDFBox: https://pdfbox.apache.org/
- iText AGPL FAQ: https://itextpdf.com/AGPL
- ETSI EN 319 142 (PAdES): https://www.etsi.org/standards
- BouncyCastle: https://www.bouncycastle.org/
- ADR 0004 (relacionado: ECDSA Android Keystore).
