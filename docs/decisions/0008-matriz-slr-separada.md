# ADR 0008: Separar la matriz del SLR en primarios N=36 + referencias externas N=11

- Fecha: 2026-05-28
- Estado: aceptado
- Autores: Fran Franklin Calizaya Apaza, Jhoel Hairton Apaza Quispe
- OE relacionado: Metodología del SLR

## Contexto

La matriz preliminar del SLR contenía 47 papers como "estudios primarios". Una auditoría de cumplimiento de criterios PRISMA detectó que 11 de esos 47 violaban el criterio de exclusión E1 ("modalidades distintas a conjuntiva") o no eran estudios primarios:

- Aasem 2024 (chest X-ray), Musthafa 2024 (brain MRI), Haupt 2025 (CT/MRI survey): otro dominio.
- Mannino 2018 (lecho ungueal), Mansour 2023 (mucosa labial): modalidad no conjuntival.
- Duarte 2020 (skin lesion): otro dominio.
- Tjoa-Guan 2021, Sadeghi 2024, Huang 2020, Li 2024, Dalvi 2026: surveys, no estudios primarios.

Mantener estos 11 dentro de los primarios inflaba los conteos de cobertura de las brechas: la versión original reportaba XAI 9/47=19.1%, móvil 7/47=14.9%, fusión 1/47=2.1%.

## Decisión

Reestructurar la matriz del SLR en **dos categorías separadas**:

- **(A) Estudios primarios sobre anemia conjuntival: N=36**
- **(B) Referencias metodológicas externas: 11 papers** (otros dominios + surveys)

Recalcular las cifras de las brechas sobre N=36:
- XAI primarios reales: 3/36 = 8.3% (no 19.1%)
- App móvil primarios reales: 9/36 = 25.0% (no 14.9%)
- Fusión primarios reales: 1/36 = 2.8% (no 2.1%)

## Consecuencias

### Positivas
- Cumplimiento estricto de PRISMA 2020 + Kitchenham 2007.
- Las brechas reales son MÁS profundas en XAI (2.3× más profunda), REFORZANDO la justificación del proyecto.
- Resistencia a auditoría académica: un revisor que verifique los flags Dataview no encuentra contradicción.
- Las 11 referencias externas siguen citables como respaldo metodológico, sin contar como primarias.

### Negativas
- Reescritura de la matriz Excel, del PDF del SLR y del vault Obsidian (ya realizado en Ruta B).
- La brecha de móvil (25%) es menos dramática que la reportada (14.9%); requiere ajuste en la narrativa.

### Neutras
- Ningún paper se descarta del proyecto; solo se reclasifica su rol metodológico.

## Alternativas consideradas

- **Mantener N=47**: rechazado por violación de E1 demostrable.
- **Excluir los 11 completamente del SLR**: rechazado porque siguen siendo citables como referencias metodológicas.
- **Solo excluir las modalidades no conjuntivales (Mannino, Mansour)**: rechazado por inconsistencia con el tratamiento de surveys.

## Referencias

- Page, M. J., et al. (2021). PRISMA 2020 Statement. BMJ.
- Kitchenham, B. & Charters, S. (2007). Guidelines for Performing SLR in SE. EBSE Report.
- Wohlin, C., et al. (2012). Experimentation in Software Engineering. Springer.
