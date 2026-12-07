import hmac
import json
import os
import re
import secrets
import uuid
import zipfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from vision import analizar_calidad_imagen

MAX_PAQUETE_BYTES = 12 * 1024 * 1024
MAX_IMAGEN_BYTES = 8 * 1024 * 1024
MAX_JSON_BYTES = 256 * 1024
MAX_PIXELES = 16_000_000
IMAGE_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}
QUALITY_LABELS = {"pendiente", "apta", "repetir", "indeterminada"}
PROFESSIONAL_LABELS = {
    "sin_conclusion": "Sin conclusión profesional",
    "gripe": "Gripe",
    "resfriado_comun": "Resfriado común",
    "faringitis": "Faringitis",
    "alergia_nasal": "Alergia nasal",
    "deshidratacion": "Deshidratación",
    "enfermedad_por_calor": "Enfermedad relacionada con el calor",
    "sintomas_digestivos": "Síntomas digestivos",
    "patron_dolor_cabeza": "Patrón de dolor de cabeza",
    "otra": "Otra impresión",
    "no_concluyente": "No concluyente",
}
RULE_AGREEMENT = {"sin_valorar", "coincide", "no_coincide", "no_evaluable"}
VISIBLE_FEATURES = {
    "enrojecimiento_aparente",
    "inflamacion_aparente",
    "exudado_aparente",
    "ninguno_observado",
    "no_evaluable",
}
LABEL_IDS = {"apta": 0, "repetir": 1}
FEATURE_NAMES = ("ancho_px", "alto_px", "nitidez_laplaciana", "contraste", "brillo_medio")


def crear_portal_medico(question_labels: dict[str, str]) -> Blueprint:
    portal = Blueprint("doctor", __name__, url_prefix="/doctor")

    def credentials_configured() -> bool:
        return all(
            current_app.config.get(key)
            for key in ("SECRET_KEY", "DOCTOR_USERNAME", "DOCTOR_PASSWORD_HASH")
        )

    def csrf_token() -> str:
        token = session.get("doctor_csrf")
        if not token:
            token = secrets.token_urlsafe(32)
            session["doctor_csrf"] = token
        return token

    def validate_csrf() -> None:
        expected = session.get("doctor_csrf", "")
        provided = request.form.get("csrf_token", "")
        if not expected or not hmac.compare_digest(expected, provided):
            abort(400, description="El formulario expiró. Recarga la página e inténtalo otra vez.")

    def data_root() -> Path:
        root = Path(current_app.config["DOCTOR_DATA_DIR"])
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            if root.stat().st_uid == os.geteuid():
                root.chmod(0o700)
        except OSError:
            current_app.logger.warning("No se pudo inspeccionar el directorio de datos %s", root)
        return root

    def case_path(case_id: str) -> Path:
        if not re.fullmatch(r"[a-f0-9]{32}", case_id):
            abort(404)
        path = data_root() / case_id
        if not path.is_dir() or not (path / "caso.json").is_file():
            abort(404)
        return path

    def load_case(case_id: str) -> tuple[Path, dict[str, object]]:
        directory = case_path(case_id)
        try:
            case = json.loads((directory / "caso.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            abort(500, description="No fue posible leer el caso almacenado.")
        return directory, case

    def list_cases() -> list[dict[str, object]]:
        cases = []
        for case_file in data_root().glob("*/caso.json"):
            try:
                case = json.loads(case_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            cases.append(case)
        return sorted(cases, key=lambda case: case.get("recibido_utc", ""), reverse=True)

    def write_case(directory: Path, case: dict[str, object]) -> None:
        temporary = directory / "caso.json.tmp"
        temporary.write_text(json.dumps(case, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.chmod(0o600)
        temporary.replace(directory / "caso.json")

    @portal.before_request
    def proteger_portal():
        if request.endpoint == "doctor.login":
            return None
        if not credentials_configured():
            return render_template(
                "doctor/login.html",
                configured=False,
                csrf_token="",
                error=None,
            ), 503
        if not session.get("doctor_authenticated"):
            return redirect(url_for("doctor.login"))
        if request.method == "POST":
            validate_csrf()
        return None

    @portal.after_request
    def no_cache_professional_data(response):
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @portal.route("/login", methods=["GET", "POST"])
    def login():
        if not credentials_configured():
            return render_template(
                "doctor/login.html",
                configured=False,
                csrf_token="",
                error=None,
            ), 503
        error = None
        if request.method == "POST":
            validate_csrf()
            username = request.form.get("usuario", "")
            password = request.form.get("contrasena", "")
            stored_username = current_app.config["DOCTOR_USERNAME"]
            password_hash = current_app.config["DOCTOR_PASSWORD_HASH"]
            try:
                valid_password = check_password_hash(password_hash, password)
            except (ValueError, TypeError):
                valid_password = False
            if hmac.compare_digest(username, stored_username) and valid_password:
                session.clear()
                session["doctor_authenticated"] = True
                session["doctor_username"] = stored_username
                session["doctor_csrf"] = secrets.token_urlsafe(32)
                return redirect(url_for("doctor.dashboard"))
            error = "Usuario o contraseña incorrectos."

        return render_template(
            "doctor/login.html",
            configured=True,
            csrf_token=csrf_token(),
            error=error,
        )

    @portal.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("doctor.login"))

    @portal.get("/")
    def dashboard():
        cases = list_cases()
        eligible = sum(
            1
            for case in cases
            if case.get("revision_profesional", {}).get("aprobado_calidad_entrenamiento")
            and case.get("revision_profesional", {}).get("calidad_imagen") in {"apta", "repetir"}
            and case.get("revision_profesional", {}).get("grupo_anonimo")
        )
        return render_template(
            "doctor/dashboard.html",
            cases=cases,
            csrf_token=csrf_token(),
            doctor_user=session.get("doctor_username", "revisor"),
            cases_count=len(cases),
            eligible_count=eligible,
            training_result=session.pop("doctor_training_result", None),
            training_error=session.pop("doctor_training_error", None),
        )

    @portal.post("/casos")
    def upload_case():
        package = request.files.get("paquete")
        if not package or not package.filename:
            flash("Selecciona el ZIP descargado desde el cuestionario.", "error")
            return redirect(url_for("doctor.dashboard"))

        package_bytes = package.stream.read(MAX_PAQUETE_BYTES + 1)
        if len(package_bytes) > MAX_PAQUETE_BYTES:
            flash("El ZIP supera el límite permitido de 12 MB.", "error")
            return redirect(url_for("doctor.dashboard"))

        try:
            with zipfile.ZipFile(BytesIO(package_bytes)) as archive:
                entries = [entry for entry in archive.infolist() if not entry.is_dir()]
                if len(entries) != 2 or any(".." in Path(entry.filename).parts for entry in entries):
                    raise ValueError("El ZIP debe contener solo el registro JSON y una imagen.")
                entry_names = {entry.filename for entry in entries}
                if len(entry_names) != 2 or "registro_revision.json" not in entry_names:
                    raise ValueError("No se encontró el registro esperado dentro del ZIP.")
                json_info = next(entry for entry in entries if entry.filename == "registro_revision.json")
                if json_info.file_size > MAX_JSON_BYTES:
                    raise ValueError("El registro JSON supera el límite permitido.")
                record = json.loads(archive.read(json_info).decode("utf-8"))

                if not isinstance(record, dict) or record.get("esquema") != "paquete_revision_academica_v1":
                    raise ValueError("La versión del paquete no es compatible.")
                consent = record.get("consentimiento")
                if not isinstance(consent, dict) or consent.get("uso_revision_academica_y_posible_entrenamiento") is not True:
                    raise ValueError("El paquete no contiene consentimiento específico.")
                image_info = record.get("archivo_imagen", {})
                if not isinstance(image_info, dict):
                    raise ValueError("Los datos de imagen del paquete no son válidos.")
                image_name = image_info.get("ruta_en_paquete", "")
                if not isinstance(image_name, str):
                    raise ValueError("La ruta de imagen del paquete no es válida.")
                extension = Path(image_name).suffix.lower()
                if image_name != f"imagen{extension}" or extension not in IMAGE_TYPES:
                    raise ValueError("El nombre o formato de imagen no es válido.")
                if image_info.get("tipo_mime") != IMAGE_TYPES[extension] or image_name not in entry_names:
                    raise ValueError("El tipo declarado no coincide con la imagen del ZIP.")
                image_info_zip = next(entry for entry in entries if entry.filename == image_name)
                if image_info_zip.file_size > MAX_IMAGEN_BYTES:
                    raise ValueError("La imagen supera el límite de 8 MB.")
                image_bytes = archive.read(image_info_zip)
        except (zipfile.BadZipFile, json.JSONDecodeError, UnicodeDecodeError, StopIteration, KeyError) as error:
            flash("No se pudo leer el paquete. Comprueba que sea un ZIP válido.", "error")
            return redirect(url_for("doctor.dashboard"))
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("doctor.dashboard"))

        answers = record.get("respuestas")
        if not isinstance(answers, list) or len(answers) > len(question_labels):
            flash("El paquete no contiene una lista de respuestas válida.", "error")
            return redirect(url_for("doctor.dashboard"))
        seen_answers = set()
        allowed_sources = {"texto_confirmado_por_usuario", "respuesta_manual", "sin_responder"}
        for answer in answers:
            if not isinstance(answer, dict):
                flash("Una respuesta del paquete tiene formato inválido.", "error")
                return redirect(url_for("doctor.dashboard"))
            key = answer.get("sintoma")
            value = answer.get("respuesta")
            source = answer.get("origen")
            if (
                not isinstance(key, str)
                or key not in question_labels
                or key in seen_answers
                or (value is not None and type(value) is not bool)
                or not isinstance(source, str)
                or source not in allowed_sources
            ):
                flash("El paquete contiene una respuesta desconocida o duplicada.", "error")
                return redirect(url_for("doctor.dashboard"))
            seen_answers.add(key)

        decoded = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
        if decoded is None:
            flash("La imagen del paquete no se pudo abrir.", "error")
            return redirect(url_for("doctor.dashboard"))
        height, width = decoded.shape[:2]
        if width * height > MAX_PIXELES:
            flash("La imagen supera el límite de 16 megapíxeles.", "error")
            return redirect(url_for("doctor.dashboard"))
        try:
            quality = analizar_calidad_imagen(image_bytes)
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("doctor.dashboard"))

        gray = cv2.cvtColor(decoded, cv2.COLOR_BGR2GRAY)
        group_ref = record.get("id_registro", "")
        if not isinstance(group_ref, str):
            group_ref = ""
        case_id = uuid.uuid4().hex
        case = {
            "case_id": case_id,
            "recibido_utc": datetime.now(timezone.utc).isoformat(),
            "recibido_por": session["doctor_username"],
            "consentimiento_entrenamiento": True,
            "referencia_paquete": group_ref if re.fullmatch(r"[A-Za-z0-9-]{1,64}", group_ref) else None,
            "nombre_imagen_local": f"imagen{extension}",
            "mime_imagen": IMAGE_TYPES[extension],
            "respuestas": [
                {
                    "sintoma": answer["sintoma"],
                    "pregunta": question_labels[answer["sintoma"]],
                    "respuesta": answer["respuesta"],
                    "origen": answer["origen"],
                }
                for answer in answers
            ],
            "metricas_vision": {
                "resultado_heuristico": quality,
                "features": {
                    "ancho_px": width,
                    "alto_px": height,
                    "nitidez_laplaciana": float(cv2.Laplacian(gray, cv2.CV_64F).var()),
                    "contraste": float(gray.std()),
                    "brillo_medio": float(gray.mean()),
                },
            },
            "revision_profesional": {
                "revisor_id": None,
                "grupo_anonimo": "",
                "calidad_imagen": "pendiente",
                "impresion_profesional": "sin_conclusion",
                "coincidencia_reglas": "sin_valorar",
                "rasgos_visibles": [],
                "observaciones": "",
                "aprobado_calidad_entrenamiento": False,
                "revisado_utc": None,
                "historial": [],
            },
        }
        directory = data_root() / case_id
        directory.mkdir(mode=0o700)
        try:
            os.chmod(directory, 0o700)
        except OSError:
            pass
        (directory / f"imagen{extension}").write_bytes(image_bytes)
        (directory / f"imagen{extension}").chmod(0o600)
        write_case(directory, case)
        flash("Caso recibido localmente para revisión profesional.", "success")
        return redirect(url_for("doctor.case_detail", case_id=case_id))

    @portal.get("/casos/<case_id>")
    def case_detail(case_id: str):
        directory, case = load_case(case_id)
        return render_template(
            "doctor/case.html",
            case=case,
            image_url=url_for("doctor.case_image", case_id=case_id),
            csrf_token=csrf_token(),
            professional_labels=PROFESSIONAL_LABELS,
            visible_features=VISIBLE_FEATURES,
            rule_agreement=RULE_AGREEMENT,
            image_exists=(directory / case["nombre_imagen_local"]).is_file(),
        )

    @portal.get("/casos/<case_id>/imagen")
    def case_image(case_id: str):
        directory, case = load_case(case_id)
        image_path = directory / case["nombre_imagen_local"]
        if not image_path.is_file():
            abort(404)
        return send_file(image_path, mimetype=case["mime_imagen"], conditional=False, max_age=0)

    @portal.post("/casos/<case_id>/revision")
    def save_review(case_id: str):
        directory, case = load_case(case_id)
        review = case["revision_profesional"]
        group_id = request.form.get("grupo_anonimo", "").strip()
        quality_label = request.form.get("calidad_imagen", "pendiente")
        professional_label = request.form.get("impresion_profesional", "sin_conclusion")
        agreement = request.form.get("coincidencia_reglas", "sin_valorar")
        visible_features = request.form.getlist("rasgos_visibles")
        observations = request.form.get("observaciones", "").strip()
        approved = request.form.get("aprobado_calidad_entrenamiento") == "si"

        if group_id and not re.fullmatch(r"[A-Za-z0-9_-]{3,48}", group_id):
            flash("El grupo debe ser un código seudónimo de 3 a 48 caracteres, sin nombres.", "error")
            return redirect(url_for("doctor.case_detail", case_id=case_id))
        if quality_label not in QUALITY_LABELS or professional_label not in PROFESSIONAL_LABELS:
            abort(400)
        if agreement not in RULE_AGREEMENT or any(value not in VISIBLE_FEATURES for value in visible_features):
            abort(400)
        if len(observations) > 1000:
            flash("Las observaciones no pueden superar 1000 caracteres.", "error")
            return redirect(url_for("doctor.case_detail", case_id=case_id))
        if approved and (quality_label not in {"apta", "repetir"} or not group_id):
            flash("Para aprobar calidad de imagen para entrenamiento, indica una etiqueta y grupo seudónimo.", "error")
            return redirect(url_for("doctor.case_detail", case_id=case_id))

        reviewed_at = datetime.now(timezone.utc).isoformat()
        review.update(
            {
                "revisor_id": session["doctor_username"],
                "grupo_anonimo": group_id,
                "calidad_imagen": quality_label,
                "impresion_profesional": professional_label,
                "coincidencia_reglas": agreement,
                "rasgos_visibles": visible_features,
                "observaciones": observations,
                "aprobado_calidad_entrenamiento": approved,
                "revisado_utc": reviewed_at,
            }
        )
        review["historial"].append(
            {
                "revisor_id": session["doctor_username"],
                "fecha_utc": reviewed_at,
                "calidad_imagen": quality_label,
                "impresion_profesional": professional_label,
                "aprobado_calidad_entrenamiento": approved,
            }
        )
        write_case(directory, case)
        flash("Corrección profesional guardada en almacenamiento local.", "success")
        return redirect(url_for("doctor.case_detail", case_id=case_id))

    @portal.post("/entrenar-calidad")
    def train_quality():
        cases = list_cases()
        training_cases = [
            case
            for case in cases
            if case["revision_profesional"].get("aprobado_calidad_entrenamiento")
            and case["revision_profesional"].get("calidad_imagen") in LABEL_IDS
            and case["revision_profesional"].get("grupo_anonimo")
            and case.get("consentimiento_entrenamiento") is True
        ]
        try:
            result = train_reviewed_quality_model(training_cases, data_root() / "modelos")
            session["doctor_training_result"] = result
            session.pop("doctor_training_error", None)
        except ValueError as error:
            session["doctor_training_error"] = str(error)
            session.pop("doctor_training_result", None)
        return redirect(url_for("doctor.dashboard"))

    return portal


def train_reviewed_quality_model(cases: list[dict[str, object]], output_dir: Path) -> dict[str, object]:
    if len(cases) < 12:
        raise ValueError("Se requieren al menos 12 casos aprobados para el prototipo de calidad.")

    labels = np.asarray([LABEL_IDS[case["revision_profesional"]["calidad_imagen"]] for case in cases], dtype=np.int32)
    groups = np.asarray([case["revision_profesional"]["grupo_anonimo"] for case in cases])
    if len(set(groups)) < 6 or len(np.unique(labels)) != 2:
        raise ValueError("Se requieren al menos 6 grupos seudónimos y ambas etiquetas de calidad.")

    generator = np.random.default_rng(42)
    unique_groups = np.asarray(sorted(set(groups)))
    train_indices = test_indices = None
    for _ in range(200):
        shuffled = generator.permutation(unique_groups)
        test_groups = set(shuffled[: max(2, round(len(shuffled) * 0.25))])
        test_candidate = np.flatnonzero(np.isin(groups, list(test_groups)))
        train_candidate = np.flatnonzero(~np.isin(groups, list(test_groups)))
        if len(np.unique(labels[test_candidate])) == 2 and len(np.unique(labels[train_candidate])) == 2:
            train_indices, test_indices = train_candidate, test_candidate
            break
    if train_indices is None or test_indices is None:
        raise ValueError("No se pudo separar grupos manteniendo ambas etiquetas en prueba y entrenamiento.")

    features = np.asarray(
        [[float(case["metricas_vision"]["features"][name]) for name in FEATURE_NAMES] for case in cases],
        dtype=np.float32,
    )
    model = cv2.ml.RTrees_create()
    model.setMaxDepth(8)
    model.setMinSampleCount(2)
    model.setMaxCategories(2)
    model.setTermCriteria((cv2.TERM_CRITERIA_MAX_ITER, 120, 0.0))
    model.train(features[train_indices], cv2.ml.ROW_SAMPLE, labels[train_indices].reshape(-1, 1))
    _, predicted = model.predict(features[test_indices])
    predicted = predicted.reshape(-1).astype(np.int32)

    confusion = np.zeros((2, 2), dtype=np.int64)
    for actual, guess in zip(labels[test_indices], predicted, strict=True):
        confusion[int(actual), int(guess)] += 1
    recalls = [
        float(confusion[index, index] / confusion[index, :].sum()) if confusion[index, :].sum() else 0.0
        for index in range(2)
    ]
    output_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    model_path = output_dir / "modelo_calidad_revisado.xml"
    model.save(str(model_path))
    result = {
        "tipo_modelo": "calidad_tecnica_imagen_no_diagnostico",
        "casos_aprobados": len(cases),
        "grupos_entrenamiento": len(set(groups[train_indices])),
        "grupos_prueba": len(set(groups[test_indices])),
        "etiquetas": ["apta", "repetir"],
        "exactitud_balanceada": round(float(np.mean(recalls)), 4),
        "matriz_confusion_filas_reales_columnas_predichas": confusion.tolist(),
        "modelo": model_path.name,
        "advertencia": "Entrenamiento experimental solo para calidad técnica; no diagnostica enfermedades ni se conecta a la interfaz de pacientes.",
        "generado_utc": datetime.now(timezone.utc).isoformat(),
    }
    (output_dir / "evaluacion_calidad_revisada.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result