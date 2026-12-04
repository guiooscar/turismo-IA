"""Pruebas del Agente 1 (Validador Multimodal) y del endpoint POST /api/cases/analyze.

El cliente de Gemini se reemplaza por un doble de prueba: no se hacen llamadas de red.
"""

import io
import json
from types import SimpleNamespace

import pytest
from PIL import Image

from agents import planner_agent, validator_agent
from app import create_app

ALLOWED_STATUSES = {"valido", "insuficiente", "contradictorio", "ajeno"}
EXTRACTED_KEYS = {
    "destination_or_zone",
    "interests",
    "budget",
    "available_time",
    "user_location",
    "image_findings",
}


def make_agent_output(status, questions=None, **extracted):
    data = {
        "destination_or_zone": None,
        "interests": [],
        "budget": None,
        "available_time": None,
        "user_location": None,
        "image_findings": None,
    }
    data.update(extracted)
    return {
        "validation_status": status,
        "reason": f"Clasificación de prueba: {status}",
        "clarification_questions": questions or [],
        "extracted_data": data,
    }


class FakeModels:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def generate_content(self, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        text = self.payload if isinstance(self.payload, str) else json.dumps(self.payload)
        return SimpleNamespace(text=text)


class FakeClient:
    def __init__(self, payload):
        self.models = FakeModels(payload)


@pytest.fixture
def client_factory(monkeypatch, tmp_path):
    """Crea un cliente de prueba de Flask con Gemini simulado."""

    def _factory(payload):
        fake = FakeClient(payload)
        monkeypatch.setattr(validator_agent, "_build_client", lambda: fake)
        monkeypatch.setattr(
            planner_agent,
            "_build_client",
            lambda: FakeClient(
                {
                    "title": "Itinerario de prueba",
                    "summary": "Resumen",
                    "estimated_budget": "$100.000 COP",
                    "stops": [],
                    "sources_used": [],
                    "warnings": [],
                }
            ),
        )
        app = create_app({"TESTING": True, "UPLOAD_FOLDER": str(tmp_path)})
        return app.test_client(), fake

    return _factory


def png_bytes():
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), color=(213, 166, 107)).save(buffer, format="PNG")
    return buffer.getvalue()


def assert_contract(body, expected_status):
    assert body["status"] == "ok"
    assert "image_saved" in body
    analysis = body["analysis"]
    assert set(analysis) == {
        "validation_status",
        "reason",
        "clarification_questions",
        "extracted_data",
    }
    assert analysis["validation_status"] in ALLOWED_STATUSES
    assert analysis["validation_status"] == expected_status
    assert isinstance(analysis["reason"], str) and analysis["reason"]
    assert isinstance(analysis["clarification_questions"], list)
    assert set(analysis["extracted_data"]) == EXTRACTED_KEYS
    assert isinstance(analysis["extracted_data"]["interests"], list)

    trace = body["trace"]
    assert isinstance(trace, list) and len(trace) >= 1
    assert trace[0]["agent"] == "Agente Validador Multimodal"
    assert trace[0]["tool"] == "Gemini 2.5 Flash (Visión + JSON)"
    assert trace[0]["status"] == "ok"
    assert set(trace[0]) == {"agent", "tool", "source", "status"}


# ---------------------------------------------------------------------------
# Los 4 estados de validación
# ---------------------------------------------------------------------------


def test_estado_valido_con_imagen(client_factory, tmp_path):
    payload = make_agent_output(
        "valido",
        destination_or_zone="Centro histórico de Bogotá",
        interests=["historia", "café"],
        budget="$180.000 COP",
        available_time="6 horas",
        user_location="Centro Internacional, Bogotá",
        image_findings="Calle colonial con balcones de madera",
    )
    client, fake = client_factory(payload)

    response = client.post(
        "/api/cases/analyze",
        data={
            "description": "Recorrido cultural por La Candelaria con café y mirador",
            "location": "Centro Internacional, Bogotá",
            "budget": "$180.000 COP",
            "available_time": "6 horas",
            "interests": "Historia, Café",
            "image": (io.BytesIO(png_bytes()), "referencia.png"),
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    body = response.get_json()
    assert_contract(body, "valido")
    assert body["analysis"]["clarification_questions"] == []
    assert body["trace"][0]["source"] == "Entrada del usuario (texto + imagen)"

    # La imagen se guardó con nombre único y se envió a Gemini como Part multimodal
    assert body["image_saved"] and body["image_saved"].endswith(".png")
    assert (tmp_path / body["image_saved"]).exists()
    contents = fake.models.calls[0]["contents"]
    assert len(contents) == 2
    assert fake.models.calls[0]["config"].response_mime_type == "application/json"


def test_estado_insuficiente(client_factory):
    payload = make_agent_output(
        "insuficiente",
        questions=["¿Desde dónde comienzas?", "¿Cuánto tiempo tienes?"],
        interests=["pasear"],
    )
    client, fake = client_factory(payload)

    response = client.post(
        "/api/cases/analyze",
        data={"description": "Quiero salir a pasear pronto"},
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    body = response.get_json()
    assert_contract(body, "insuficiente")
    assert len(body["analysis"]["clarification_questions"]) == 2
    assert body["image_saved"] is None
    assert body["analysis"]["extracted_data"]["image_findings"] is None
    assert len(fake.models.calls[0]["contents"]) == 1


def test_estado_contradictorio(client_factory):
    payload = make_agent_output(
        "contradictorio",
        questions=["¿Puedes ampliar tu presupuesto?"],
        budget="$0 COP",
        available_time="45 minutos",
    )
    client, _ = client_factory(payload)

    response = client.post(
        "/api/cases/analyze",
        data={
            "description": "Cena de lujo y tour en helicóptero por Cartagena",
            "budget": "$0 COP",
            "available_time": "45 minutos",
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    assert_contract(response.get_json(), "contradictorio")


def test_estado_ajeno(client_factory):
    payload = make_agent_output(
        "ajeno",
        questions=["¿Qué destino o experiencia turística te gustaría planear?"],
    )
    client, _ = client_factory(payload)

    response = client.post(
        "/api/cases/analyze",
        data={"description": "Configura un clúster de Kubernetes con Nginx"},
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    assert_contract(response.get_json(), "ajeno")


# ---------------------------------------------------------------------------
# Rechazos 400
# ---------------------------------------------------------------------------


def test_rechaza_sin_descripcion(client_factory):
    client, fake = client_factory(make_agent_output("valido"))

    response = client.post(
        "/api/cases/analyze",
        data={"description": "   ", "location": "Bogotá"},
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    assert "description" in response.get_json()["error"]
    assert fake.models.calls == []


def test_rechaza_archivo_que_no_es_imagen(client_factory, tmp_path):
    client, fake = client_factory(make_agent_output("valido"))

    response = client.post(
        "/api/cases/analyze",
        data={
            "description": "Ruta gastronómica en Medellín",
            "image": (io.BytesIO(b"esto es texto plano, no una imagen"), "falsa.png"),
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    assert "imagen" in response.get_json()["error"].lower()
    assert fake.models.calls == []
    assert list(tmp_path.iterdir()) == []


# ---------------------------------------------------------------------------
# Robustez del contrato y errores controlados
# ---------------------------------------------------------------------------


def test_json_con_estado_no_permitido_devuelve_502(client_factory):
    client, _ = client_factory(make_agent_output("aprobado"))

    response = client.post(
        "/api/cases/analyze",
        data={"description": "Paseo por Salento"},
        content_type="multipart/form-data",
    )

    assert response.status_code == 502
    assert "validation_status" in response.get_json()["error"]


def test_respuesta_no_json_devuelve_502(client_factory):
    client, _ = client_factory("esto no es json")

    response = client.post(
        "/api/cases/analyze",
        data={"description": "Paseo por Salento"},
        content_type="multipart/form-data",
    )

    assert response.status_code == 502


def test_clave_placeholder_lanza_error_controlado(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "tu_api_key_de_gemini_aqui")
    with pytest.raises(validator_agent.ValidatorAgentError) as exc_info:
        validator_agent.run_validator_agent("Recorrido por Cartagena")
    assert exc_info.value.status_code == 503
    assert "GEMINI_API_KEY" in exc_info.value.message
