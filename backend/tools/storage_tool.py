"""Herramienta interna verificable de almacenamiento de itinerarios (Fase 4).

Implementa el flujo obligatorio en dos pasos:
1. `propose_itinerary`: registra el itinerario con confirmed = 0.
2. `confirm_and_save_itinerary`: confirma explícitamente (confirmed = 1) y
   registra la trazabilidad en execution_logs.
"""

from __future__ import annotations

import json
from pathlib import Path

from db import add_execution_log, get_connection


def propose_itinerary(
    case_id: int,
    title: str,
    summary: str,
    stops: list,
    estimated_budget: str,
    sources: list,
    db_path: str | Path | None = None,
) -> dict:
    """Guarda una propuesta de itinerario pendiente de confirmación (confirmed = 0)."""
    with get_connection(db_path) as conn:
        case_row = conn.execute(
            "SELECT id FROM cases WHERE id = ?", (case_id,)
        ).fetchone()
        if case_row is None:
            raise ValueError(f"El caso {case_id} no existe en la base de datos.")

        cursor = conn.execute(
            """
            INSERT INTO itineraries (
                case_id, title, summary, stops_json, estimated_budget, sources_json, confirmed
            )
            VALUES (?, ?, ?, ?, ?, ?, 0)
            """,
            (
                case_id,
                title,
                summary,
                json.dumps(stops or [], ensure_ascii=False),
                estimated_budget,
                json.dumps(sources or [], ensure_ascii=False),
            ),
        )
        conn.commit()
        itinerary_id = int(cursor.lastrowid)

    return {
        "status": "pending_confirmation",
        "itinerary_id": itinerary_id,
        "confirmed": False,
    }


def confirm_and_save_itinerary(
    itinerary_id: int,
    case_id: int,
    db_path: str | Path | None = None,
) -> dict:
    """Confirma un itinerario en SQLite (confirmed = 1) y registra su log verificable."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM itineraries WHERE id = ? AND case_id = ?",
            (itinerary_id, case_id),
        ).fetchone()
        if row is None:
            raise ValueError(
                f"No se encontró el itinerario {itinerary_id} asociado al caso {case_id}."
            )

        conn.execute(
            """
            UPDATE itineraries
            SET confirmed = 1, confirmed_at = CURRENT_TIMESTAMP
            WHERE id = ? AND case_id = ?
            """,
            (itinerary_id, case_id),
        )
        conn.execute(
            "UPDATE cases SET status = 'planificado' WHERE id = ?",
            (case_id,),
        )
        conn.commit()

        updated = conn.execute(
            "SELECT * FROM itineraries WHERE id = ?", (itinerary_id,)
        ).fetchone()

    itinerary_record = {
        "id": updated["id"],
        "case_id": updated["case_id"],
        "title": updated["title"],
        "summary": updated["summary"],
        "stops": json.loads(updated["stops_json"] or "[]"),
        "estimated_budget": updated["estimated_budget"],
        "sources": json.loads(updated["sources_json"] or "[]"),
        "confirmed": bool(updated["confirmed"]),
        "confirmed_at": updated["confirmed_at"],
        "created_at": updated["created_at"],
    }

    log_id = add_execution_log(
        case_id=case_id,
        agent_name="Agente de Persistencia",
        tool_name="storage_tool.confirm_and_save_itinerary",
        source_used="SQLite (itineraries)",
        status="ok",
        details={
            "itinerary_id": itinerary_id,
            "confirmed": True,
            "confirmed_at": itinerary_record["confirmed_at"],
        },
        db_path=db_path,
    )

    return {
        "status": "confirmed",
        "confirmed": True,
        "itinerary_id": itinerary_id,
        "confirmed_at": itinerary_record["confirmed_at"],
        "log_id": log_id,
        "itinerary": itinerary_record,
    }
