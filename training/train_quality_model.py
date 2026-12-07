import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

FEATURES = (
    "ancho_px",
    "alto_px",
    "nitidez_laplaciana",
    "contraste",
    "brillo_medio",
)
FIELDNAMES = (
    "id_muestra",
    "id_grupo",
    "fuente_datos",
    "estado_validacion",
    "codigo_revisor",
    "rol_revisor",
    "consentimiento",
    *FEATURES,
    "etiqueta_calidad",
    "particion",
)
ETIQUETAS = ("apta", "repetir")


def generar_muestras(cantidad: int, semilla: int) -> list[dict[str, object]]:
    generador = np.random.default_rng(semilla)
    muestras = []

    for indice in range(cantidad):
        ancho = int(generador.integers(160, 2601))
        alto = int(generador.integers(120, 1801))
        nitidez = float(np.clip(generador.lognormal(3.8, 1.5), 0, 1200))
        contraste = float(generador.uniform(0, 95))
        brillo = float(generador.uniform(0, 255))
        cumple_resolucion = ancho >= 320 and alto >= 240 and ancho * alto <= 16_000_000
        etiqueta = (
            "apta"
            if cumple_resolucion and nitidez >= 45 and contraste >= 18 and 35 <= brillo <= 220
            else "repetir"
        )
        muestras.append(
            {
                "id_muestra": f"SIM-{indice + 1:06d}",
                "id_grupo": f"SIM-GRUPO-{indice // 5 + 1:04d}",
                "fuente_datos": "sintetica",
                "estado_validacion": "simulada",
                "codigo_revisor": "REV-SIMULADO-01",
                "rol_revisor": "simulado",
                "consentimiento": "no_aplica_sintetico",
                "ancho_px": ancho,
                "alto_px": alto,
                "nitidez_laplaciana": round(nitidez, 3),
                "contraste": round(contraste, 3),
                "brillo_medio": round(brillo, 3),
                "etiqueta_calidad": etiqueta,
                "particion": "",
            }
        )

    return muestras


def matriz_caracteristicas(muestras: list[dict[str, object]]) -> np.ndarray:
    return np.asarray(
        [[float(muestra[caracteristica]) for caracteristica in FEATURES] for muestra in muestras],
        dtype=np.float32,
    )


def dividir_por_grupo(
    muestras: list[dict[str, object]], semilla: int
) -> tuple[np.ndarray, np.ndarray]:
    generador = np.random.default_rng(semilla)
    grupos = np.asarray(sorted({str(muestra["id_grupo"]) for muestra in muestras}))
    generador.shuffle(grupos)
    cantidad_prueba = max(1, round(len(grupos) * 0.25))
    grupos_prueba = set(grupos[:cantidad_prueba])
    indices_entrenamiento = np.asarray(
        [indice for indice, muestra in enumerate(muestras) if muestra["id_grupo"] not in grupos_prueba]
    )
    indices_prueba = np.asarray(
        [indice for indice, muestra in enumerate(muestras) if muestra["id_grupo"] in grupos_prueba]
    )
    return indices_entrenamiento, indices_prueba


def calcular_metricas(
    reales: np.ndarray, predicciones: np.ndarray
) -> tuple[np.ndarray, dict[str, object]]:
    matriz = np.zeros((2, 2), dtype=np.int64)
    for real, prediccion in zip(reales, predicciones, strict=True):
        matriz[int(real), int(prediccion)] += 1

    reporte = {}
    sensibilidades = []
    for indice, nombre in enumerate(ETIQUETAS):
        verdaderos = int(matriz[indice, indice])
        falsos_positivos = int(matriz[:, indice].sum() - verdaderos)
        falsos_negativos = int(matriz[indice, :].sum() - verdaderos)
        soporte = int(matriz[indice, :].sum())
        precision = verdaderos / (verdaderos + falsos_positivos) if verdaderos + falsos_positivos else 0.0
        sensibilidad = verdaderos / soporte if soporte else 0.0
        f1 = 2 * precision * sensibilidad / (precision + sensibilidad) if precision + sensibilidad else 0.0
        reporte[nombre] = {
            "precision": round(precision, 4),
            "sensibilidad": round(sensibilidad, 4),
            "f1": round(f1, 4),
            "soporte": soporte,
        }
        sensibilidades.append(sensibilidad)

    total = int(matriz.sum())
    exactitud = float(np.trace(matriz) / total) if total else 0.0
    return matriz, {
        "exactitud": round(exactitud, 4),
        "exactitud_balanceada": round(float(np.mean(sensibilidades)), 4),
        "reporte_clasificacion_prueba": reporte,
    }


def entrenar(cantidad: int, semilla: int, directorio_salida: Path) -> dict[str, object]:
    if cantidad < 100 or cantidad % 5:
        raise ValueError("Usa al menos 100 muestras y una cantidad divisible entre 5 para conservar los grupos.")

    muestras = generar_muestras(cantidad, semilla)
    caracteristicas = matriz_caracteristicas(muestras)
    etiquetas = np.asarray(
        [0 if muestra["etiqueta_calidad"] == "apta" else 1 for muestra in muestras],
        dtype=np.int32,
    )
    indices_entrenamiento, indices_prueba = dividir_por_grupo(muestras, semilla)
    if len(np.unique(etiquetas[indices_entrenamiento])) < 2 or len(np.unique(etiquetas[indices_prueba])) < 2:
        raise ValueError("La partición por grupos debe contener ambas etiquetas en entrenamiento y prueba.")

    for indice in indices_entrenamiento:
        muestras[indice]["particion"] = "entrenamiento"
    for indice in indices_prueba:
        muestras[indice]["particion"] = "prueba"

    modelo = cv2.ml.RTrees_create()
    modelo.setMaxDepth(8)
    modelo.setMinSampleCount(2)
    modelo.setMaxCategories(len(ETIQUETAS))
    modelo.setTermCriteria((cv2.TERM_CRITERIA_MAX_ITER, 120, 0.0))
    modelo.train(
        caracteristicas[indices_entrenamiento],
        cv2.ml.ROW_SAMPLE,
        etiquetas[indices_entrenamiento].reshape(-1, 1),
    )
    _, respuesta = modelo.predict(caracteristicas[indices_prueba])
    predicciones = respuesta.reshape(-1).astype(np.int32)
    matriz, metricas = calcular_metricas(etiquetas[indices_prueba], predicciones)

    directorio_salida.mkdir(parents=True, exist_ok=True)
    with (directorio_salida / "dataset_sintetico.csv").open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=FIELDNAMES)
        escritor.writeheader()
        escritor.writerows(muestras)

    ruta_modelo = directorio_salida / "modelo_calidad_demo.xml"
    modelo.save(str(ruta_modelo))

    evaluacion = {
        "tipo_datos": "sinteticos_no_clinicos",
        "etiquetas": "generadas por umbrales demostrativos, no por profesionales",
        "generado_utc": datetime.now(timezone.utc).isoformat(),
        "semilla": semilla,
        "muestras_total": cantidad,
        "muestras_entrenamiento": int(len(indices_entrenamiento)),
        "muestras_prueba": int(len(indices_prueba)),
        "grupos_entrenamiento": len({muestras[indice]["id_grupo"] for indice in indices_entrenamiento}),
        "grupos_prueba": len({muestras[indice]["id_grupo"] for indice in indices_prueba}),
        "clases": list(ETIQUETAS),
        **metricas,
        "matriz_confusion_filas_reales_columnas_predichas_apta_repetir": matriz.tolist(),
        "advertencia": "Estas métricas solo miden la reproducción de etiquetas sintéticas; no son rendimiento clínico ni validación profesional.",
    }
    with (directorio_salida / "evaluacion_sintetica.json").open("w", encoding="utf-8") as archivo:
        json.dump(evaluacion, archivo, ensure_ascii=False, indent=2)

    return evaluacion


def main() -> None:
    parser = argparse.ArgumentParser(description="Entrena un clasificador académico con datos sintéticos de calidad de imagen.")
    parser.add_argument("--samples", type=int, default=1200, help="Cantidad de filas sintéticas a generar.")
    parser.add_argument("--seed", type=int, default=42, help="Semilla para reproducir dataset y partición.")
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts"), help="Carpeta donde guardar dataset, evaluación y modelo.")
    argumentos = parser.parse_args()

    evaluacion = entrenar(argumentos.samples, argumentos.seed, argumentos.output_dir)
    print(f"Muestras sintéticas: {evaluacion['muestras_total']}")
    print(f"Entrenamiento/prueba: {evaluacion['muestras_entrenamiento']}/{evaluacion['muestras_prueba']}")
    print(f"Exactitud balanceada en prueba sintética por grupos: {evaluacion['exactitud_balanceada']}")
    print(f"Artefactos: {argumentos.output_dir.resolve()}")
    print("No usar como validación profesional ni para decisiones clínicas.")


if __name__ == "__main__":
    main()