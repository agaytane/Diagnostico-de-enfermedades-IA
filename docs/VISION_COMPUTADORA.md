# Visión por computadora

## Propósito
Explorar la descripción de características visibles de la garganta (por ejemplo, enrojecimiento o aumento aparente de volumen) como información complementaria. Una fotografía no permite confirmar por sí sola una infección, su causa ni un diagnóstico.

## Primera fase implementada
La interfaz permite seleccionar o tomar una fotografía y enviarla, con consentimiento explícito, a `POST /api/vision/calidad`. OpenCV revisa resolución, nitidez estimada, contraste e iluminación. Se aceptan JPG, PNG y WebP con un máximo de 8 MB; las imágenes de más de 16 megapíxeles se rechazan.

La imagen no se incorpora al historial ni se usa para inferir síntomas. Las medidas y umbrales son heurísticos y solo orientan sobre calidad técnica; no verifican que la garganta esté encuadrada ni que la foto sea clínicamente útil. No hay un modelo médico implementado.

La fotografía no se adjunta por defecto al informe. Solo se incluye al marcar un consentimiento específico de revisión académica.

La sección independiente de revisión descarga un ZIP local con la imagen y un JSON que contiene las respuestas confirmadas, su origen, las métricas heurísticas y una ficha profesional sin completar. No se envía el paquete al servidor ni se asigna automáticamente una etiqueta clínica. El ZIP no está cifrado y conserva los metadatos originales de la imagen: revisar y retirar EXIF/GPS e identificadores antes de compartirlo por un canal autorizado. La ficha debe ser completada y curada profesionalmente; el paquete no es todavía una fila validada para entrenamiento.

## Entrenamiento académico simulado
El perfil Docker `entrenamiento` genera datos tabulares sintéticos de resolución, nitidez, contraste e iluminación; aplica etiquetas simuladas `apta` o `repetir` y entrena OpenCV RTrees. El CSV incluye campos de procedencia, consentimiento, estado de validación, código de revisor y grupo para demostrar trazabilidad.

Las etiquetas se derivan de umbrales de demostración y usan `estado_validacion=simulada`; no hay fotografías, profesionales ni validaciones clínicas en este conjunto. El modelo XML y sus métricas se guardan en `training/artifacts/` y no se usan en la aplicación. La evaluación retenida solo mide si el clasificador reproduce esas etiquetas sintéticas. La partición se hace por grupos; con imágenes reales, cada grupo debe ser una persona seudonimizada.

Para un dataset real, cada imagen debe tener consentimiento documentado, identificador seudónimo, etiqueta revisada por un profesional y separación de datos por persona. No mezclar registros sintéticos con reales para reportar rendimiento clínico.

## Arquitectura
```mermaid
flowchart LR
 A[Captura de imagen con consentimiento] --> B[Control de calidad]
 B --> C[OpenCV: enfoque, luz, encuadre]
 C --> D[Modelo validado de visión]
 D --> E[Hallazgos descriptivos e incertidumbre]
 E --> F[Python integra resultados]
 F --> G[Prolog combina reglas y síntomas]
 G --> H[Orientación y derivación apropiada]
```

## Plan
1. Mejorar captura estandarizada y revisar los umbrales heurísticos con fotografías de prueba no clínicas.
2. Revisar consentimiento, protección y retención mínima antes de procesar imágenes reales.
3. Construir un conjunto de datos autorizado y etiquetado por profesionales de salud.
4. Separar datos de entrenamiento, validación y prueba por paciente.
5. Evaluar sensibilidad, especificidad, falsos negativos, calibración y sesgos.
6. Exponer un modelo validado mediante una API Python independiente.
7. Entregar a Prolog hallazgos descriptivos con incertidumbre, nunca un diagnóstico autónomo.

No implementar ni presentar una clasificación clínica como funcional hasta contar con validación clínica, revisión ética y evaluación regulatoria aplicable.
