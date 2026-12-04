"""Orquestador condicional multiagente de Turismo IA.

Coordina el flujo entre:
- Agente 1 (Validador Multimodal)
- Decisión de ramificación (detener si != valido | planificar si == valido)
- Agente 2 (Planificador Turístico con RAG + Geo)
- Herramienta interna de propuesta en SQLite (confirmed=0)
- Chat contextual con memoria persistente en SQLite
"""

from __future__ import annotations

from pathlib import Path

from agents.planner_agent import run_contextual_chat, run_planner_agent
from agents.validator_agent import run_validator_agent
from db import (
    add_execution_log,
    add_message,
    create_case,
    get_case,
    update_case_status,
)
from tools.storage_tool import propose_itinerary


def process_tourism_case(
    description: str,
    location: str | None = None,
    budget: str | None = None,
    available_time: str | None = None,
    interests: str | None = None,
    image_bytes: bytes | None = None,
    image_mime_type: str | None = None,
    image_saved: str | None = None,
    db_path: str | Path | None = None,
) -> dict:
    """Ejecuta el flujo completo de validación, ramificación y planificación."""
    analysis = run_validator_agent(
        description=description,
        location=location,
        budget=budget,
        available_time=available_time,
        interests=interests,
        image_bytes=image_bytes,
        image_mime_type=image_mime_type,
    )

    validation_status = analysis["validation_status"]
    case_id = create_case(
        description=description,
        validation_status=validation_status,
        analysis=analysis,
        location=location,
        budget=budget,
        available_time=available_time,
        interests=interests,
        image_path=image_saved,
        db_path=db_path,
    )

    validator_source = (
        "Entrada del usuario (texto + imagen)"
        if image_bytes
        else "Entrada del usuario (texto)"
    )
    validator_trace = {
        "agent": "Agente Validador Multimodal",
        "tool": "Gemini 2.5 Flash (Visión + JSON)",
        "source": validator_source,
        "status": "ok",
    }
    add_execution_log(
        case_id=case_id,
        agent_name=validator_trace["agent"],
        tool_name=validator_trace["tool"],
        source_used=validator_trace["source"],
        status=validator_trace["status"],
        details={
            "validation_status": validation_status,
            "image_saved": image_saved,
        },
        db_path=db_path,
    )

    trace_list = [validator_trace]

    # Decisión condicional explícita
    if validation_status != "valido":
        update_case_status(case_id, "pendiente_aclaracion", db_path=db_path)
        branch_trace = {
            "agent": "Orquestador",
            "tool": "orchestrator.branch_stop",
            "source": f"Estado de validación: {validation_status}",
            "status": "ok",
        }
        add_execution_log(
            case_id=case_id,
            agent_name=branch_trace["agent"],
            tool_name=branch_trace["tool"],
            source_used=branch_trace["source"],
            status="ok",
            details={
                "decision": "detener_flujo",
                "reason": "Solicitud no válida para planificar; se solicitan aclaraciones.",
            },
            db_path=db_path,
        )
        trace_list.append(branch_trace)

        return {
            "case_id": case_id,
            "status": "pendiente_aclaracion",
            "image_saved": image_saved,
            "analysis": analysis,
            "itinerary": None,
            "trace": trace_list,
        }

    # Rama válida: invocar Agente 2 Planificador con herramientas reales
    planner_result = run_planner_agent(
        extracted_data=analysis.get("extracted_data") or {},
        user_description=description,
    )

    for tool_trace in planner_result.get("tool_traces") or []:
        add_execution_log(
            case_id=case_id,
            agent_name=tool_trace["agent"],
            tool_name=tool_trace["tool"],
            source_used=tool_trace["source"],
            status=tool_trace["status"],
            details=tool_trace.get("details"),
            db_path=db_path,
        )
        trace_list.append(
            {
                "agent": tool_trace["agent"],
                "tool": tool_trace["tool"],
                "source": tool_trace["source"],
                "status": tool_trace["status"],
            }
        )

    proposed = propose_itinerary(
        case_id=case_id,
        title=planner_result["title"],
        summary=planner_result["summary"],
        stops=planner_result["stops"],
        estimated_budget=planner_result["estimated_budget"],
        sources=planner_result["sources_used"],
        db_path=db_path,
    )

    update_case_status(case_id, "planificado", db_path=db_path)

    propose_trace = {
        "agent": "Agente Planificador Turístico",
        "tool": "storage_tool.propose_itinerary",
        "source": "SQLite (itineraries)",
        "status": "pending_confirmation",
    }
    add_execution_log(
        case_id=case_id,
        agent_name=propose_trace["agent"],
        tool_name=propose_trace["tool"],
        source_used=propose_trace["source"],
        status=propose_trace["status"],
        details={
            "itinerary_id": proposed["itinerary_id"],
            "confirmed": False,
        },
        db_path=db_path,
    )
    trace_list.append(propose_trace)

    itinerary_payload = {
        "itinerary_id": proposed["itinerary_id"],
        "confirmed": False,
        "title": planner_result["title"],
        "summary": planner_result["summary"],
        "estimated_budget": planner_result["estimated_budget"],
        "stops": planner_result["stops"],
        "sources_used": planner_result["sources_used"],
        "warnings": planner_result.get("warnings") or [],
    }

    return {
        "case_id": case_id,
        "status": "planificado",
        "image_saved": image_saved,
        "analysis": analysis,
        "itinerary": itinerary_payload,
        "trace": trace_list,
    }


def process_chat_turn(
    case_id: int,
    user_message: str,
    db_path: str | Path | None = None,
) -> dict:
    """Procesa un turno del chat contextual manteniendo memoria en SQLite."""
    case_data = get_case(case_id, db_path=db_path)
    if case_data is None:
        raise ValueError(f"El caso {case_id} no existe.")

    history_before = list(case_data.get("messages") or [])
    add_message(case_id=case_id, role="user", content=user_message, db_path=db_path)

    chat_result = run_contextual_chat(
        case_data=case_data,
        history=history_before,
        user_message=user_message,
    )

    trace_list: list[dict] = []
    for tool_trace in chat_result.get("tool_traces") or []:
        add_execution_log(
            case_id=case_id,
            agent_name=tool_trace["agent"],
            tool_name=tool_trace["tool"],
            source_used=tool_trace["source"],
            status=tool_trace["status"],
            details=tool_trace.get("details"),
            db_path=db_path,
        )
        trace_list.append(
            {
                "agent": tool_trace["agent"],
                "tool": tool_trace["tool"],
                "source": tool_trace["source"],
                "status": tool_trace["status"],
            }
        )

    add_execution_log(
        case_id=case_id,
        agent_name="Agente Conversacional",
        tool_name="planner_agent.run_contextual_chat",
        source_used=", ".join(chat_result["sources_used"]) or "Historial del caso",
        status="ok",
        details={"message_preview": user_message[:80]},
        db_path=db_path,
    )
    trace_list.append(
        {
            "agent": "Agente Conversacional",
            "tool": "planner_agent.run_contextual_chat",
            "source": ", ".join(chat_result["sources_used"]) or "Historial del caso",
            "status": "ok",
        }
    )

    add_message(
        case_id=case_id,
        role="assistant",
        content=chat_result["reply"],
        sources=chat_result["sources_used"],
        db_path=db_path,
    )

    updated_case = get_case(case_id, db_path=db_path)
    return {
        "case_id": case_id,
        "reply": chat_result["reply"],
        "sources_used": chat_result["sources_used"],
        "messages": updated_case["messages"] if updated_case else [],
        "trace": trace_list,
    }
