# Sistema experto de salud — Prolog + Python

Prototipo académico de inferencia lógica con SWI-Prolog y una interfaz web Python/Flask.

> No es un dispositivo médico, no diagnostica, no prescribe tratamientos y no descarta urgencias.

## Requisitos
Docker Desktop o Docker Engine con Docker Compose.

## Ejecutar
Desde esta carpeta:
```bash
docker compose up --build
```
Abrir `http://localhost:8001`.

Detener:
```bash
docker compose down
```

## Portal profesional local
El acceso está en `http://localhost:8001/doctor/login`. `.env.example` contiene credenciales débiles **solo para la demostración local**; Compose publica el portal únicamente en `127.0.0.1`. Para usarlas sin modificar `.env`:
```bash
docker compose --env-file .env.example up -d --force-recreate web
```

Para credenciales propias, copia `.env.example` a `.env`, crea una clave de sesión y un hash de contraseña, y completa `FLASK_SECRET_KEY`, `DOCTOR_USERNAME` y `DOCTOR_PASSWORD_HASH`:
```bash
cp .env.example .env
docker compose exec web python -c 'import secrets; print(secrets.token_hex(32))'
docker compose exec web python -c 'from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass()))'
```
No pongas la contraseña en el código ni compartas el archivo `.env`. Después reinicia con `docker compose up -d --build web`.

El portal recibe los ZIP consentidos, permite corregir las anotaciones y entrena únicamente el clasificador experimental de calidad de imagen con etiquetas `apta`/`repetir`. Las impresiones profesionales se guardan como referencia, pero no se entrenan ni se usan para generar diagnósticos. Los casos quedan en `training/doctor-data/`, en almacenamiento local **sin cifrado**; este prototipo no verifica licencias y no debe exponerse a Internet ni usarse con datos identificables.

## Arquitectura
- Servicio `prolog`: SWI-Prolog, base de conocimientos y API JSON.
- Servicio `web`: Flask, cuestionario en español, propuestas locales de síntomas desde texto y revisión opcional de imagen con OpenCV.
- Comunicación interna por HTTP en la red Docker.
- Bootstrap 5 y Bootstrap Icons, de código abierto, proporcionan componentes visuales y utilidades accesibles de foco y navegación por teclado.
- Bootstrap, Bootstrap Icons y las tipografías se cargan desde CDN; se requiere conexión a internet para esos recursos visuales.

## Base de conocimiento
El cuestionario agrupa síntomas generales y respiratorios, alergias, digestión e hidratación, además de dolor de cabeza y señales de alarma. Las reglas incluyen coincidencias orientativas para gripe, resfriado, deshidratación, exposición al calor, faringitis, alergias, síntomas digestivos y patrones de dolor de cabeza.

Las reglas son demostrativas y no están validadas clínicamente. Las coincidencias no son probabilidades ni diagnósticos; las señales de alarma se presentan por separado.

La revisión opcional de imagen solo mide calidad técnica (resolución, nitidez estimada, contraste e iluminación); no interpreta síntomas ni almacena imágenes en un historial.

Con consentimiento específico, después de evaluar se puede adjuntar la foto al informe imprimible y descargar un ZIP local con la imagen, las respuestas confirmadas y una ficha vacía para revisión profesional. El ZIP no se envía al servidor ni está cifrado; conserva los metadatos originales de la foto, que deben revisarse antes de compartirla. El contenido debe pasar por revisión profesional y curación antes de transformarse en datos de entrenamiento.

## Entrenamiento demostrativo
Para generar un dataset sintético y entrenar un clasificador de calidad de imagen, ejecuta:
```bash
docker compose --profile entrenamiento run --rm entrenamiento
```
Los CSV, métricas y el modelo se guardan en `training/artifacts/`. Son datos y etiquetas simuladas para demostrar el flujo; no constituyen validaciones profesionales ni sirven para uso clínico. Este modelo no está conectado a la aplicación web.

El apoyo de texto reconoce expresiones frecuentes directamente en el navegador y propone síntomas para confirmar manualmente; no envía la descripción a Flask, no interpreta negaciones y no usa un modelo generativo o médico.

Después de evaluar los síntomas, se puede generar un resumen para revisión profesional e imprimirlo o guardarlo como PDF desde el navegador. La imagen solo se incluye cuando se marca el consentimiento específico; el informe no se almacena en el servidor.

## Añadir una regla
Editar `prolog/knowledge_base.pl` y añadir un hecho `disease_rule/4` con nombre, etiqueta, lista de síntomas ponderados y explicación. Para añadir preguntas nuevas, definir `symptom_question/2` en Prolog y sincronizar la lista `QUESTIONS` de `web/main.py`.

## API Prolog
`POST /evaluate`
```json
{"answers":{"fiebre":true,"tos":true,"dolor_muscular":true}}
```
`GET /health`

## Límites
- Reglas demostrativas, no validadas clínicamente.
- Los porcentajes son coincidencia con reglas, no probabilidad.
- No recomienda medicamentos ni tratamientos.
- No almacena historiales ni fotografías.
- Las señales de alarma no son exhaustivas.
