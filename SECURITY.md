# Política de divulgación de vulnerabilidades

BilleteraSur agradece el trabajo de quienes investigan la seguridad de
nuestros sistemas. Este documento explica cómo reportar un hallazgo y qué
puedes esperar de nosotros. Sigue el modelo de divulgación coordinada
descrito en ISO/IEC 29147 (recepción del reporte) e ISO/IEC 30111
(tratamiento interno).

## Cómo reportar

Escribe a **seguridad@billeterasur.cl**. No abras un issue público ni
publiques el hallazgo antes de que exista una corrección: hacerlo expone a
las personas usuarias durante el tiempo que tome repararlo.

Incluye en tu reporte:

- Qué encontraste y dónde, con la ruta o el componente afectado.
- Los pasos para reproducirlo.
- Qué impacto tendría si alguien lo aprovechara.
- Cualquier registro, captura o prueba de concepto que ayude a entenderlo.

## Qué puedes esperar

| Etapa | Plazo |
|---|---|
| Acuse de recibo | 3 días hábiles |
| Evaluación inicial y clasificación de severidad | 10 días hábiles |
| Corrección de vulnerabilidades críticas | 7 días corridos |
| Corrección de vulnerabilidades altas | 30 días corridos |

Te mantendremos informado del avance. Cuando la corrección esté publicada
coordinaremos contigo la divulgación, y si así lo prefieres te daremos
crédito por el hallazgo.

## Alcance

Entra en alcance el código de este repositorio: la API del backend y la
aplicación web del frontend.

Queda fuera de alcance, y te pedimos que no lo intentes:

- Pruebas de denegación de servicio o de carga contra cualquier entorno.
- Ingeniería social dirigida al equipo, a personas usuarias o a proveedores.
- Acceso, modificación o extracción de datos de terceros. Si durante una
  prueba accedes sin querer a datos de otra persona, detente y avísanos.
- Ataques contra la infraestructura de nuestros proveedores.

## Compromiso de nuestra parte

Si investigas de buena fe y dentro de este alcance, no emprenderemos
acciones legales en tu contra ni pediremos que se emprendan.

## Lo que no hacemos

No ocultamos vulnerabilidades conocidas. Cuando una corrección no puede
aplicarse de inmediato, la decisión queda registrada por escrito en
`docs/aceptacion-de-riesgo.md` con su justificación, el control
compensatorio adoptado, la persona responsable y la fecha de resolución
comprometida.