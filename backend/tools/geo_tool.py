"""Herramienta geográfica real para Turismo IA.

Integra geocodificación con Nominatim (OpenStreetMap) y cálculo de rutas con
OpenRouteService, con manejo robusto de timeouts, claves faltantes y fallos
externos mediante cálculo de respaldo Haversine.
"""

from __future__ import annotations

import math
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
ORS_DIRECTIONS_URL_TEMPLATE = "https://api.heigit.org/openrouteservice/v2/directions/{profile}"

DEFAULT_NOMINATIM_UA = "turismo-ia-uniminuto/1.0"
ORS_PLACEHOLDER_KEYS = {"", "tu_api_key_de_openrouteservice_aqui"}
ALLOWED_PROFILES = {"driving-car", "foot-walking", "cycling-regular"}


def _get_nominatim_user_agent() -> str:
    return (os.getenv("NOMINATIM_USER_AGENT") or DEFAULT_NOMINATIM_UA).strip() or DEFAULT_NOMINATIM_UA


def _get_ors_api_key() -> str:
    return (os.getenv("ORS_API_KEY") or "").strip()


def haversine_km(
    origin_coords: tuple[float, float],
    dest_coords: tuple[float, float],
) -> float:
    """Calcula la distancia geodésica en línea recta (km) entre dos puntos (lat, lon)."""
    lat1, lon1 = map(math.radians, origin_coords)
    lat2, lon2 = map(math.radians, dest_coords)

    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.asin(min(1.0, math.sqrt(a)))
    earth_radius_km = 6371.0
    return round(earth_radius_km * c, 2)


def geocode_place(place_name: str, country_code: str = "co") -> dict:
    """Geocodifica un lugar usando Nominatim (OpenStreetMap)."""
    query = (place_name or "").strip()
    if not query:
        return {
            "status": "not_found",
            "source": "Nominatim (OpenStreetMap)",
            "error": "No se proporcionó un nombre de lugar para buscar.",
        }

    params = {
        "q": query,
        "format": "json",
        "limit": 3,
    }
    if country_code:
        params["countrycodes"] = country_code.strip().lower()

    headers = {
        "User-Agent": _get_nominatim_user_agent(),
        "Accept": "application/json",
    }

    try:
        response = requests.get(
            NOMINATIM_SEARCH_URL,
            params=params,
            headers=headers,
            timeout=8,
        )
    except requests.Timeout:
        return {
            "status": "external_error",
            "source": "Nominatim (OpenStreetMap)",
            "error": "Tiempo de espera agotado al consultar Nominatim (timeout 8s).",
        }
    except requests.RequestException as exc:
        return {
            "status": "external_error",
            "source": "Nominatim (OpenStreetMap)",
            "error": f"Error de red al consultar Nominatim: {exc}",
        }

    if response.status_code != 200:
        return {
            "status": "external_error",
            "source": "Nominatim (OpenStreetMap)",
            "error": f"Nominatim respondió con HTTP {response.status_code}.",
        }

    try:
        results = response.json()
    except ValueError:
        return {
            "status": "external_error",
            "source": "Nominatim (OpenStreetMap)",
            "error": "Nominatim devolvió una respuesta no válida (JSON inválido).",
        }

    if not isinstance(results, list) or len(results) == 0:
        return {
            "status": "not_found",
            "source": "Nominatim (OpenStreetMap)",
            "error": "No se encontró la ubicación solicitada.",
        }

    first = results[0]
    try:
        lat = float(first["lat"])
        lon = float(first["lon"])
    except (KeyError, TypeError, ValueError):
        return {
            "status": "external_error",
            "source": "Nominatim (OpenStreetMap)",
            "error": "Nominatim devolvió coordenadas inválidas.",
        }

    return {
        "status": "ok",
        "source": "Nominatim (OpenStreetMap)",
        "place": query,
        "display_name": first.get("display_name", query),
        "lat": lat,
        "lon": lon,
    }


def calculate_route(
    origin_coords: tuple[float, float],
    dest_coords: tuple[float, float],
    profile: str = "driving-car",
) -> dict:
    """Calcula distancia y duración entre (lat, lon) usando OpenRouteService con respaldo Haversine."""
    safe_profile = profile if profile in ALLOWED_PROFILES else "driving-car"
    fallback_km = haversine_km(origin_coords, dest_coords)

    api_key = _get_ors_api_key()
    if api_key in ORS_PLACEHOLDER_KEYS:
        return {
            "status": "external_error",
            "source": "OpenRouteService",
            "error": "ORS_API_KEY no está configurada o conserva el placeholder en .env.",
            "fallback_haversine_km": fallback_km,
        }

    url = ORS_DIRECTIONS_URL_TEMPLATE.format(profile=safe_profile)
    payload = {
        "coordinates": [
            [float(origin_coords[1]), float(origin_coords[0])],
            [float(dest_coords[1]), float(dest_coords[0])],
        ]
    }
    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=10,
        )
    except requests.Timeout:
        return {
            "status": "external_error",
            "source": "OpenRouteService",
            "error": "Tiempo de espera agotado al consultar OpenRouteService (timeout 10s).",
            "fallback_haversine_km": fallback_km,
        }
    except requests.RequestException as exc:
        return {
            "status": "external_error",
            "source": "OpenRouteService",
            "error": f"Error de red al consultar OpenRouteService: {exc}",
            "fallback_haversine_km": fallback_km,
        }

    if response.status_code != 200:
        return {
            "status": "external_error",
            "source": "OpenRouteService",
            "error": f"OpenRouteService respondió con HTTP {response.status_code}.",
            "fallback_haversine_km": fallback_km,
        }

    try:
        data = response.json()
        if "routes" in data and data["routes"]:
            summary = data["routes"][0]["summary"]
        elif "features" in data and data["features"]:
            summary = data["features"][0]["properties"]["summary"]
        else:
            raise KeyError("summary")

        distance_km = round(float(summary["distance"]) / 1000.0, 2)
        duration_min = round(float(summary["duration"]) / 60.0, 1)
    except (ValueError, KeyError, TypeError, IndexError):
        return {
            "status": "external_error",
            "source": "OpenRouteService",
            "error": "OpenRouteService devolvió un formato de ruta inesperado.",
            "fallback_haversine_km": fallback_km,
        }

    return {
        "status": "ok",
        "source": "OpenRouteService",
        "distance_km": distance_km,
        "duration_min": duration_min,
        "profile": safe_profile,
    }


def get_place_and_route(
    destination: str,
    origin: str | None = None,
    profile: str = "driving-car",
) -> dict:
    """Geocodifica destino (y origen opcional) y calcula ruta si ambos son válidos."""
    sources_used: list[str] = ["Nominatim (OpenStreetMap)"]
    destination_info = geocode_place(destination)

    origin_info = None
    route_info = None

    clean_origin = (origin or "").strip()
    if clean_origin:
        origin_info = geocode_place(clean_origin)

        if destination_info.get("status") == "ok" and origin_info.get("status") == "ok":
            route_info = calculate_route(
                origin_coords=(origin_info["lat"], origin_info["lon"]),
                dest_coords=(destination_info["lat"], destination_info["lon"]),
                profile=profile,
            )
            sources_used.append("OpenRouteService")

    # Determinar estado global
    statuses = [destination_info.get("status")]
    if origin_info is not None:
        statuses.append(origin_info.get("status"))
    if route_info is not None:
        statuses.append(route_info.get("status"))

    if all(st == "ok" for st in statuses):
        overall_status = "ok"
    elif "external_error" in statuses:
        overall_status = "external_error"
    elif "not_found" in statuses:
        overall_status = "not_found"
    else:
        overall_status = "external_error"

    return {
        "status": overall_status,
        "destination_info": destination_info,
        "origin_info": origin_info,
        "route_info": route_info,
        "sources_used": sources_used,
    }
