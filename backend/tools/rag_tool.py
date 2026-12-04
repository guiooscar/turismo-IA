"""Herramienta RAG documental para Turismo IA.

Extrae texto de archivos .txt, .csv y .pdf, fragmenta el contenido con
solapamiento y construye un índice TF-IDF + similitud coseno en memoria
con identificación explícita de la fuente (`source`).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_USER_DOCS_DIR = PROJECT_ROOT / "uploads" / "docs"

ALLOWED_DOC_EXTENSIONS = {"pdf", "txt", "csv"}
DEFAULT_CHUNK_SIZE = 500
DEFAULT_CHUNK_OVERLAP = 80
MIN_RELEVANCE_SCORE = 0.05


@dataclass(frozen=True)
class DocumentChunk:
    source: str
    chunk_id: int
    file_type: str
    content: str
    origin: str


@dataclass(frozen=True)
class IndexedDocumentMeta:
    filename: str
    file_type: str
    chunk_count: int
    origin: str


def extract_text_from_txt(file_path: Path) -> str:
    """Lee un archivo .txt en UTF-8 limpio."""
    try:
        text = file_path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        text = file_path.read_text(encoding="latin-1")
    return "\n".join(line.rstrip() for line in text.splitlines()).strip()


def extract_text_from_csv(file_path: Path) -> str:
    """Convierte cada fila de un CSV en un bloque legible con encabezados y valores."""
    try:
        raw = file_path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raw = file_path.read_text(encoding="latin-1")

    lines = [line for line in raw.splitlines() if line.strip()]
    if not lines:
        return ""

    sample = "\n".join(lines[:5])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel

    reader = csv.DictReader(lines, dialect=dialect)
    blocks: list[str] = []
    for row in reader:
        parts = []
        for key, value in row.items():
            if key is None:
                continue
            clean_key = str(key).strip()
            clean_val = str(value or "").strip()
            if clean_key and clean_val:
                parts.append(f"{clean_key}: {clean_val}")
        if parts:
            blocks.append(" | ".join(parts))

    return "\n\n".join(blocks).strip()


def extract_text_from_pdf(file_path: Path) -> str:
    """Extrae texto por página desde un PDF usando pypdf."""
    reader = PdfReader(str(file_path))
    pages_text: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        extracted = (page.extract_text() or "").strip()
        if extracted:
            pages_text.append(f"[Página {idx}] {extracted}")
    return "\n\n".join(pages_text).strip()


def extract_text_from_file(file_path: Path) -> str:
    """Despacha la extracción según la extensión del archivo."""
    ext = file_path.suffix.lstrip(".").lower()
    if ext == "txt":
        return extract_text_from_txt(file_path)
    if ext == "csv":
        return extract_text_from_csv(file_path)
    if ext == "pdf":
        return extract_text_from_pdf(file_path)
    raise ValueError(f"Formato no soportado: .{ext}")


def chunk_text(
    text: str,
    source: str,
    file_type: str,
    origin: str = "precargado",
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[DocumentChunk]:
    """Divide texto en fragmentos de ~500 caracteres con solapamiento de 80."""
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return []

    if overlap >= chunk_size:
        overlap = max(0, chunk_size // 4)

    chunks: list[DocumentChunk] = []
    start = 0
    chunk_id = 0
    text_len = len(cleaned)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        if end < text_len:
            space_idx = cleaned.rfind(" ", start + chunk_size // 2, end)
            if space_idx != -1:
                end = space_idx

        segment = cleaned[start:end].strip()
        if segment:
            chunks.append(
                DocumentChunk(
                    source=source,
                    chunk_id=chunk_id,
                    file_type=file_type,
                    content=segment,
                    origin=origin,
                )
            )
            chunk_id += 1

        if end >= text_len:
            break
        start = max(end - overlap, start + 1)

    return chunks


class RAGIndex:
    """Índice vectorial TF-IDF en memoria para documentos de data/ y uploads/docs/."""

    def __init__(
        self,
        data_dir: Path | str = DEFAULT_DATA_DIR,
        user_docs_dir: Path | str = DEFAULT_USER_DOCS_DIR,
    ):
        self.data_dir = Path(data_dir)
        self.user_docs_dir = Path(user_docs_dir)
        self.chunks: list[DocumentChunk] = []
        self.documents: dict[str, IndexedDocumentMeta] = {}
        self._vectorizer: TfidfVectorizer | None = None
        self._matrix = None
        self.reload()

    def reload(self) -> None:
        """Recarga y reindexa todos los archivos válidos en data/ y uploads/docs/."""
        self.chunks = []
        self.documents = {}

        self._load_directory(self.data_dir, origin="precargado")
        self._load_directory(self.user_docs_dir, origin="usuario")
        self._rebuild_vectors()

    def _load_directory(self, directory: Path, origin: str) -> None:
        if not directory.exists() or not directory.is_dir():
            return
        for path in sorted(directory.iterdir()):
            if not path.is_file():
                continue
            ext = path.suffix.lstrip(".").lower()
            if ext not in ALLOWED_DOC_EXTENSIONS:
                continue
            try:
                self._index_file_internal(path, origin=origin)
            except Exception:
                # Si un archivo está corrupto no debe impedir cargar los demás
                continue

    def _index_file_internal(self, file_path: Path, origin: str) -> IndexedDocumentMeta:
        ext = file_path.suffix.lstrip(".").lower()
        if ext not in ALLOWED_DOC_EXTENSIONS:
            raise ValueError(
                f"Extensión no permitida '.{ext}'. Usa únicamente .pdf, .txt o .csv."
            )

        text = extract_text_from_file(file_path)
        new_chunks = chunk_text(
            text=text,
            source=file_path.name,
            file_type=ext,
            origin=origin,
        )

        # Reemplazar si ya existía un archivo con el mismo nombre
        self.chunks = [c for c in self.chunks if c.source != file_path.name]
        self.chunks.extend(new_chunks)

        meta = IndexedDocumentMeta(
            filename=file_path.name,
            file_type=ext,
            chunk_count=len(new_chunks),
            origin=origin,
        )
        self.documents[file_path.name] = meta
        return meta

    def index_file(self, file_path: Path | str, origin: str = "usuario") -> dict:
        """Indexa un archivo individual y actualiza la matriz TF-IDF."""
        meta = self._index_file_internal(Path(file_path), origin=origin)
        self._rebuild_vectors()
        return {
            "filename": meta.filename,
            "file_type": meta.file_type,
            "chunk_count": meta.chunk_count,
            "origin": meta.origin,
        }

    def _rebuild_vectors(self) -> None:
        if not self.chunks:
            self._vectorizer = None
            self._matrix = None
            return
        corpus = [chunk.content for chunk in self.chunks]
        self._vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self._matrix = self._vectorizer.fit_transform(corpus)

    def list_documents(self) -> list[dict]:
        """Retorna la lista de documentos indexados con sus metadatos."""
        return [
            {
                "filename": meta.filename,
                "file_type": meta.file_type,
                "chunk_count": meta.chunk_count,
                "origin": meta.origin,
            }
            for meta in self.documents.values()
        ]

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        """Busca los top_k fragmentos más relevantes con score > 0.05."""
        clean_query = (query or "").strip()
        if not clean_query or not self.chunks or self._vectorizer is None or self._matrix is None:
            return []

        top_k = max(1, int(top_k))
        query_vec = self._vectorizer.transform([clean_query])
        scores = cosine_similarity(query_vec, self._matrix).flatten()

        ranked_indices = scores.argsort()[::-1]
        results: list[dict] = []
        for idx in ranked_indices:
            score = float(scores[idx])
            if score <= MIN_RELEVANCE_SCORE:
                break
            chunk = self.chunks[int(idx)]
            results.append(
                {
                    "source": chunk.source,
                    "chunk_id": chunk.chunk_id,
                    "score": round(score, 4),
                    "content": chunk.content,
                }
            )
            if len(results) >= top_k:
                break
        return results


_default_index: RAGIndex | None = None


def get_rag_index() -> RAGIndex:
    """Obtiene la instancia global del índice RAG (recargando si aún no existe)."""
    global _default_index
    if _default_index is None:
        _default_index = RAGIndex()
    return _default_index


def search_knowledge_base(query: str, top_k: int = 3) -> list[dict]:
    """Herramienta RAG: consulta la base de conocimiento y retorna fragmentos con fuente."""
    return get_rag_index().search(query=query, top_k=top_k)
