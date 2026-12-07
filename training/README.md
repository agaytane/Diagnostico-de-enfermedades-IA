# Entrenamiento académico simulado

Este entorno separado demuestra cómo construir un dataset trazable, separar entrenamiento/prueba, entrenar un clasificador y guardar métricas reproducibles.

## Ejecutar

Desde la raíz del proyecto:

```bash
docker compose --profile entrenamiento run --rm entrenamiento
```

Se generan `dataset_sintetico.csv`, `evaluacion_sintetica.json` y `modelo_calidad_demo.xml` dentro de `training/artifacts/`.

## Qué aprende

OpenCV RTrees clasifica únicamente la **calidad técnica simulada** de una imagen (`apta` o `repetir`) a partir de ancho, alto, nitidez estimada, contraste e iluminación. El script genera números sintéticos; no utiliza fotografías ni datos de pacientes. Las etiquetas proceden de umbrales heurísticos de demostración y tienen `estado_validacion=simulada`, `rol_revisor=simulado` y `consentimiento=no_aplica_sintetico`.

La métrica de prueba solo mide cuánto reproduce el modelo las etiquetas generadas por esos mismos umbrales. En la ejecución inicial, la exactitud balanceada retenida fue 0,9977; ese valor no representa validación profesional, calidad clínica ni rendimiento con imágenes reales. El artefacto **no se conecta a Flask ni a Prolog**.

## Para datos reales en el futuro

`dataset_schema.json` define campos de procedencia, consentimiento, revisor seudónimo, grupo, características y partición. El script separa grupos enteros para evitar solapamiento; en un dataset real, el grupo debe corresponder a una persona seudonimizada. Las filas reales requieren consentimiento documentado y revisión profesional. No mezclar filas simuladas con datos reales al reportar rendimiento. No almacenar imágenes identificables en esta carpeta ni usar etiquetas clínicas inventadas.