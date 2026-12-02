# Código de ética del equipo — BilleteraSur

BilleteraSur administra dinero y datos de identidad de personas reales. Quien
usa la billetera no puede evaluar si el código es seguro, no participó en las
decisiones de diseño y no tiene forma de auditarnos: delegó esa responsabilidad
en nosotros.

Estos cinco compromisos están redactados de modo que se pueda verificar si se
cumplieron o no. Cada uno indica dónde está su evidencia.

## 1. No ocultamos lo que encontramos

Todo hallazgo de seguridad se registra, se clasifica y se documenta, incluso
cuando no alcanzamos a corregirlo. Un informe que declara en verde algo que no
lo está es una mentira técnica con consecuencias sobre personas.

**Evidencia:** bugs de seguridad en Azure Boards, incluidos los que quedan
abiertos con fecha de resolución comprometida.

## 2. No suprimimos alertas para obtener un resultado limpio

Un falso positivo se documenta y se justifica; no se silencia. Acotar el
alcance de una herramienta es una decisión que se escribe y se argumenta, no un
atajo para que el tablero quede verde.

**Evidencia:** ninguna línea del proyecto contiene `#nosec`. La clasificación de
falsos positivos está en la sección 7 del informe de la Sumativa 2.

## 3. No usamos datos personales reales en desarrollo ni en demostraciones

Todos los RUT, correos y teléfonos del entorno de pruebas, de las capturas y de
las presentaciones son ficticios. Nadie del equipo expone su propia identidad ni
la de terceros para mostrar que el sistema funciona.

**Evidencia:** datos de prueba del repositorio y de los anexos (requisito
RNF-12).

## 4. No transportamos credenciales por canales no autorizados

Las llaves, tokens y perfiles de despliegue no viajan por mensajería
instantánea, correo ni capturas de pantalla, por urgente que sea la situación.
Una credencial nunca se entrega por el canal que la solicita.

**Evidencia:** incidente de la Unidad 1 documentado, con revocación del perfil
de publicación y postergación del despliegue.

## 5. La decisión sobre un riesgo la toma una persona con autoridad

Ninguna herramienta, y ninguna inteligencia artificial, decide por la
organización qué riesgo se acepta. Toda aceptación de riesgo queda por escrito,
con justificación, control compensatorio, responsable y fecha de resolución.

**Evidencia:** autorización del Security Champion en el pull request
correspondiente.

---

## Aceptación

| Integrante | Rol | Fecha |
| --- | --- | --- |
| Adilén Reyes | Desarrolladora · DevOps y QA | 01-12-2026 |
| Mario Eduardo Campos Ponce | Scrum Master · Security Champion | pendiente de confirmación en el PR |