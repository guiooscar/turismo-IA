import os
import uuid
from io import BytesIO
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS
from PIL import Image, UnidentifiedImageError

from agents.validator_agent import ValidatorAgentError, run_validator_agent

# Cargar variables de entorno desde la raíz del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


def _resolve_upload_folder(value: str) -> Path:
    folder = Path(value)
    if not folder.is_absolute():
        folder = BASE_DIR / folder
    return folder


def _read_valid_image(file_storage):
    """Devuelve (bytes, mime_type, extension) o lanza ValueError si no es una imagen válida."""
    data = file_storage.read()
    if not data:
        raise ValueError("El archivo de imagen está vacío.")
    try:
        with Image.open(BytesIO(data)) as img:
            img.verify()
        with Image.open(BytesIO(data)) as img:
            image_format = (img.format or "").upper()
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ValueError("El archivo subido no es una imagen válida.") from exc

    mime_type = Image.MIME.get(image_format)
    if not mime_type:
        raise ValueError(f"Formato de imagen no soportado: {image_format or 'desconocido'}.")
    extension = "jpg" if image_format == "JPEG" else image_format.lower()
    return data, mime_type, extension


def create_app(config_overrides=None) -> Flask:
    app = Flask(__name__)
    app.config["UPLOAD_FOLDER"] = str(
        _resolve_upload_folder(os.getenv("UPLOAD_FOLDER", "uploads"))
    )
    app.config["MAX_CONTENT_LENGTH"] = MAX_IMAGE_BYTES + 1024 * 1024
    if config_overrides:
        app.config.update(config_overrides)

    CORS(app, resources={r"/api/*": {"origins": "http://localhost:5173"}})

    @app.get("/api/health")
    def health_check():
        return jsonify({"status": "ok", "service": "turismo-ia-backend"}), 200

    @app.post("/api/cases/analyze")
    def analyze_case():
        description = (request.form.get("description") or "").strip()
        if not description:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error": "El campo 'description' es obligatorio.",
                    }
                ),
                400,
            )

        image_bytes = None
        image_mime_type = None
        image_saved = None

        image_file = request.files.get("image")
        if image_file and image_file.filename:
            try:
                image_bytes, image_mime_type, extension = _read_valid_image(image_file)
            except ValueError as exc:
                return jsonify({"status": "error", "error": str(exc)}), 400

            upload_dir = Path(app.config["UPLOAD_FOLDER"])
            upload_dir.mkdir(parents=True, exist_ok=True)
            image_saved = f"{uuid.uuid4().hex}.{extension}"
            (upload_dir / image_saved).write_bytes(image_bytes)

        try:
            analysis = run_validator_agent(
                description=description,
                location=request.form.get("location"),
                budget=request.form.get("budget"),
                available_time=request.form.get("available_time"),
                interests=request.form.get("interests"),
                image_bytes=image_bytes,
                image_mime_type=image_mime_type,
            )
        except ValidatorAgentError as exc:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error": exc.message,
                        "image_saved": image_saved,
                        "trace": [
                            {
                                "agent": "Agente Validador Multimodal",
                                "tool": "Gemini 2.5 Flash (Visión + JSON)",
                                "source": "Entrada del usuario (texto + imagen)"
                                if image_bytes
                                else "Entrada del usuario (texto)",
                                "status": "error",
                            }
                        ],
                    }
                ),
                exc.status_code,
            )

        return (
            jsonify(
                {
                    "status": "ok",
                    "image_saved": image_saved,
                    "analysis": analysis,
                    "trace": [
                        {
                            "agent": "Agente Validador Multimodal",
                            "tool": "Gemini 2.5 Flash (Visión + JSON)",
                            "source": "Entrada del usuario (texto + imagen)"
                            if image_bytes
                            else "Entrada del usuario (texto)",
                            "status": "ok",
                        }
                    ],
                }
            ),
            200,
        )

    @app.errorhandler(413)
    def too_large(_error):
        return (
            jsonify({"status": "error", "error": "La imagen supera el tamaño máximo de 10 MB."}),
            413,
        )

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("FLASK_PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
