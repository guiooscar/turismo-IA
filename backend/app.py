import os
import uuid
from io import BytesIO
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename

from agents.planner_agent import PlannerAgentError
from agents.validator_agent import ValidatorAgentError
from db import (
    add_execution_log,
    get_case,
    get_case_logs,
    init_db,
    list_cases,
    register_document,
)
from orchestrator import process_chat_turn, process_tourism_case
from tools.geo_tool import get_place_and_route
from tools.rag_tool import (
    ALLOWED_DOC_EXTENSIONS,
    RAGIndex,
    get_rag_index,
    search_knowledge_base,
)
from tools.storage_tool import confirm_and_save_itinerary, propose_itinerary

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
    app.config["DATA_DIR"] = str(BASE_DIR / "data")
    app.config["DATABASE_PATH"] = None
    app.config["MAX_CONTENT_LENGTH"] = MAX_IMAGE_BYTES + 1024 * 1024
    if config_overrides:
        app.config.update(config_overrides)

    if app.config.get("TESTING") and app.config.get("DATABASE_PATH") is None:
        upload_parent = Path(app.config["UPLOAD_FOLDER"]).parent
        app.config["DATABASE_PATH"] = str(upload_parent / "pytest_turismo.db")

    init_db(app.config.get("DATABASE_PATH"))

    def _db_path():
        return app.config.get("DATABASE_PATH")

    docs_upload_dir = Path(app.config["UPLOAD_FOLDER"]) / "docs"
    app.config["USER_DOCS_DIR"] = str(docs_upload_dir)

    def _active_rag_index() -> RAGIndex:
        custom_index = app.config.get("RAG_INDEX")
        if custom_index is not None:
            return custom_index
        return get_rag_index()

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

        location_val = (request.form.get("location") or "").strip() or None
        budget_val = (request.form.get("budget") or "").strip() or None
        time_val = (request.form.get("available_time") or "").strip() or None
        interests_val = (request.form.get("interests") or "").strip() or None

        try:
            result = process_tourism_case(
                description=description,
                location=location_val,
                budget=budget_val,
                available_time=time_val,
                interests=interests_val,
                image_bytes=image_bytes,
                image_mime_type=image_mime_type,
                image_saved=image_saved,
                db_path=_db_path(),
            )
        except (ValidatorAgentError, PlannerAgentError) as exc:
            agent_name = (
                "Agente Validador Multimodal"
                if isinstance(exc, ValidatorAgentError)
                else "Agente Planificador Turístico"
            )
            return (
                jsonify(
                    {
                        "status": "error",
                        "error": exc.message,
                        "image_saved": image_saved,
                        "trace": [
                            {
                                "agent": agent_name,
                                "tool": "Gemini 2.5 Flash",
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
                    "case_id": result["case_id"],
                    "case_status": result["status"],
                    "image_saved": result["image_saved"],
                    "analysis": result["analysis"],
                    "itinerary": result["itinerary"],
                    "trace": result["trace"],
                }
            ),
            200,
        )

    @app.get("/api/documents")
    def list_documents():
        rag_index = _active_rag_index()
        docs = rag_index.list_documents()
        return jsonify({"status": "ok", "documents": docs}), 200

    @app.post("/api/documents")
    def upload_document():
        uploaded_file = request.files.get("file")
        if not uploaded_file or not uploaded_file.filename:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error": "Debes adjuntar un archivo en el campo 'file'.",
                    }
                ),
                400,
            )

        safe_name = secure_filename(uploaded_file.filename)
        if not safe_name or "." not in safe_name:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error": "Nombre de archivo inválido. Usa .pdf, .txt o .csv.",
                    }
                ),
                400,
            )

        ext = safe_name.rsplit(".", 1)[-1].lower()
        if ext not in ALLOWED_DOC_EXTENSIONS:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error": f"Extensión '.{ext}' no permitida. Solo se aceptan .pdf, .txt o .csv.",
                    }
                ),
                400,
            )

        target_dir = Path(app.config["USER_DOCS_DIR"])
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / safe_name
        uploaded_file.save(str(target_path))

        try:
            rag_index = _active_rag_index()
            meta = rag_index.index_file(target_path, origin="usuario")
        except Exception as exc:
            target_path.unlink(missing_ok=True)
            return (
                jsonify(
                    {
                        "status": "error",
                        "error": f"No se pudo extraer texto de '{safe_name}': {exc}",
                    }
                ),
                400,
            )

        if meta["chunk_count"] == 0:
            target_path.unlink(missing_ok=True)
            rag_index.reload()
            return (
                jsonify(
                    {
                        "status": "error",
                        "error": f"El archivo '{safe_name}' no contiene texto legible para indexar.",
                    }
                ),
                400,
            )

        register_document(
            filename=meta["filename"],
            file_type=meta["file_type"],
            origin=meta["origin"],
            chunk_count=meta["chunk_count"],
            db_path=_db_path(),
        )
        add_execution_log(
            case_id=None,
            agent_name="Gestor Documental",
            tool_name="rag_tool.index_file",
            source_used=meta["filename"],
            status="ok",
            details={"chunk_count": meta["chunk_count"], "file_type": meta["file_type"]},
            db_path=_db_path(),
        )

        return jsonify({"status": "ok", "document": meta}), 201

    @app.post("/api/rag/search")
    def rag_search():
        payload = request.get_json(silent=True) or {}
        query = (payload.get("query") or "").strip()
        if not query:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error": "El campo 'query' es obligatorio en formato JSON.",
                    }
                ),
                400,
            )

        try:
            top_k = int(payload.get("top_k", 3))
        except (TypeError, ValueError):
            top_k = 3

        custom_index = app.config.get("RAG_INDEX")
        results = (
            custom_index.search(query=query, top_k=top_k)
            if custom_index is not None
            else search_knowledge_base(query=query, top_k=top_k)
        )
        return jsonify({"status": "ok", "query": query, "results": results}), 200

    @app.post("/api/geo/route")
    def geo_route():
        payload = request.get_json(silent=True) or {}
        destination = (payload.get("destination") or "").strip()
        if not destination:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error": "El campo 'destination' es obligatorio.",
                    }
                ),
                400,
            )

        origin = (payload.get("origin") or "").strip() or None
        profile = (payload.get("profile") or "driving-car").strip() or "driving-car"
        result = get_place_and_route(
            destination=destination,
            origin=origin,
            profile=profile,
        )
        return jsonify(result), 200

    @app.get("/api/cases")
    def api_list_cases():
        rows = list_cases(db_path=_db_path())
        return jsonify({"status": "ok", "cases": rows}), 200

    @app.get("/api/cases/<int:case_id>")
    def api_get_case(case_id: int):
        case_data = get_case(case_id, db_path=_db_path())
        if case_data is None:
            return (
                jsonify({"status": "error", "error": f"El caso {case_id} no existe."}),
                404,
            )
        return jsonify({"status": "ok", "case": case_data}), 200

    @app.get("/api/cases/<int:case_id>/logs")
    def api_get_case_logs(case_id: int):
        case_data = get_case(case_id, db_path=_db_path())
        if case_data is None:
            return (
                jsonify({"status": "error", "error": f"El caso {case_id} no existe."}),
                404,
            )
        logs = get_case_logs(case_id, db_path=_db_path())
        return jsonify({"status": "ok", "case_id": case_id, "logs": logs}), 200

    @app.post("/api/cases/<int:case_id>/confirm-save")
    def api_confirm_save_itinerary(case_id: int):
        case_data = get_case(case_id, db_path=_db_path())
        if case_data is None:
            return (
                jsonify({"status": "error", "error": f"El caso {case_id} no existe."}),
                404,
            )

        payload = request.get_json(silent=True) or {}
        itinerary_id = payload.get("itinerary_id")

        if itinerary_id is None:
            title = (payload.get("title") or "").strip()
            if not title:
                return (
                    jsonify(
                        {
                            "status": "error",
                            "error": "Debes indicar 'itinerary_id' o los datos del itinerario ('title', 'stops').",
                        }
                    ),
                    400,
                )
            proposed = propose_itinerary(
                case_id=case_id,
                title=title,
                summary=(payload.get("summary") or "").strip(),
                stops=payload.get("stops") or [],
                estimated_budget=(payload.get("estimated_budget") or "").strip(),
                sources=payload.get("sources") or [],
                db_path=_db_path(),
            )
            itinerary_id = proposed["itinerary_id"]

        try:
            confirmed = confirm_and_save_itinerary(
                itinerary_id=int(itinerary_id),
                case_id=case_id,
                db_path=_db_path(),
            )
        except (ValueError, TypeError) as exc:
            return jsonify({"status": "error", "error": str(exc)}), 404

        return jsonify({"status": "ok", **confirmed}), 200

    @app.post("/api/cases/<int:case_id>/chat")
    def api_case_chat(case_id: int):
        case_data = get_case(case_id, db_path=_db_path())
        if case_data is None:
            return (
                jsonify({"status": "error", "error": f"El caso {case_id} no existe."}),
                404,
            )

        payload = request.get_json(silent=True) or {}
        message = (payload.get("message") or "").strip()
        if not message:
            return (
                jsonify(
                    {
                        "status": "error",
                        "error": "El campo 'message' es obligatorio.",
                    }
                ),
                400,
            )

        try:
            chat_result = process_chat_turn(
                case_id=case_id,
                user_message=message,
                db_path=_db_path(),
            )
        except PlannerAgentError as exc:
            return jsonify({"status": "error", "error": exc.message}), exc.status_code

        return jsonify({"status": "ok", **chat_result}), 200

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
