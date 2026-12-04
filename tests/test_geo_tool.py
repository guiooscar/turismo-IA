"""Pruebas unitarias y de integración de backend/tools/geo_tool.py y POST /api/geo/route."""

from types import SimpleNamespace

import pytest
import requests

from app import create_app
from tools import geo_tool


def _mock_response(status_code=200, json_data=None):
    return SimpleNamespace(
        status_code=status_code,
        json=lambda: json_data,
    )


@pytest.fixture
def geo_client():
    app = create_app({"TESTING": True})
    return app.test_client()


def test_geocode_place_exitoso(monkeypatch):
    captured = {}

    def fake_get(url, params=None, headers=None, timeout=None):
        captured["url"] = url
        captured["params"] = params
        captured["headers"] = headers
        captured["timeout"] = timeout
        return _mock_response(
            200,
            [
                {
                    "display_name": "Catedral de Sal de Zipaquirá, Zipaquirá, Cundinamarca, Colombia",
                    "lat": "5.0188",
                    "lon": "-74.0094",
                }
            ],
        )

    monkeypatch.setattr(geo_tool.requests, "get", fake_get)
    result = geo_tool.geocode_place("Catedral de Sal de Zipaquirá")

    assert result["status"] == "ok"
    assert result["source"] == "Nominatim (OpenStreetMap)"
    assert result["lat"] == pytest.approx(5.0188)
    assert result["lon"] == pytest.approx(-74.0094)
    assert "User-Agent" in captured["headers"] and captured["headers"]["User-Agent"]
    assert captured["params"]["countrycodes"] == "co"
    assert captured["timeout"] == 8


def test_geocode_place_not_found(monkeypatch):
    monkeypatch.setattr(
        geo_tool.requests,
        "get",
        lambda *args, **kwargs: _mock_response(200, []),
    )

    result = geo_tool.geocode_place("Lugar Inventado XYZ 999")
    assert result["status"] == "not_found"
    assert result["source"] == "Nominatim (OpenStreetMap)"
    assert "No se encontró" in result["error"]


def test_calculate_route_exitoso_ors(monkeypatch):
    captured = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers
        captured["timeout"] = timeout
        return _mock_response(
            200,
            {
                "routes": [
                    {
                        "summary": {
                            "distance": 48520.0,
                            "duration": 3910.0,
                        }
                    }
                ]
            },
        )

    monkeypatch.setenv("ORS_API_KEY", "fake-valid-ors-key-123")
    monkeypatch.setattr(geo_tool.requests, "post", fake_post)

    result = geo_tool.calculate_route(
        origin_coords=(4.6156, -74.0682),
        dest_coords=(5.0188, -74.0094),
        profile="driving-car",
    )

    assert result["status"] == "ok"
    assert result["source"] == "OpenRouteService"
    assert result["distance_km"] == 48.52
    assert result["duration_min"] == 65.2
    assert result["profile"] == "driving-car"
    # Verificar que OpenRouteService recibió [lon, lat]
    assert captured["json"]["coordinates"] == [[-74.0682, 4.6156], [-74.0094, 5.0188]]
    assert captured["timeout"] == 10


def test_fallo_externo_timeout_nominatim(monkeypatch):
    def raise_timeout(*args, **kwargs):
        raise requests.Timeout("Simulated timeout")

    monkeypatch.setattr(geo_tool.requests, "get", raise_timeout)
    result = geo_tool.geocode_place("Museo del Oro")

    assert result["status"] == "external_error"
    assert result["source"] == "Nominatim (OpenStreetMap)"
    assert "timeout" in result["error"].lower()


def test_fallo_externo_ors_503_devuelve_fallback_haversine_en_endpoint(
    geo_client, monkeypatch
):
    def fake_nominatim(url, params=None, headers=None, timeout=None):
        q = params["q"]
        if "Zipaquirá" in q:
            return _mock_response(
                200,
                [{"display_name": "Zipaquirá, Colombia", "lat": "5.0188", "lon": "-74.0094"}],
            )
        return _mock_response(
            200,
            [{"display_name": "Centro Internacional, Bogotá", "lat": "4.6156", "lon": "-74.0682"}],
        )

    monkeypatch.setenv("ORS_API_KEY", "fake-valid-ors-key-123")
    monkeypatch.setattr(geo_tool.requests, "get", fake_nominatim)
    monkeypatch.setattr(
        geo_tool.requests,
        "post",
        lambda *args, **kwargs: _mock_response(503, {"error": "Service Unavailable"}),
    )

    response = geo_client.post(
        "/api/geo/route",
        json={
            "destination": "Catedral de Sal de Zipaquirá",
            "origin": "Centro Internacional, Bogotá",
            "profile": "driving-car",
        },
    )

    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "external_error"
    assert body["destination_info"]["status"] == "ok"
    assert body["origin_info"]["status"] == "ok"
    assert body["route_info"]["status"] == "external_error"
    assert body["route_info"]["source"] == "OpenRouteService"
    assert body["route_info"]["fallback_haversine_km"] > 40.0


def test_endpoint_geo_route_400_sin_destination(geo_client):
    response = geo_client.post("/api/geo/route", json={"origin": "Bogotá"})
    assert response.status_code == 400
    assert "destination" in response.get_json()["error"]
