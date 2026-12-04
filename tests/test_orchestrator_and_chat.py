"""Pruebas del Orquestador condicional, Agente 2 Planificador (tool calling) y Chat contextual (Paso 7)."""

import json
from types import SimpleNamespace

import pytest

import orchestrator
from agents import planner_agent, validator_agent
from app import BASE_DIR, create_app
from db import get_case, get_case_logs
from tools import rag_tool
from tools.rag_tool import RAGIndex


def _make_gemini_response(text=None, function_calls=None):
    return SimpleNamespace(
        text=text,
        function_calls=function_calls or [],
        candidates=[],
    )


@pytest.fixture
def orch_env(tmp_path, monkeypatch):
    """Prepara app Flask aislada con SQLite temporal y RAGIndex real sobre data/."""
    db_file = tmp_path / "orch_test.db"
    user_docs = tmp_path / "uploads" / "docs"
    user_docs.mkdir(parents=True, exist_ok=True)

    index = RAGIndex(data_dir=BASE_DIR / "data", user_docs_dir=user_docs)
    monkeypatch.setattr(rag_tool, "_default_index", index)

    app = create_app(
        {
            "TESTING": True,
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "USER_DOCS_DIR": str(user_docs),
            "DATABASE_PATH": str(db_file),
            "RAG_INDEX": index,
        }
    )
    return app.test_client(), db_file


def test_ramificacion_1_caso_insuficiente_detiene_flujo(orch_env, monkeypatch):
    client, db_file = orch_env

    val_payload = {
        "validation_status": "insuficiente",
        "reason": "Falta el destino o zona y el tiempo disponible.",
        "clarification_questions": ["¿Qué ciudad deseas visitar?", "¿Cuánto tiempo tienes?"],
        "extracted_data": {
            "destination_or_zone": None,
            "interests": ["pasear"],
            "budget": None,
            "available_time": None,
            "user_location": None,
            "image_findings": None,
        },
    }
    fake_val = SimpleNamespace(
        models=SimpleNamespace(
            generate_content=lambda **kwargs: _make_gemini_response(
                text=json.dumps(val_payload)
            )
        )
    )
    monkeypatch.setattr(validator_agent, "_build_client", lambda: fake_val)

    planner_called = {"flag": False}

    def fail_if_called(*args, **kwargs):
        planner_called["flag"] = True
        raise AssertionError("No debe llamarse al Agente Planificador en un caso insuficiente.")

    monkeypatch.setattr(orchestrator, "run_planner_agent", fail_if_called)

    resp = client.post(
        "/api/cases/analyze",
        data={"description": "Quiero salir a pasear"},
        content_type="multipart/form-data",
    )

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"
    assert body["case_status"] == "pendiente_aclaracion"
    assert body["itinerary"] is None
    assert len(body["analysis"]["clarification_questions"]) == 2
    assert planner_called["flag"] is False

    # Verificar en SQLite que no hay itinerario y sí hay log de branch_stop
    case_id = body["case_id"]
    case_db = get_case(case_id, db_path=db_file)
    assert case_db["status"] == "pendiente_aclaracion"
    assert case_db["itineraries"] == []

    logs = get_case_logs(case_id, db_path=db_file)
    assert any(log["tool_name"] == "orchestrator.branch_stop" for log in logs)


def test_ramificacion_2_caso_valido_ejecuta_herramientas_y_propone_itinerario(
    orch_env, monkeypatch
):
    client, db_file = orch_env

    # 1. Mock del Agente 1 Validador -> valido
    val_payload = {
        "validation_status": "valido",
        "reason": "Solicitud completa para visitar Zipaquirá.",
        "clarification_questions": [],
        "extracted_data": {
            "destination_or_zone": "Catedral de Sal de Zipaquirá",
            "interests": ["historia", "cultura"],
            "budget": "$160.000 COP",
            "available_time": "5 horas",
            "user_location": "Centro Internacional, Bogotá",
            "image_findings": None,
        },
    }
    monkeypatch.setattr(
        validator_agent,
        "_build_client",
        lambda: SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: _make_gemini_response(
                    text=json.dumps(val_payload)
                )
            )
        ),
    )

    # 2. Mock de geo_tool para no depender de internet en el test
    monkeypatch.setattr(
        planner_agent,
        "get_place_and_route",
        lambda destination, origin=None, profile="driving-car": {
            "status": "ok",
            "destination_info": {"status": "ok", "lat": 5.0187, "lon": -74.0103},
            "origin_info": {"status": "ok", "lat": 4.6156, "lon": -74.0682},
            "route_info": {
                "status": "ok",
                "source": "OpenRouteService",
                "distance_km": 48.5,
                "duration_min": 65.0,
                "profile": profile,
            },
            "sources_used": ["Nominatim (OpenStreetMap)", "OpenRouteService"],
        },
    )

    # 3. Mock de Gemini para Agente 2 Planificador: turno 1 pide RAG + Geo; turno 2 emite JSON final
    planner_call_count = {"n": 0}
    final_itinerary_json = {
        "title": "Mañana Subterránea en Zipaquirá",
        "summary": "Recorrido por la Catedral de Sal y Plaza de los Comuneros (48.5 km, 65 min).",
        "estimated_budget": "$120.000 - $160.000 COP",
        "stops": [
            {
                "order": 1,
                "place": "Catedral de Sal de Zipaquirá",
                "activity": "Recorrido guiado por las estaciones y nave central",
                "duration": "3.5 horas",
                "distance_note": "48.5 km desde Centro Internacional (~65 min en carro)",
            }
        ],
        "sources_used": [
            "destinos_turisticos.csv",
            "Nominatim (OpenStreetMap)",
            "OpenRouteService",
        ],
        "warnings": [],
    }

    def fake_planner_generate(**kwargs):
        planner_call_count["n"] += 1
        if planner_call_count["n"] == 1:
            return _make_gemini_response(
                function_calls=[
                    SimpleNamespace(
                        name="search_knowledge_base",
                        args={"query": "Catedral de Sal de Zipaquirá", "top_k": 2},
                    ),
                    SimpleNamespace(
                        name="get_place_and_route",
                        args={
                            "destination": "Catedral de Sal de Zipaquirá",
                            "origin": "Centro Internacional, Bogotá",
                            "profile": "driving-car",
                        },
                    ),
                ]
            )
        return _make_gemini_response(text=json.dumps(final_itinerary_json))

    monkeypatch.setattr(
        planner_agent,
        "_build_client",
        lambda: SimpleNamespace(
            models=SimpleNamespace(generate_content=fake_planner_generate)
        ),
    )

    resp = client.post(
        "/api/cases/analyze",
        data={
            "description": "Quiero visitar la Catedral de Sal de Zipaquirá",
            "location": "Centro Internacional, Bogotá",
            "budget": "$160.000 COP",
            "available_time": "5 horas",
            "interests": "Historia, Cultura",
        },
        content_type="multipart/form-data",
    )

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"
    assert body["case_status"] == "planificado"
    assert body["itinerary"] is not None
    assert body["itinerary"]["confirmed"] is False
    assert body["itinerary"]["itinerary_id"] >= 1
    assert "destinos_turisticos.csv" in body["itinerary"]["sources_used"]

    # Verificar logs en SQLite (Agente 1 + RAG + Geo + propose_itinerary)
    logs = get_case_logs(body["case_id"], db_path=db_file)
    tools_logged = [entry["tool_name"] for entry in logs]
    assert "Gemini 2.5 Flash (Visión + JSON)" in tools_logged
    assert "rag_tool.search_knowledge_base" in tools_logged
    assert "geo_tool.get_place_and_route" in tools_logged
    assert "storage_tool.propose_itinerary" in tools_logged


def test_chat_contextual_con_memoria_sqlite(orch_env, monkeypatch):
    client, db_file = orch_env

    # Crear caso inicial válido con Agente 1 y 2 mockeados
    val_payload = {
        "validation_status": "valido",
        "reason": "OK",
        "clarification_questions": [],
        "extracted_data": {
            "destination_or_zone": "Museo del Oro",
            "interests": ["historia"],
            "budget": "$100.000 COP",
            "available_time": "4 horas",
            "user_location": "Bogotá",
            "image_findings": None,
        },
    }
    monkeypatch.setattr(
        validator_agent,
        "_build_client",
        lambda: SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: _make_gemini_response(
                    text=json.dumps(val_payload)
                )
            )
        ),
    )
    monkeypatch.setattr(
        orchestrator,
        "run_planner_agent",
        lambda **kwargs: {
            "title": "Museo del Oro y La Candelaria",
            "summary": "Paseo histórico",
            "estimated_budget": "$50.000 COP",
            "stops": [{"order": 1, "place": "Museo del Oro", "activity": "Visita", "duration": "2h", "distance_note": "1 km"}],
            "sources_used": ["destinos_turisticos.csv"],
            "warnings": [],
            "tool_traces": [],
        },
    )

    create_resp = client.post(
        "/api/cases/analyze",
        data={"description": "Visitar Museo del Oro en Bogotá"},
        content_type="multipart/form-data",
    )
    case_id = create_resp.get_json()["case_id"]

    # Validaciones 400 y 404 del endpoint de chat
    assert client.post(f"/api/cases/{case_id}/chat", json={"message": "   "}).status_code == 400
    assert client.post("/api/cases/999999/chat", json={"message": "Hola"}).status_code == 404

    # Mock de Gemini para Chat Contextual capturando prompts para verificar memoria
    prompts_seen = []

    def fake_chat_generate(**kwargs):
        contents = kwargs["contents"]
        prompts_seen.append(contents[0].parts[0].text)
        turn = len(prompts_seen)
        if turn == 1:
            return _make_gemini_response(
                text="El Museo del Oro cierra los lunes y cuesta $5.000 COP según destinos_turisticos.csv."
            )
        return _make_gemini_response(
            text="Como vimos en tu pregunta anterior sobre el lunes, te sugiero ir el martes."
        )

    monkeypatch.setattr(
        planner_agent,
        "_build_client",
        lambda: SimpleNamespace(
            models=SimpleNamespace(generate_content=fake_chat_generate)
        ),
    )

    # Turno 1
    r1 = client.post(
        f"/api/cases/{case_id}/chat",
        json={"message": "¿Qué día cierra el Museo del Oro?"},
    )
    assert r1.status_code == 200
    b1 = r1.get_json()
    assert "cierra los lunes" in b1["reply"]
    assert "destinos_turisticos.csv" in b1["sources_used"]
    assert len(b1["messages"]) == 2

    # Turno 2: debe incluir el historial del turno 1 en el contexto enviado al modelo
    r2 = client.post(
        f"/api/cases/{case_id}/chat",
        json={"message": "Entonces mejor voy otro día, ¿cuál me recomiendas?"},
    )
    assert r2.status_code == 200
    b2 = r2.get_json()
    assert len(b2["messages"]) == 4
    assert "¿Qué día cierra el Museo del Oro?" in prompts_seen[1]
    assert len(get_case(case_id, db_path=db_file)["messages"]) == 4
