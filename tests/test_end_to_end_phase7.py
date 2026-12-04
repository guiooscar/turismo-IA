"""Suite integral de pruebas de Fase 7 — Turismo IA (Paso 8).

Cubre de punta a punta:
a) Flujo multimodal válido -> RAG + Geo -> propuesta (confirmed=0) -> confirmación (confirmed=1).
b) Entradas insuficiente, contradictoria y ajena -> detención condicional sin Agente 2.
c) Fallo de servicio externo (Nominatim / OpenRouteService) -> respuesta controlada con advertencia.
d) Persistencia tras reinicio completo de Flask sobre la misma BD SQLite.
"""

import io
import json
from types import SimpleNamespace

import pytest
import requests
from PIL import Image

import orchestrator
from agents import planner_agent, validator_agent
from app import BASE_DIR, create_app
from db import get_case
from tools import geo_tool, rag_tool
from tools.rag_tool import RAGIndex


def _fake_resp(text=None, function_calls=None):
    return SimpleNamespace(
        text=text,
        function_calls=function_calls or [],
        candidates=[],
    )


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (12, 12), color=(38, 59, 50)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def e2e_env(tmp_path, monkeypatch):
    db_file = tmp_path / "phase7_e2e.db"
    uploads_dir = tmp_path / "uploads"
    user_docs_dir = uploads_dir / "docs"
    user_docs_dir.mkdir(parents=True, exist_ok=True)

    index = RAGIndex(data_dir=BASE_DIR / "data", user_docs_dir=user_docs_dir)
    monkeypatch.setattr(rag_tool, "_default_index", index)

    def build_client():
        app = create_app(
            {
                "TESTING": True,
                "UPLOAD_FOLDER": str(uploads_dir),
                "USER_DOCS_DIR": str(user_docs_dir),
                "DATABASE_PATH": str(db_file),
                "RAG_INDEX": index,
            }
        )
        return app.test_client()

    return build_client, db_file, uploads_dir


def test_e2e_a_entrada_valida_multimodal_rag_geo_y_confirmacion(e2e_env, monkeypatch):
    build_client, db_file, uploads_dir = e2e_env
    client = build_client()

    val_json = {
        "validation_status": "valido",
        "reason": "Solicitud multimodal coherente con foto arquitectónica y datos completos.",
        "clarification_questions": [],
        "extracted_data": {
            "destination_or_zone": "La Candelaria y Monserrate, Bogotá",
            "interests": ["historia", "café", "mirador"],
            "budget": "$180.000 COP",
            "available_time": "6 horas",
            "user_location": "Centro Internacional, Bogotá",
            "image_findings": "Arquitectura colonial con balcones tradicionales",
        },
    }
    monkeypatch.setattr(
        validator_agent,
        "_build_client",
        lambda: SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: _fake_resp(text=json.dumps(val_json))
            )
        ),
    )

    monkeypatch.setattr(
        planner_agent,
        "get_place_and_route",
        lambda destination, origin=None, profile="driving-car": {
            "status": "ok",
            "destination_info": {"status": "ok", "lat": 4.6018, "lon": -74.0721},
            "origin_info": {"status": "ok", "lat": 4.6156, "lon": -74.0682},
            "route_info": {
                "status": "ok",
                "source": "OpenRouteService",
                "distance_km": 2.4,
                "duration_min": 14.0,
                "profile": profile,
            },
            "sources_used": ["Nominatim (OpenStreetMap)", "OpenRouteService"],
        },
    )

    turn = {"n": 0}
    plan_json = {
        "title": "Ruta Colonial y Mirador en Bogotá",
        "summary": "Recorrido cultural y gastronómico con distancias verificadas.",
        "estimated_budget": "$140.000 COP",
        "stops": [
            {
                "order": 1,
                "place": "Museo del Oro",
                "activity": "Recorrido por salas prehispánicas",
                "duration": "2 horas",
                "distance_note": "2.4 km (~14 min desde Centro Internacional)",
            }
        ],
        "sources_used": [
            "destinos_turisticos.csv",
            "Nominatim (OpenStreetMap)",
            "OpenRouteService",
        ],
        "warnings": [],
    }

    def fake_planner(**kwargs):
        turn["n"] += 1
        if turn["n"] == 1:
            return _fake_resp(
                function_calls=[
                    SimpleNamespace(
                        name="search_knowledge_base",
                        args={"query": "Museo del Oro Monserrate Bogota", "top_k": 2},
                    ),
                    SimpleNamespace(
                        name="get_place_and_route",
                        args={
                            "destination": "Museo del Oro, Bogotá",
                            "origin": "Centro Internacional, Bogotá",
                            "profile": "driving-car",
                        },
                    ),
                ]
            )
        return _fake_resp(text=json.dumps(plan_json))

    monkeypatch.setattr(
        planner_agent,
        "_build_client",
        lambda: SimpleNamespace(models=SimpleNamespace(generate_content=fake_planner)),
    )

    # 1. Análisis multimodal
    analyze_resp = client.post(
        "/api/cases/analyze",
        data={
            "description": "Recorrido histórico con café y mirador en Bogotá",
            "location": "Centro Internacional, Bogotá",
            "budget": "$180.000 COP",
            "available_time": "6 horas",
            "interests": "Historia, Café",
            "image": (io.BytesIO(_png_bytes()), "fachada.png"),
        },
        content_type="multipart/form-data",
    )
    assert analyze_resp.status_code == 200
    body = analyze_resp.get_json()
    assert body["case_status"] == "planificado"
    assert body["image_saved"] and (uploads_dir / body["image_saved"]).exists()
    assert body["analysis"]["extracted_data"]["image_findings"] is not None
    assert body["itinerary"]["confirmed"] is False

    case_id = body["case_id"]
    itinerary_id = body["itinerary"]["itinerary_id"]

    # 2. Confirmación explícita en SQLite (confirmed=1)
    confirm_resp = client.post(
        f"/api/cases/{case_id}/confirm-save",
        json={"itinerary_id": itinerary_id},
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.get_json()["confirmed"] is True

    case_db = get_case(case_id, db_path=db_file)
    assert case_db["itineraries"][0]["confirmed"] is True


@pytest.mark.parametrize(
    "status_value,description,questions",
    [
        ("insuficiente", "Quiero pasear", ["¿Desde dónde sales?", "¿Cuánto tiempo tienes?"]),
        (
            "contradictorio",
            "Ir caminando a Zipaquirá en 20 minutos con $0",
            ["¿Puedes ampliar el tiempo disponible?"],
        ),
        (
            "ajeno",
            "Ayúdame a balancear un servidor Kubernetes",
            ["¿Qué destino turístico quieres visitar?"],
        ),
    ],
)
def test_e2e_b_entradas_no_validas_detienen_orquestador(
    e2e_env, monkeypatch, status_value, description, questions
):
    build_client, _, _ = e2e_env
    client = build_client()

    val_json = {
        "validation_status": status_value,
        "reason": f"Clasificado como {status_value}.",
        "clarification_questions": questions,
        "extracted_data": {
            "destination_or_zone": None,
            "interests": [],
            "budget": None,
            "available_time": None,
            "user_location": None,
            "image_findings": None,
        },
    }
    monkeypatch.setattr(
        validator_agent,
        "_build_client",
        lambda: SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: _fake_resp(text=json.dumps(val_json))
            )
        ),
    )
    monkeypatch.setattr(
        orchestrator,
        "run_planner_agent",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("El Agente 2 no debe ejecutarse cuando el caso no es válido.")
        ),
    )

    resp = client.post(
        "/api/cases/analyze",
        data={"description": description},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["case_status"] == "pendiente_aclaracion"
    assert body["itinerary"] is None
    assert body["analysis"]["validation_status"] == status_value
    assert body["analysis"]["clarification_questions"] == questions
    assert any(t["tool"] == "orchestrator.branch_stop" for t in body["trace"])


def test_e2e_c_fallo_servicio_externo_geo_devuelve_advertencia_controlada(
    e2e_env, monkeypatch
):
    build_client, _, _ = e2e_env
    client = build_client()

    val_json = {
        "validation_status": "valido",
        "reason": "Solicitud válida para Guatavita.",
        "clarification_questions": [],
        "extracted_data": {
            "destination_or_zone": "Laguna de Guatavita",
            "interests": ["naturaleza"],
            "budget": "$90.000 COP",
            "available_time": "5 horas",
            "user_location": "Bogotá",
            "image_findings": None,
        },
    }
    monkeypatch.setattr(
        validator_agent,
        "_build_client",
        lambda: SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: _fake_resp(text=json.dumps(val_json))
            )
        ),
    )

    # Simular timeout real en Nominatim / requests.get
    def timeout_get(*args, **kwargs):
        raise requests.Timeout("Timeout simulado en Nominatim")

    monkeypatch.setattr(geo_tool.requests, "get", timeout_get)

    turn = {"n": 0}
    plan_with_warning = {
        "title": "Plan Naturaleza en Guatavita",
        "summary": "Propuesta basada en guías locales; ruta en mapa no verificada por fallo externo.",
        "estimated_budget": "$29.000 - $90.000 COP",
        "stops": [
            {
                "order": 1,
                "place": "Laguna de Guatavita",
                "activity": "Sendero ecológico guiado",
                "duration": "3 horas",
                "distance_note": "No verificado",
            }
        ],
        "sources_used": ["destinos_turisticos.csv", "Nominatim (OpenStreetMap)"],
        "warnings": [
            "No fue posible verificar la distancia en mapa por timeout del servicio externo."
        ],
    }

    def fake_planner(**kwargs):
        turn["n"] += 1
        if turn["n"] == 1:
            return _fake_resp(
                function_calls=[
                    SimpleNamespace(
                        name="get_place_and_route",
                        args={"destination": "Laguna de Guatavita", "origin": "Bogotá"},
                    )
                ]
            )
        return _fake_resp(text=json.dumps(plan_with_warning))

    monkeypatch.setattr(
        planner_agent,
        "_build_client",
        lambda: SimpleNamespace(models=SimpleNamespace(generate_content=fake_planner)),
    )

    resp = client.post(
        "/api/cases/analyze",
        data={"description": "Visitar Laguna de Guatavita desde Bogotá"},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"
    assert body["itinerary"]["stops"][0]["distance_note"] == "No verificado"
    assert len(body["itinerary"]["warnings"]) >= 1
    assert any(
        t["tool"] == "geo_tool.get_place_and_route" and t["status"] == "external_error"
        for t in body["trace"]
    )


def test_e2e_d_persistencia_completa_tras_reinicio(e2e_env, monkeypatch):
    build_client, _, _ = e2e_env
    client_1 = build_client()

    val_json = {
        "validation_status": "valido",
        "reason": "Solicitud válida para Mina de Sal de Nemocón.",
        "clarification_questions": [],
        "extracted_data": {
            "destination_or_zone": "Mina de Sal de Nemocón",
            "interests": ["historia", "naturaleza"],
            "budget": "$120.000 COP",
            "available_time": "5 horas",
            "user_location": "Chía",
            "image_findings": None,
        },
    }
    monkeypatch.setattr(
        validator_agent,
        "_build_client",
        lambda: SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: _fake_resp(text=json.dumps(val_json))
            )
        ),
    )
    monkeypatch.setattr(
        orchestrator,
        "run_planner_agent",
        lambda **kwargs: {
            "title": "Ruta Minera en Nemocón",
            "summary": "Visita a túneles y espejos de salmuera.",
            "estimated_budget": "$80.000 COP",
            "stops": [
                {
                    "order": 1,
                    "place": "Mina de Sal de Nemocón",
                    "activity": "Recorrido subterráneo",
                    "duration": "2.5 horas",
                    "distance_note": "25 min desde Zipaquirá",
                }
            ],
            "sources_used": ["destinos_turisticos.csv", "guia_experiencias.txt"],
            "warnings": [],
            "tool_traces": [
                {
                    "agent": "Agente Planificador Turístico",
                    "tool": "rag_tool.search_knowledge_base",
                    "source": "destinos_turisticos.csv",
                    "status": "ok",
                }
            ],
        },
    )

    create_resp = client_1.post(
        "/api/cases/analyze",
        data={"description": "Conocer la Mina de Sal de Nemocón desde Chía"},
        content_type="multipart/form-data",
    )
    assert create_resp.status_code == 200
    case_id = create_resp.get_json()["case_id"]
    itinerary_id = create_resp.get_json()["itinerary"]["itinerary_id"]

    monkeypatch.setattr(
        planner_agent,
        "_build_client",
        lambda: SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: _fake_resp(
                    text="La Mina de Sal de Nemocón abre de 09:00 a 17:00 todos los días."
                )
            )
        ),
    )
    chat_resp = client_1.post(
        f"/api/cases/{case_id}/chat",
        json={"message": "¿Qué horario tiene la Mina de Sal de Nemocón?"},
    )
    assert chat_resp.status_code == 200

    confirm_resp = client_1.post(
        f"/api/cases/{case_id}/confirm-save",
        json={"itinerary_id": itinerary_id},
    )
    assert confirm_resp.status_code == 200

    # Reinicio simulado: nueva instancia de Flask sobre el mismo archivo SQLite
    client_2 = build_client()

    case_resp = client_2.get(f"/api/cases/{case_id}")
    assert case_resp.status_code == 200
    case_data = case_resp.get_json()["case"]
    assert case_data["itineraries"][0]["confirmed"] is True
    assert len(case_data["messages"]) == 2
    assert "09:00 a 17:00" in case_data["messages"][1]["content"]

    logs_resp = client_2.get(f"/api/cases/{case_id}/logs")
    assert logs_resp.status_code == 200
    logs = logs_resp.get_json()["logs"]
    tools = {entry["tool_name"] for entry in logs}
    assert "Gemini 2.5 Flash (Visión + JSON)" in tools
    assert "rag_tool.search_knowledge_base" in tools
    assert "storage_tool.propose_itinerary" in tools
    assert "planner_agent.run_contextual_chat" in tools
    assert "storage_tool.confirm_and_save_itinerary" in tools
