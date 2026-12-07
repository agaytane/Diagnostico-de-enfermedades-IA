import os
import requests
from flask import Flask, jsonify, render_template, request
from doctor_portal import crear_portal_medico
from vision import analizar_calidad_imagen

app = Flask(__name__)
PROLOG_URL = os.getenv("PROLOG_URL", "http://prolog:5000")
MAX_BYTES_IMAGEN = 8 * 1024 * 1024
MAX_BYTES_PAQUETE = 12 * 1024 * 1024
EXTENSIONES_IMAGEN = {".jpg", ".jpeg", ".png", ".webp"}
app.config.update(
    SECRET_KEY=os.getenv("FLASK_SECRET_KEY", ""),
    DOCTOR_USERNAME=os.getenv("DOCTOR_USERNAME", ""),
    DOCTOR_PASSWORD_HASH=os.getenv("DOCTOR_PASSWORD_HASH", ""),
    DOCTOR_DATA_DIR=os.getenv("DOCTOR_DATA_DIR", "/doctor-data"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true",
    MAX_CONTENT_LENGTH=MAX_BYTES_PAQUETE + 64 * 1024,
)

QUESTION_GROUPS = [
    {
        "title": "Síntomas generales y respiratorios",
        "icon": "heart-pulse",
        "questions": [
            {"key": "fiebre", "label": "¿Tienes fiebre o sensación de temperatura elevada?"},
            {"key": "tos", "label": "¿Tienes tos?"},
            {"key": "congestion_nasal", "label": "¿Tienes escurrimiento o congestión nasal?"},
            {"key": "estornudos", "label": "¿Has tenido estornudos frecuentes?"},
            {"key": "dolor_muscular", "label": "¿Tienes dolor muscular o corporal?"},
            {"key": "dolor_cabeza", "label": "¿Tienes dolor de cabeza?"},
            {"key": "dolor_garganta", "label": "¿Te duele la garganta?"},
            {"key": "dolor_al_tragar", "label": "¿Te duele al tragar?"},
            {"key": "inflamacion_garganta", "label": "¿Notas la garganta o las amígdalas inflamadas?"},
        ],
    },
    {
        "title": "Alergias",
        "icon": "flower1",
        "questions": [
            {"key": "picazon_ojos", "label": "¿Sientes picazón en los ojos?"},
            {"key": "picazon_nariz", "label": "¿Sientes picazón en la nariz?"},
            {"key": "lagrimeo", "label": "¿Tienes lagrimeo frecuente?"},
        ],
    },
    {
        "title": "Digestión, hidratación y calor",
        "icon": "droplet-half",
        "questions": [
            {"key": "sed", "label": "¿Tienes mucha sed o la boca muy seca?"},
            {"key": "orina_oscura", "label": "¿Tu orina es más oscura o has orinado menos de lo habitual?"},
            {"key": "mareo", "label": "¿Tienes mareos o debilidad?"},
            {"key": "exposicion_calor", "label": "¿Estuviste expuesto a calor intenso durante un periodo prolongado?"},
            {"key": "nauseas", "label": "¿Tienes náuseas?"},
            {"key": "vomitos", "label": "¿Has vomitado?"},
            {"key": "diarrea", "label": "¿Tienes diarrea?"},
            {"key": "dolor_abdominal", "label": "¿Tienes dolor abdominal?"},
        ],
    },
    {
        "title": "Dolor de cabeza y señales de alarma",
        "icon": "exclamation-triangle",
        "questions": [
            {"key": "dolor_cabeza_pulsatil", "label": "¿El dolor de cabeza se siente pulsátil?"},
            {"key": "sensibilidad_luz", "label": "¿La luz te molesta más de lo habitual?"},
            {"key": "confusion", "label": "¿Tienes confusión o dificultad para mantenerte alerta?"},
            {"key": "dificultad_respirar", "label": "¿Tienes dificultad para respirar?"},
            {"key": "dificultad_tragar_saliva", "label": "¿No puedes tragar saliva o babeas por no poder tragar?"},
        ],
    },
]
QUESTIONS = [question for group in QUESTION_GROUPS for question in group["questions"]]
app.register_blueprint(
    crear_portal_medico(
        {question["key"]: question["label"].replace("¿", "").replace("?", "") for question in QUESTIONS}
    )
)
SYMPTOM_TERMS = {
    "fiebre": ["fiebre", "calentura", "temperatura elevada", "febril"],
    "tos": ["tos", "toser", "tos seca", "tos con flema"],
    "congestion_nasal": ["congestion nasal", "nariz tapada", "mocos", "escurrimiento nasal"],
    "estornudos": ["estornudo", "estornudos"],
    "dolor_muscular": ["dolor muscular", "dolor en el cuerpo", "dolores corporales", "cuerpo cortado"],
    "dolor_cabeza": ["dolor de cabeza", "cefalea", "jaqueca"],
    "dolor_garganta": ["dolor de garganta", "me duele la garganta", "garganta irritada", "ardor de garganta"],
    "dolor_al_tragar": ["dolor al tragar", "me duele al tragar"],
    "inflamacion_garganta": ["garganta inflamada", "amigdalas inflamadas"],
    "picazon_ojos": ["picazon en los ojos", "ojos con picazon"],
    "picazon_nariz": ["picazon en la nariz", "nariz con picazon"],
    "lagrimeo": ["lagrimeo", "ojos llorosos"],
    "sed": ["mucha sed", "sed", "boca seca"],
    "orina_oscura": ["orina oscura", "orino poco", "orino menos"],
    "mareo": ["mareo", "mareos", "debilidad"],
    "exposicion_calor": ["calor intenso", "expuesto al calor", "mucho calor"],
    "nauseas": ["nauseas", "ganas de vomitar"],
    "vomitos": ["vomito", "vomitos", "he vomitado"],
    "diarrea": ["diarrea"],
    "dolor_abdominal": ["dolor abdominal", "dolor de estomago", "dolor de barriga"],
    "dolor_cabeza_pulsatil": ["dolor de cabeza pulsatil", "dolor pulsante en la cabeza"],
    "sensibilidad_luz": ["molestia con la luz", "sensibilidad a la luz", "la luz me molesta"],
    "confusion": ["confusion", "desorientacion", "dificultad para mantenerme alerta"],
    "dificultad_respirar": ["dificultad para respirar", "me cuesta respirar", "falta de aire"],
    "dificultad_tragar_saliva": ["no puedo tragar saliva", "dificultad para tragar saliva", "babeo"],
}

@app.get("/")
def index():
    return render_template(
        "index.html",
        question_groups=QUESTION_GROUPS,
        questions=QUESTIONS,
        symptom_terms=SYMPTOM_TERMS,
    )

@app.errorhandler(413)
def solicitud_demasiado_grande(_error):
    return jsonify({"error": "La solicitud supera el límite permitido de 12 MB."}), 413

@app.post("/api/vision/calidad")
def api_calidad_imagen():
    archivo = request.files.get("imagen")
    if not archivo or not archivo.filename:
        return jsonify({"error": "Selecciona una imagen para revisar."}), 400
    if request.form.get("consentimiento") != "si":
        return jsonify({"error": "Confirma que tienes autorización para procesar la imagen."}), 400

    extension = os.path.splitext(archivo.filename)[1].lower()
    if extension not in EXTENSIONES_IMAGEN:
        return jsonify({"error": "Formato no admitido. Usa JPG, PNG o WebP."}), 400

    contenido = archivo.stream.read(MAX_BYTES_IMAGEN + 1)
    if len(contenido) > MAX_BYTES_IMAGEN:
        return jsonify({"error": "La imagen supera el límite permitido de 8 MB."}), 413

    try:
        resultado = analizar_calidad_imagen(contenido)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    return jsonify(resultado)

@app.post("/api/evaluate")
def api_evaluate():
    payload = request.get_json(silent=True) or {}
    answers = payload.get("answers")
    allowed = {question["key"] for question in QUESTIONS}
    if not isinstance(answers, dict) or any(
        key not in allowed or type(value) is not bool for key, value in answers.items()
    ):
        return jsonify({"error": "Respuestas inválidas"}), 400
    try:
        response = requests.post(
            f"{PROLOG_URL}/evaluate", json={"answers": answers}, timeout=5
        )
        response.raise_for_status()
        return jsonify(response.json())
    except requests.RequestException:
        return jsonify({"error": "No fue posible contactar el motor Prolog"}), 503

@app.get("/health")
def health():
    try:
        r = requests.get(f"{PROLOG_URL}/health", timeout=2)
        r.raise_for_status()
        return jsonify({"status": "ok", "prolog": r.json()})
    except requests.RequestException:
        return jsonify({"status": "degraded", "prolog": "unavailable"}), 503
