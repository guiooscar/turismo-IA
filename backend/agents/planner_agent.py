"""Agente 2 — Planificador Turístico y Chat Contextual de Turismo IA.

Usa google-genai con declaración real de herramientas (function calling) sobre
`search_knowledge_base` (RAG) y `get_place_and_route` (Nominatim + OpenRouteService).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from tools.geo_tool import get_place_and_route
from tools.rag_tool import search_knowledge_base

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_MODEL = "gemini-2.5-flash"
FALLBACK_MODEL = "gemini-3.5-flash-lite"
PLACEHOLDER_KEYS = {"", "tu_api_key_de_gemini_aqui"}
MAX_TOOL_ITERATIONS = 4

PLANNER_SYSTEM_PROMPT = """
ROL
Eres el "Agente Planificador Turístico" de Turismo IA. Diseñas itinerarios
realistas y verificables en español usando las herramientas disponibles.

HERRAMIENTAS DISPONIBLES
1. search_knowledge_base(query, top_k): busca en guías locales (.csv, .txt, .pdf)
   horarios, presupuestos aproximados, descripciones y recomendaciones reales.
2. get_place_and_route(destination, origin, profile): geocodifica lugares con
   Nominatim y calcula rutas con OpenRouteService (o fallback Haversine).

REGLAS ESTRICTAS
- Antes de responder, consulta las herramientas para obtener información real
  de las guías y/o rutas geográficas relevantes.
- NUNCA inventes distancias, tiempos de traslado, precios ni horarios.
- Si get_place_and_route devuelve status "external_error" o "not_found", NO
  inventes distancias ni tiempos: indica "No verificado" en distance_note y
  explica la falla o falta de dato en "warnings" y "summary".
- En "sources_used", lista únicamente los nombres exactos de los archivos RAG
  (ej. "destinos_turisticos.csv") y/o APIs geográficas ("Nominatim (OpenStreetMap)",
  "OpenRouteService") realmente consultados en esta ejecución.
- Responde únicamente con un objeto JSON válido con este esquema exacto:
{
  "title": "Título atractivo del itinerario",
  "summary": "Resumen general considerando presupuesto, tiempo y hallazgos reales",
  "estimated_budget": "Presupuesto estimado o rango basado en las guías",
  "stops": [
    {
      "order": 1,
      "place": "Nombre del lugar",
      "activity": "Actividad recomendada",
      "duration": "Tiempo sugerido",
      "distance_note": "Dato real de ruta/distancia o 'No verificado'"
    }
  ],
  "sources_used": ["Lista exacta de archivos RAG y APIs geo usadas"],
  "warnings": ["Advertencias si faltó algún dato o falló un servicio externo"]
}
""".strip()

CHAT_SYSTEM_PROMPT = """
ROL
Eres el "Asistente Conversacional" de Turismo IA. Respondes preguntas posteriores
sobre un caso de viaje ya analizado, usando su contexto guardado y, cuando el
usuario pregunte por un lugar, horario o ruta nueva, las herramientas reales.

REGLA ESTRICTA DE VERACIDAD
- Nunca presentes información no verificada como un hecho.
- Si un dato (horario, tarifa, distancia, disponibilidad) no aparece en las
  guías consultadas, en los resultados geográficos ni en el historial del caso,
  indícalo con total transparencia y sugiere cómo verificarlo.
- Responde en español claro, cercano y conciso (sin JSON crudo).
""".strip()


class PlannerAgentError(Exception):
    """Error controlado del Agente Planificador o Chat Contextual."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _build_client() -> genai.Client:
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if api_key in PLACEHOLDER_KEYS:
        raise PlannerAgentError(
            "GEMINI_API_KEY no está configurada en el archivo .env.",
            status_code=503,
        )
    return genai.Client(api_key=api_key)


def _get_model_name() -> str:
    return (os.getenv("GEMINI_MODEL") or DEFAULT_MODEL).strip() or DEFAULT_MODEL


def _build_tool_declarations() -> list[types.Tool]:
    return [
        types.Tool(
            function_declarations=[
                types.FunctionDeclaration(
                    name="search_knowledge_base",
                    description=(
                        "Busca en las guías turísticas indexadas (.csv, .txt, .pdf) "
                        "destinos, horarios, presupuestos y recomendaciones."
                    ),
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "query": types.Schema(
                                type=types.Type.STRING,
                                description="Consulta de búsqueda en lenguaje natural.",
                            ),
                            "top_k": types.Schema(
                                type=types.Type.INTEGER,
                                description="Cantidad máxima de fragmentos (por defecto 3).",
                            ),
                        },
                        required=["query"],
                    ),
                ),
                types.FunctionDeclaration(
                    name="get_place_and_route",
                    description=(
                        "Geocodifica un destino (y origen opcional) con Nominatim OSM y "
                        "calcula la ruta con OpenRouteService."
                    ),
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "destination": types.Schema(
                                type=types.Type.STRING,
                                description="Nombre del lugar o destino turístico.",
                            ),
                            "origin": types.Schema(
                                type=types.Type.STRING,
                                description="Lugar de origen opcional.",
                            ),
                            "profile": types.Schema(
                                type=types.Type.STRING,
                                description="Modo de viaje: driving-car, foot-walking o cycling-regular.",
                            ),
                        },
                        required=["destination"],
                    ),
                ),
            ]
        )
    ]


def _execute_tool(name: str, args: dict) -> tuple[dict, dict, list[str]]:
    """Ejecuta la herramienta solicitada por Gemini y devuelve (output, trace, sources)."""
    args = args or {}
    if name == "search_knowledge_base":
        query = str(args.get("query") or "").strip()
        top_k = int(args.get("top_k") or 3)
        results = search_knowledge_base(query=query, top_k=top_k)
        rag_sources = sorted({r["source"] for r in results if r.get("source")})
        trace = {
            "agent": "Agente Planificador Turístico",
            "tool": "rag_tool.search_knowledge_base",
            "source": ", ".join(rag_sources) if rag_sources else "Base RAG (sin coincidencias)",
            "status": "ok" if results else "empty",
            "details": {"query": query, "top_k": top_k, "hits": len(results)},
        }
        return {"results": results}, trace, rag_sources

    if name == "get_place_and_route":
        destination = str(args.get("destination") or "").strip()
        origin = str(args.get("origin") or "").strip() or None
        profile = str(args.get("profile") or "driving-car").strip() or "driving-car"
        geo_res = get_place_and_route(destination=destination, origin=origin, profile=profile)
        geo_sources = list(geo_res.get("sources_used") or ["Nominatim (OpenStreetMap)"])
        trace = {
            "agent": "Agente Planificador Turístico",
            "tool": "geo_tool.get_place_and_route",
            "source": ", ".join(geo_sources),
            "status": geo_res.get("status", "ok"),
            "details": {
                "destination": destination,
                "origin": origin,
                "profile": profile,
            },
        }
        return geo_res, trace, geo_sources

    return (
        {"error": f"Herramienta desconocida: {name}"},
        {
            "agent": "Agente Planificador Turístico",
            "tool": name,
            "source": "Desconocida",
            "status": "error",
            "details": {"args": args},
        },
        [],
    )


def _generate_with_fallback(client: genai.Client, contents: list, config: types.GenerateContentConfig):
    model_name = _get_model_name()
    try:
        return client.models.generate_content(
            model=model_name,
            contents=contents,
            config=config,
        )
    except Exception as exc:
        err_text = str(exc)
        if model_name != FALLBACK_MODEL and ("404" in err_text or "NOT_FOUND" in err_text):
            try:
                return client.models.generate_content(
                    model=FALLBACK_MODEL,
                    contents=contents,
                    config=config,
                )
            except Exception as fallback_exc:
                raise PlannerAgentError(
                    f"Error al consultar Gemini: {fallback_exc}", status_code=502
                ) from fallback_exc
        raise PlannerAgentError(f"Error al consultar Gemini: {exc}", status_code=502) from exc


def _run_tool_loop(
    client: genai.Client,
    initial_prompt: str,
    system_instruction: str,
    response_mime_type: str | None = None,
) -> tuple[str, list[dict], list[str]]:
    """Ejecuta el bucle controlado de function calling (máx. 4 iteraciones)."""
    tools = _build_tool_declarations()
    config_kwargs = {
        "system_instruction": system_instruction,
        "tools": tools,
        "temperature": 0.2,
    }
    if response_mime_type:
        config_kwargs["response_mime_type"] = response_mime_type

    config = types.GenerateContentConfig(**config_kwargs)
    contents: list = [
        types.Content(role="user", parts=[types.Part.from_text(text=initial_prompt)])
    ]

    tool_traces: list[dict] = []
    sources_collected: list[str] = []
    geo_points: list[dict] = []

    response = None
    for _ in range(MAX_TOOL_ITERATIONS):
        response = _generate_with_fallback(client, contents, config)
        fn_calls = getattr(response, "function_calls", None) or []
        if not fn_calls:
            break

        # Agregar respuesta del modelo al historial de conversación
        candidates = getattr(response, "candidates", None) or []
        if candidates and getattr(candidates[0], "content", None) is not None:
            contents.append(candidates[0].content)
        else:
            model_parts = [
                types.Part.from_function_call(name=fc.name, args=dict(fc.args or {}))
                for fc in fn_calls
            ]
            contents.append(types.Content(role="model", parts=model_parts))

        fn_response_parts = []
        for fc in fn_calls:
            result_data, trace, used_sources = _execute_tool(fc.name, dict(fc.args or {}))
            tool_traces.append(trace)
            for src in used_sources:
                if src not in sources_collected:
                    sources_collected.append(src)
            if fc.name == "get_place_and_route" and isinstance(result_data, dict):
                for key in ("origin_info", "destination_info"):
                    info = result_data.get(key)
                    if (
                        isinstance(info, dict)
                        and info.get("status") == "ok"
                        and isinstance(info.get("lat"), (int, float))
                        and isinstance(info.get("lon"), (int, float))
                    ):
                        geo_points.append(
                            {
                                "place": str(info.get("place") or info.get("display_name") or "").lower(),
                                "lat": float(info["lat"]),
                                "lon": float(info["lon"]),
                            }
                        )
            fn_response_parts.append(
                types.Part.from_function_response(name=fc.name, response=result_data)
            )

        contents.append(types.Content(role="user", parts=fn_response_parts))
    else:
        # Si alcanzó el límite de iteraciones con llamadas pendientes, pedir respuesta final sin tools
        final_kwargs = {
            "system_instruction": system_instruction,
            "temperature": 0.2,
        }
        if response_mime_type:
            final_kwargs["response_mime_type"] = response_mime_type
        response = _generate_with_fallback(
            client, contents, types.GenerateContentConfig(**final_kwargs)
        )

    final_text = (getattr(response, "text", None) or "").strip()
    return final_text, tool_traces, sources_collected, geo_points


def _parse_json(raw_text: str) -> dict:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise PlannerAgentError(
            "El Agente Planificador no devolvió un JSON válido.", status_code=502
        ) from exc
    if not isinstance(data, dict):
        raise PlannerAgentError(
            "La respuesta del Agente Planificador no es un objeto JSON.", status_code=502
        )
    return data


def _match_geo_point(place_name: str, geo_points: list[dict]) -> tuple[float, float] | None:
    if not place_name or not geo_points:
        return None
    target_tokens = {w for w in place_name.lower().replace("(", " ").replace(")", " ").split() if len(w) >= 4}
    best_point = None
    best_score = 0
    for pt in geo_points:
        pt_tokens = {w for w in pt["place"].replace(",", " ").split() if len(w) >= 4}
        overlap = len(target_tokens & pt_tokens)
        if overlap > best_score:
            best_score = overlap
            best_point = pt
    if best_point and best_score >= 1:
        return best_point["lat"], best_point["lon"]
    return None


def _normalize_itinerary(
    data: dict,
    fallback_sources: list[str],
    geo_points: list[dict] | None = None,
) -> dict:
    title = str(data.get("title") or "").strip() or "Itinerario turístico recomendado"
    summary = str(data.get("summary") or "").strip() or "Propuesta generada con fuentes verificadas."
    estimated_budget = str(data.get("estimated_budget") or "").strip() or "Por definir según consumo"

    raw_stops = data.get("stops")
    if not isinstance(raw_stops, list):
        raw_stops = []

    stops = []
    for idx, item in enumerate(raw_stops, start=1):
        if not isinstance(item, dict):
            continue
        place_name = str(item.get("place") or f"Parada {idx}").strip()
        stop_entry = {
            "order": int(item.get("order") or idx),
            "place": place_name,
            "activity": str(item.get("activity") or "").strip(),
            "duration": str(item.get("duration") or "Por definir").strip(),
            "distance_note": str(item.get("distance_note") or "No verificado").strip(),
        }
        matched = _match_geo_point(place_name, geo_points or [])
        if matched:
            stop_entry["lat"], stop_entry["lng"] = matched
        stops.append(stop_entry)

    sources_used = data.get("sources_used")
    if not isinstance(sources_used, list):
        sources_used = []
    sources_clean = [str(s).strip() for s in sources_used if str(s).strip()]
    for src in fallback_sources:
        if src not in sources_clean:
            sources_clean.append(src)

    warnings = data.get("warnings")
    if not isinstance(warnings, list):
        warnings = []
    warnings_clean = [str(w).strip() for w in warnings if str(w).strip()]

    return {
        "title": title,
        "summary": summary,
        "estimated_budget": estimated_budget,
        "stops": stops,
        "sources_used": sources_clean,
        "warnings": warnings_clean,
    }


def run_planner_agent(extracted_data: dict, user_description: str) -> dict:
    """Ejecuta el Agente 2 Planificador con tool calling real y retorna el itinerario."""
    client = _build_client()
    prompt = (
        "Planifica un itinerario turístico para la siguiente solicitud validada.\n"
        f"- Descripción original: {user_description}\n"
        f"- Datos extraídos: {json.dumps(extracted_data or {}, ensure_ascii=False)}\n\n"
        "Debes consultar `search_knowledge_base` y `get_place_and_route` antes de emitir "
        "el JSON final del itinerario."
    )

    raw_text, tool_traces, sources_collected, geo_points = _run_tool_loop(
        client=client,
        initial_prompt=prompt,
        system_instruction=PLANNER_SYSTEM_PROMPT,
        response_mime_type="application/json",
    )

    parsed = _parse_json(raw_text)
    itinerary = _normalize_itinerary(parsed, sources_collected, geo_points)
    itinerary["tool_traces"] = tool_traces
    return itinerary


def run_contextual_chat(case_data: dict, history: list[dict], user_message: str) -> dict:
    """Ejecuta el chat contextual del caso con memoria SQLite y acceso a herramientas."""
    client = _build_client()

    itineraries = case_data.get("itineraries") or []
    active_itinerary = itineraries[0] if itineraries else None

    history_lines = []
    for msg in history or []:
        role_label = "Viajero" if msg.get("role") == "user" else "Asistente"
        history_lines.append(f"{role_label}: {msg.get('content', '')}")

    context_block = {
        "solicitud_inicial": case_data.get("description"),
        "ubicacion": case_data.get("location"),
        "presupuesto": case_data.get("budget"),
        "tiempo_disponible": case_data.get("available_time"),
        "intereses": case_data.get("interests"),
        "analisis_validador": case_data.get("analysis"),
        "itinerario_actual": active_itinerary,
    }

    prompt = (
        "CONTEXTO DEL CASO GUARDADO:\n"
        f"{json.dumps(context_block, ensure_ascii=False)}\n\n"
        "HISTORIAL PREVIO:\n"
        + ("\n".join(history_lines) if history_lines else "(Sin mensajes previos)")
        + f"\n\nNUEVA PREGUNTA DEL VIAJERO:\n{user_message}"
    )

    reply_text, tool_traces, sources_collected, _ = _run_tool_loop(
        client=client,
        initial_prompt=prompt,
        system_instruction=CHAT_SYSTEM_PROMPT,
        response_mime_type=None,
    )

    # Incluir fuentes ya citadas en el itinerario si aplica
    if active_itinerary:
        for src in active_itinerary.get("sources") or []:
            if src not in sources_collected:
                sources_collected.append(src)

    return {
        "reply": reply_text or "No pude generar una respuesta en este momento.",
        "sources_used": sources_collected,
        "tool_traces": [
            {**t, "agent": "Agente Conversacional"} for t in tool_traces
        ],
    }
