"""Capa de persistencia SQLite para Turismo IA.

Gestiona las 5 tablas principales: cases, documents, messages, itineraries y
execution_logs, leyendo DATABASE_PATH desde .env (por defecto backend/data/turismo.db).
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_DATABASE_PATH = "backend/data/turismo.db"


def resolve_database_path(db_path: str | Path | None = None) -> Path:
    """Resuelve la ruta de la base de datos SQLite y asegura su carpeta padre."""
    raw = str(db_path) if db_path is not None else (
        (os.getenv("DATABASE_PATH") or DEFAULT_DATABASE_PATH).strip() or DEFAULT_DATABASE_PATH
    )
    path = Path(raw)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Abre una conexión SQLite con Row factory y claves foráneas activadas."""
    resolved = resolve_database_path(db_path)
    conn = sqlite3.connect(str(resolved))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str | Path | None = None) -> Path:
    """Crea las 5 tablas requeridas en SQLite si aún no existen."""
    resolved = resolve_database_path(db_path)
    with get_connection(resolved) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT NOT NULL,
                location TEXT,
                budget TEXT,
                available_time TEXT,
                interests TEXT,
                image_path TEXT,
                validation_status TEXT NOT NULL,
                analysis_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'analizado',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL UNIQUE,
                file_type TEXT NOT NULL,
                origin TEXT NOT NULL,
                chunk_count INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id INTEGER NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                sources_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS itineraries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                summary TEXT,
                stops_json TEXT NOT NULL,
                estimated_budget TEXT,
                sources_json TEXT,
                confirmed INTEGER NOT NULL DEFAULT 0,
                confirmed_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS execution_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id INTEGER,
                agent_name TEXT NOT NULL,
                tool_name TEXT NOT NULL,
                source_used TEXT,
                status TEXT NOT NULL,
                details_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
            );
            """
        )
        conn.commit()
    return resolved


def _loads_json(raw: str | None, fallback):
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return fallback


def _row_to_case_summary(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "description": row["description"],
        "location": row["location"],
        "budget": row["budget"],
        "available_time": row["available_time"],
        "interests": row["interests"],
        "image_path": row["image_path"],
        "validation_status": row["validation_status"],
        "analysis": _loads_json(row["analysis_json"], {}),
        "status": row["status"],
        "created_at": row["created_at"],
    }


def _row_to_message(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "case_id": row["case_id"],
        "role": row["role"],
        "content": row["content"],
        "sources": _loads_json(row["sources_json"], []),
        "created_at": row["created_at"],
    }


def _row_to_itinerary(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "case_id": row["case_id"],
        "title": row["title"],
        "summary": row["summary"],
        "stops": _loads_json(row["stops_json"], []),
        "estimated_budget": row["estimated_budget"],
        "sources": _loads_json(row["sources_json"], []),
        "confirmed": bool(row["confirmed"]),
        "confirmed_at": row["confirmed_at"],
        "created_at": row["created_at"],
    }


def _row_to_log(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "case_id": row["case_id"],
        "agent_name": row["agent_name"],
        "tool_name": row["tool_name"],
        "source_used": row["source_used"],
        "status": row["status"],
        "details": _loads_json(row["details_json"], None),
        "created_at": row["created_at"],
    }


def create_case(
    description: str,
    validation_status: str,
    analysis: dict,
    location: str | None = None,
    budget: str | None = None,
    available_time: str | None = None,
    interests: str | None = None,
    image_path: str | None = None,
    status: str | None = None,
    db_path: str | Path | None = None,
) -> int:
    """Inserta un caso analizado y retorna su ID."""
    resolved_status = status or (
        "analizado" if validation_status == "valido" else "pendiente_aclaracion"
    )
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO cases (
                description, location, budget, available_time, interests,
                image_path, validation_status, analysis_json, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                description,
                location,
                budget,
                available_time,
                interests,
                image_path,
                validation_status,
                json.dumps(analysis, ensure_ascii=False),
                resolved_status,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def get_case(case_id: int, db_path: str | Path | None = None) -> dict | None:
    """Obtiene un caso completo con sus mensajes, itinerarios y logs de ejecución."""
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
        if row is None:
            return None

        case_dict = _row_to_case_summary(row)

        msg_rows = conn.execute(
            "SELECT * FROM messages WHERE case_id = ? ORDER BY id ASC", (case_id,)
        ).fetchall()
        itin_rows = conn.execute(
            "SELECT * FROM itineraries WHERE case_id = ? ORDER BY id DESC", (case_id,)
        ).fetchall()
        log_rows = conn.execute(
            "SELECT * FROM execution_logs WHERE case_id = ? ORDER BY id ASC", (case_id,)
        ).fetchall()

        case_dict["messages"] = [_row_to_message(r) for r in msg_rows]
        case_dict["itineraries"] = [_row_to_itinerary(r) for r in itin_rows]
        case_dict["execution_logs"] = [_row_to_log(r) for r in log_rows]
        return case_dict


def update_case_status(
    case_id: int,
    status: str,
    db_path: str | Path | None = None,
) -> None:
    """Actualiza el estado operativo de un caso en SQLite."""
    with get_connection(db_path) as conn:
        conn.execute("UPDATE cases SET status = ? WHERE id = ?", (status, case_id))
        conn.commit()


def list_cases(db_path: str | Path | None = None) -> list[dict]:
    """Lista todos los casos ordenados del más reciente al más antiguo."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM cases ORDER BY id DESC"
        ).fetchall()
        cases: list[dict] = []
        for row in rows:
            case_dict = _row_to_case_summary(row)
            itin_row = conn.execute(
                "SELECT * FROM itineraries WHERE case_id = ? ORDER BY id DESC LIMIT 1",
                (row["id"],),
            ).fetchone()
            case_dict["latest_itinerary"] = (
                _row_to_itinerary(itin_row) if itin_row is not None else None
            )
            cases.append(case_dict)
        return cases


def add_message(
    case_id: int,
    role: str,
    content: str,
    sources: list | None = None,
    db_path: str | Path | None = None,
) -> int:
    """Agrega un mensaje al historial de un caso."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO messages (case_id, role, content, sources_json)
            VALUES (?, ?, ?, ?)
            """,
            (
                case_id,
                role,
                content,
                json.dumps(sources or [], ensure_ascii=False),
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def add_execution_log(
    case_id: int | None,
    agent_name: str,
    tool_name: str,
    source_used: str,
    status: str,
    details: dict | list | str | None = None,
    db_path: str | Path | None = None,
) -> int:
    """Registra una entrada de trazabilidad en execution_logs."""
    details_raw = (
        json.dumps(details, ensure_ascii=False) if details is not None else None
    )
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO execution_logs (
                case_id, agent_name, tool_name, source_used, status, details_json
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (case_id, agent_name, tool_name, source_used, status, details_raw),
        )
        conn.commit()
        return int(cursor.lastrowid)


def get_case_logs(case_id: int, db_path: str | Path | None = None) -> list[dict]:
    """Devuelve todos los logs de trazabilidad asociados a un caso."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM execution_logs WHERE case_id = ? ORDER BY id ASC",
            (case_id,),
        ).fetchall()
        return [_row_to_log(r) for r in rows]


def register_document(
    filename: str,
    file_type: str,
    origin: str,
    chunk_count: int,
    db_path: str | Path | None = None,
) -> int:
    """Registra o actualiza un documento en la tabla documents evitando duplicados."""
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM documents WHERE filename = ?", (filename,)
        ).fetchone()
        if existing is not None:
            conn.execute(
                """
                UPDATE documents
                SET file_type = ?, origin = ?, chunk_count = ?, created_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (file_type, origin, int(chunk_count), existing["id"]),
            )
            conn.commit()
            return int(existing["id"])

        cursor = conn.execute(
            """
            INSERT INTO documents (filename, file_type, origin, chunk_count)
            VALUES (?, ?, ?, ?)
            """,
            (filename, file_type, origin, int(chunk_count)),
        )
        conn.commit()
        return int(cursor.lastrowid)
