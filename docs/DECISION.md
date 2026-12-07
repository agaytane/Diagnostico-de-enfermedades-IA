# Diagrama de decisión

```mermaid
flowchart TD
 A([Inicio]) --> B[Aviso y consentimiento]
 B --> C[Cuestionario agrupado por tema]
 C --> D[Python valida respuestas]
 D --> E[Envía JSON a SWI-Prolog]
 E --> F{¿Señal de alarma?}
 F -- Sí --> G[Priorizar orientación de atención urgente]
 F -- No --> H[Evaluar reglas Prolog]
 G --> I[Devolver resultado JSON]
 H --> I
 I --> J[Python presenta coincidencias y límites]
 J --> K([Fin / reiniciar])
```

## Reglas
Las reglas demostrativas cubren gripe, resfriado, deshidratación, enfermedad relacionada con el calor, faringitis, síntomas compatibles con alergia nasal, síntomas digestivos y patrones de dolor de cabeza. Los pesos únicamente ordenan coincidencias y no representan probabilidades clínicas.

El cuestionario permite dejar preguntas sin responder. El motor solo considera las respuestas afirmativas enviadas; una coincidencia no confirma una causa ni descarta otras. Las señales de alarma se evalúan por separado y deben priorizarse sobre cualquier coincidencia.
