# Arquitectura del sistema experto

## Componentes
- **SWI-Prolog:** contiene hechos, preguntas, reglas y predicados de inferencia.
- **Python + Flask:** presenta el cuestionario en español, valida entradas y consume la API de Prolog.
- **Navegador:** propone síntomas a partir de expresiones locales con confirmación manual y prepara el informe imprimible.
- **OpenCV:** revisa de forma opcional la calidad técnica de una imagen; no clasifica condiciones médicas.
- **Navegador:** prepara e imprime un resumen de revisión profesional sin guardar respuestas en el servidor.
- **Bootstrap 5 + Bootstrap Icons:** estructura, recursos visuales y utilidades de accesibilidad del cuestionario, cargados desde CDN.
- **Docker Compose:** levanta ambos servicios en una red privada.

## Flujo
1. La interfaz presenta preguntas agrupadas por tema; las preguntas sin marcar son opcionales.
2. Python envía un JSON con respuestas booleanas al servicio Prolog.
3. Prolog evalúa primero las señales de alarma.
4. Prolog evalúa las reglas de conocimiento y ordena las coincidencias.
5. Python presenta el resultado y sus limitaciones.

## Revisión opcional de imagen
1. El navegador envía una imagen a `/api/vision/calidad` solo después de confirmar autorización.
2. Flask limita el tamaño y el formato; OpenCV mide resolución, nitidez estimada, contraste e iluminación.
3. Python devuelve recomendaciones técnicas sin almacenarla de forma persistente ni enviarla a Prolog.

Esta primera fase no incluye un modelo de visión clínica ni determina si la garganta está encuadrada.

## Informe para revisión profesional
Después de evaluar el cuestionario, el navegador puede imprimir un resumen o guardarlo como PDF. Incluye todas las respuestas (sí, no y sin responder), señales de alarma, coincidencias con las reglas y, si se ejecutó, las métricas técnicas de imagen. La fotografía solo se adjunta si se confirma el consentimiento específico de revisión académica; el informe no se guarda en el servidor ni sustituye una valoración clínica.

La sección independiente de revisión descarga un ZIP local con la imagen y un JSON de respuestas, procedencia, consentimiento, métricas heurísticas y ficha vacía de revisión. No incluye una etiqueta profesional automáticamente, no se envía al servidor y el ZIP no está cifrado. La foto conserva sus metadatos originales; se deben inspeccionar y retirar EXIF/GPS e identificadores antes de compartirla por un canal autorizado. El revisor debe completar la ficha tras valorar el caso; un curador debe validarla y transformarla antes de incorporarla a un dataset.

## Portal profesional
`/doctor/login` requiere usuario y hash de contraseña configurados en `.env`; sin ellos permanece desactivado. Los ZIP se validan y guardan localmente con permisos restringidos en `training/doctor-data/`. El revisor puede anotar una impresión profesional, concordancia con reglas y calidad de imagen. El entrenamiento desde este portal se limita a calidad técnica y requiere casos aprobados, grupos seudónimos y ambas etiquetas. No entrena un modelo diagnóstico ni modifica resultados para pacientes.

Es un prototipo local sin verificación de licencia, cifrado en reposo, gestión multiusuario ni despliegue seguro. No exponerlo a Internet ni cargar datos identificables o no consentidos.

Las respuestas sin marcar se omiten del JSON. Las claves de síntomas usan nombres en español y se mantienen estables para la API; las preguntas, alertas y resultados visibles también se muestran en español. Las coincidencias de reglas no representan probabilidades ni diagnósticos.

El asistente de texto compara expresiones con un vocabulario fijo directamente en el navegador; no envía la descripción a Flask, no interpreta negaciones y no es un modelo generativo. Solo propone menciones para que la persona elija explícitamente Sí o No.

Las respuestas confirmadas desde texto se conservan para el envío y el informe, pero sus preguntas se ocultan del cuestionario. Pueden cambiarse desde la sección de confirmación o restaurarse en el formulario. Si se edita la descripción, las confirmaciones derivadas de ella se limpian y sus preguntas vuelven a mostrarse; las respuestas manuales se conservan. Las preguntas no confirmadas, incluidas todas las señales de alarma, permanecen disponibles.

## Ejecución
```bash
docker compose up --build
```
Abrir `http://localhost:8001`.

Comprobar servicios:
- `http://localhost:8001/health`
- El puerto Prolog 5000 solo se expone dentro de la red Docker.

Detener:
```bash
docker compose down
```

## Organización
- `prolog/knowledge_base.pl`: hechos y reglas.
- `prolog/server.pl`: API HTTP JSON en SWI-Prolog.
- `web/main.py`: interfaz Flask y puente hacia Prolog.
- `web/templates/index.html`: cuestionario.
- `docs/DECISION.md`: diagrama de decisión.
- `docs/VISION_COMPUTADORA.md`: plan de ampliación.
