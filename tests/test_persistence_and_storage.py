"""Pruebas de persistencia SQLite (backend/db.py) y storage_tool.py (Paso 6)."""

import json
from types import SimpleNamespace

from agents import planner_agent, validator_agent
from app import create_app
from db import create_case, get_case_logs, get_connection, init_db
from tools.storage_tool import confirm_and_save_itinerary, propose_itinerary


def test_init_db_crea_las_5_tablas(tmp_path):
    db_file = tmp_path / "nested" / "turismo_test.db"
    init_db(db_file)
    assert db_file.exists()

    with get_connection(db_file) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    table_names = {r["name"] for r in rows}
    assert table_names == {
        "cases",
        "documents",
        "messages",
        "itineraries",
        "execution_logs",
    }


def test_flujo_dos_pasos_propose_y_confirm_itinerary(tmp_path):
    db_file = tmp_path / "storage_flow.db"
    init_db(db_file)

    case_id = create_case(
        description="Recorrido por La Candelaria y Monserrate",
        validation_status="valido",
        analysis={"validation_status": "valido", "reason": "Completo"},
        location="Centro Internacional, Bogotá",
        budget="$180.000 COP",
        available_time="6 horas",
        interests="Historia, Café",
        db_path=db_file,
    )

    proposed = propose_itinerary(
        case_id=case_id,
        title="Ruta Histórica y Cafetera",
        summary="Medio día cultural",
        stops=[{"order": 1, "name": "Museo del Oro"}],
        estimated_budget="$140.000 COP",
        sources=["destinos_turisticos.csv"],
        db_path=db_file,
    )
    assert proposed["status"] == "pending_confirmation"
    assert proposed["confirmed"] is False
    itinerary_id = proposed["itinerary_id"]

    # Antes de confirmar, confirmed debe ser 0 en SQLite
    with get_connection(db_file) as conn:
        row_before = conn.execute(
            "SELECT confirmed, confirmed_at FROM itineraries WHERE id = ?",
            (itinerary_id,),
        ).fetchone()
    assert row_before["confirmed"] == 0
    assert row_before["confirmed_at"] is None

    confirmed = confirm_and_save_itinerary(
        itinerary_id=itinerary_id,
        case_id=case_id,
        db_path=db_file,
    )
    assert confirmed["status"] == "confirmed"
    assert confirmed["confirmed"] is True
    assert confirmed["itinerary"]["confirmed"] is True
    assert confirmed["confirmed_at"] is not None

    logs = get_case_logs(case_id, db_path=db_file)
    assert len(logs) == 1
    assert logs[0]["tool_name"] == "storage_tool.confirm_and_save_itinerary"
    assert logs[0]["status"] == "ok"
    assert logs[0]["details"]["itinerary_id"] == itinerary_id


def test_persistencia_entre_reinicios_de_app(tmp_path, monkeypatch):
    db_file = tmp_path / "restart_test.db"

    fake_analysis = {
        "validation_status": "valido",
        "reason": "Solicitud completa y coherente.",
        "clarification_questions": [],
        "extracted_data": {
            "destination_or_zone": "Zipaquirá",
            "interests": ["Historia", "Sal"],
            "budget": "$150.000 COP",
            "available_time": "5 horas",
            "user_location": "Bogotá Norte",
            "image_findings": None,
        },
    }

    fake_client = SimpleNamespace(
        models=SimpleNamespace(
            generate_content=lambda **kwargs: SimpleNamespace(
                text=json.dumps(fake_analysis)
            )
        )
    )
    monkeypatch.setattr(validator_agent, "_build_client", lambda: fake_client)

    fake_itinerary = {
        "title": "Escapada a Zipaquirá",
        "summary": "Mañana subterránea",
        "estimated_budget": "$120.000 COP",
        "stops": [
            {
                "order": 1,
                "place": "Catedral de Sal",
                "activity": "Recorrido guiado",
                "duration": "3h",
                "distance_note": "No verificado",
            }
        ],
        "sources_used": ["destinos_turisticos.csv"],
        "warnings": [],
    }
    monkeypatch.setattr(
        planner_agent,
        "_build_client",
        lambda: SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: SimpleNamespace(
                    text=json.dumps(fake_itinerary),
                    function_calls=[],
                    candidates=[],
                )
            )
        ),
    )

    # Primera instancia de la aplicación (antes del reinicio)
    app_1 = create_app(
        {
            "TESTING": True,
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "DATABASE_PATH": str(db_file),
        }
    )
    client_1 = app_1.test_client()

    analyze_resp = client_1.post(
        "/api/cases/analyze",
        data={
            "description": "Visitar Catedral de Sal de Zipaquirá",
            "location": "Bogotá Norte",
            "budget": "$150.000 COP",
            "available_time": "5 horas",
            "interests": "Historia",
        },
        content_type="multipart/form-data",
    )
    assert analyze_resp.status_code == 200
    analyze_body = analyze_resp.get_json()
    case_id = analyze_body["case_id"]
    itinerary_id = analyze_body["itinerary"]["itinerary_id"]

    confirm_resp = client_1.post(
        f"/api/cases/{case_id}/confirm-save",
        json={"itinerary_id": itinerary_id},
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.get_json()["confirmed"] is True

    # Segunda instancia de Flask simulando reinicio completo
    app_2 = create_app(
        {
            "TESTING": True,
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "DATABASE_PATH": str(db_file),
        }
    )
    client_2 = app_2.test_client()

    list_resp = client_2.get("/api/cases")
    assert list_resp.status_code == 200
    cases_list = list_resp.get_json()["cases"]
    assert len(cases_list) == 1
    assert cases_list[0]["id"] == case_id

    detail_resp = client_2.get(f"/api/cases/{case_id}")
    assert detail_resp.status_code == 200
    case_detail = detail_resp.get_json()["case"]
    assert case_detail["validation_status"] == "valido"
    assert case_detail["status"] == "planificado"
    assert len(case_detail["itineraries"]) == 1
    assert case_detail["itineraries"][0]["confirmed"] is True
    assert case_detail["itineraries"][0]["title"] == "Escapada a Zipaquirá"

    logs_resp = client_2.get(f"/api/cases/{case_id}/logs")
    assert logs_resp.status_code == 200
    logs = logs_resp.get_json()["logs"]
    tool_names = [log["tool_name"] for log in logs]
    assert "Gemini 2.5 Flash (Visión + JSON)" in tool_names
    assert "storage_tool.confirm_and_save_itinerary" in tool_names


def test_case_id_inexistente_devuelve_404(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "DATABASE_PATH": str(tmp_path / "notfound.db"),
        }
    )
    client = app.test_client()

    assert client.get("/api/cases/999999").status_code == 404
    assert client.get("/api/cases/999999/logs").status_code == 404
