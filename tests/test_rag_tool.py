"""Pruebas unitarias e integración del motor RAG documental (Paso 4)."""

import io
from pathlib import Path

import pytest

from app import BASE_DIR, create_app
from tools import rag_tool
from tools.rag_tool import RAGIndex, extract_text_from_pdf, search_knowledge_base


def _build_minimal_pdf_bytes(text: str) -> bytes:
    """Construye un PDF válido de una página con texto legible para pypdf."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
            + stream
            + b"\nendstream\nendobj\n"
        ),
    ]

    header = b"%PDF-1.4\n"
    offsets = []
    body = bytearray()
    cursor = len(header)
    for obj in objects:
        offsets.append(cursor)
        body.extend(obj)
        cursor += len(obj)

    xref_pos = cursor
    xref = [f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1")]
    for off in offsets:
        xref.append(f"{off:010d} 00000 n \n".encode("latin-1"))
    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    ).encode("latin-1")
    return header + bytes(body) + b"".join(xref) + trailer


@pytest.fixture
def rag_client(tmp_path, monkeypatch):
    """Cliente Flask con RAGIndex real cargando data/ del proyecto y uploads aislado."""
    user_docs_dir = tmp_path / "uploads" / "docs"
    user_docs_dir.mkdir(parents=True, exist_ok=True)
    index = RAGIndex(data_dir=BASE_DIR / "data", user_docs_dir=user_docs_dir)
    monkeypatch.setattr(rag_tool, "_default_index", index)

    app = create_app(
        {
            "TESTING": True,
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "USER_DOCS_DIR": str(user_docs_dir),
            "RAG_INDEX": index,
        }
    )
    return app.test_client(), user_docs_dir


def test_indexacion_automatica_archivos_data(rag_client):
    client, _ = rag_client
    resp = client.get("/api/documents")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"

    docs_by_name = {d["filename"]: d for d in body["documents"]}
    assert "destinos_turisticos.csv" in docs_by_name
    assert "guia_experiencias.txt" in docs_by_name
    assert docs_by_name["destinos_turisticos.csv"]["origin"] == "precargado"
    assert docs_by_name["destinos_turisticos.csv"]["file_type"] == "csv"
    assert docs_by_name["destinos_turisticos.csv"]["chunk_count"] >= 1
    assert docs_by_name["guia_experiencias.txt"]["origin"] == "precargado"
    assert docs_by_name["guia_experiencias.txt"]["file_type"] == "txt"
    assert docs_by_name["guia_experiencias.txt"]["chunk_count"] >= 1


def test_extraccion_unitaria_pdf(tmp_path):
    pdf_path = tmp_path / "folleto_salento.pdf"
    pdf_path.write_bytes(
        _build_minimal_pdf_bytes("Valle de Cocora y palma de cera en Salento Quindio")
    )

    extracted = extract_text_from_pdf(pdf_path)
    assert "Valle de Cocora" in extracted
    assert "Salento Quindio" in extracted


def test_subida_e_indexacion_txt_y_csv_y_busqueda_rag(rag_client):
    client, user_docs_dir = rag_client

    # Subir .txt propio
    txt_content = (
        "Festival de Luces de Villa de Leyva en diciembre con hospedaje boutique "
        "y caminata nocturna por la plaza empedrada."
    ).encode("utf-8")
    resp_txt = client.post(
        "/api/documents",
        data={"file": (io.BytesIO(txt_content), "villa_leyva_notas.txt")},
        content_type="multipart/form-data",
    )
    assert resp_txt.status_code == 201
    doc_txt = resp_txt.get_json()["document"]
    assert doc_txt["filename"] == "villa_leyva_notas.txt"
    assert doc_txt["file_type"] == "txt"
    assert doc_txt["origin"] == "usuario"
    assert doc_txt["chunk_count"] >= 1
    assert (user_docs_dir / "villa_leyva_notas.txt").exists()

    # Subir .csv propio
    csv_content = (
        "lugar,ciudad,precio_cop,nota\n"
        "Parque Arvi,Medellin,22000,Reserva ecologica accesible en metrocable\n"
    ).encode("utf-8")
    resp_csv = client.post(
        "/api/documents",
        data={"file": (io.BytesIO(csv_content), "rutas_antioquia.csv")},
        content_type="multipart/form-data",
    )
    assert resp_csv.status_code == 201
    doc_csv = resp_csv.get_json()["document"]
    assert doc_csv["filename"] == "rutas_antioquia.csv"
    assert doc_csv["file_type"] == "csv"
    assert doc_csv["origin"] == "usuario"
    assert (user_docs_dir / "rutas_antioquia.csv").exists()

    # Consultar RAG por el texto del archivo precargado y por el subido por el usuario
    resp_search = client.post(
        "/api/rag/search",
        json={"query": "Festival de Luces Villa de Leyva plaza empedrada", "top_k": 3},
    )
    assert resp_search.status_code == 200
    results = resp_search.get_json()["results"]
    assert len(results) >= 1
    assert results[0]["source"] == "villa_leyva_notas.txt"
    assert results[0]["score"] > 0.05
    assert "chunk_id" in results[0]
    assert "content" in results[0]

    # Verificar también recuperación directa con search_knowledge_base sobre data/
    seed_results = search_knowledge_base("Catedral de Sal Zipaquira", top_k=2)
    assert len(seed_results) >= 1
    assert seed_results[0]["source"] in {
        "destinos_turisticos.csv",
        "guia_experiencias.txt",
    }

    # Consulta sin coincidencias reales debe devolver lista vacía sin inventar resultados
    empty_resp = client.post(
        "/api/rag/search",
        json={"query": "xyznonexistenttoken999", "top_k": 3},
    )
    assert empty_resp.status_code == 200
    assert empty_resp.get_json()["results"] == []


def test_rechaza_extension_no_permitida_400(rag_client, tmp_path):
    client, user_docs_dir = rag_client
    resp = client.post(
        "/api/documents",
        data={"file": (io.BytesIO(b"MZ_binary_fake"), "malicioso.exe")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 400
    assert "no permitida" in resp.get_json()["error"].lower()
    assert not (user_docs_dir / "malicioso.exe").exists()
