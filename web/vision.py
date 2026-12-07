import cv2
import numpy as np

MIN_ANCHO = 320
MIN_ALTO = 240
MAX_PIXELES = 16_000_000
NITIDEZ_MINIMA = 45.0
CONTRASTE_MINIMO = 18.0
BRILLO_MINIMO = 35.0
BRILLO_MAXIMO = 220.0


def analizar_calidad_imagen(contenido: bytes) -> dict[str, object]:
    if not contenido:
        raise ValueError("El archivo no contiene datos de imagen.")

    datos = np.frombuffer(contenido, dtype=np.uint8)
    imagen = cv2.imdecode(datos, cv2.IMREAD_COLOR)
    if imagen is None:
        raise ValueError("No se pudo leer la imagen. Usa JPG, PNG o WebP.")

    alto, ancho = imagen.shape[:2]
    if ancho * alto > MAX_PIXELES:
        raise ValueError("La imagen supera el límite de 16 megapíxeles.")

    escala_grises = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)
    nitidez = float(cv2.Laplacian(escala_grises, cv2.CV_64F).var())
    contraste = float(escala_grises.std())
    brillo = float(escala_grises.mean())

    comprobaciones = [
        {
            "nombre": "Resolución",
            "valor": f"{ancho} × {alto} píxeles",
            "aceptable": ancho >= MIN_ANCHO and alto >= MIN_ALTO,
            "detalle": f"Mínimo: {MIN_ANCHO} × {MIN_ALTO} píxeles.",
        },
        {
            "nombre": "Nitidez estimada",
            "valor": round(nitidez, 1),
            "aceptable": nitidez >= NITIDEZ_MINIMA,
            "detalle": "Una puntuación baja puede indicar desenfoque o movimiento.",
        },
        {
            "nombre": "Contraste",
            "valor": round(contraste, 1),
            "aceptable": contraste >= CONTRASTE_MINIMO,
            "detalle": "Se recomienda más contraste entre luces y sombras.",
        },
        {
            "nombre": "Iluminación",
            "valor": round(brillo, 1),
            "aceptable": BRILLO_MINIMO <= brillo <= BRILLO_MAXIMO,
            "detalle": "Evita imágenes demasiado oscuras o sobreexpuestas.",
        },
    ]
    apta = all(comprobacion["aceptable"] for comprobacion in comprobaciones)

    return {
        "apta": apta,
        "comprobaciones": comprobaciones,
        "mensaje": (
            "La imagen cumple los criterios técnicos configurados."
            if apta
            else "Conviene repetir la captura siguiendo las recomendaciones."
        ),
        "limitacion": "Esta revisión no analiza síntomas ni diagnostica enfermedades.",
    }