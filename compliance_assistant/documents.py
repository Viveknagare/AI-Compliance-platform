"""Document extraction, chunking, and tenant-scoped Chroma storage."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import chromadb
from docx import Document as WordDocument
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from compliance_assistant.auth import (
    AccessDeniedError,
    Role,
    UserContext,
    authorize_document_read,
    authorize_retrieved_metadata,
    organization_chroma_filter,
    require_authenticated_user,
    require_role,
)
from compliance_assistant.config import get_settings

COLLECTION_NAME = "compliance_documents"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx"}


class DocumentProcessingError(ValueError):
    """Raised when an uploaded document cannot be processed safely."""


@dataclass(frozen=True)
class DocumentRecord:
    document_id: str
    filename: str
    document_kind: str
    organization_id: str
    chunk_count: int
    status: str


@lru_cache(maxsize=1)
def get_chroma_client() -> chromadb.PersistentClient:
    """Return the persistent local Chroma client."""

    path = Path(get_settings().chroma_persist_directory).expanduser()
    path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(path))


@lru_cache(maxsize=1)
def get_vector_store() -> Chroma:
    """Create the LangChain interface over Chroma's local default embeddings."""

    return Chroma(
        collection_name=COLLECTION_NAME,
        client=get_chroma_client(),
    )


def _safe_filename(filename: str) -> str:
    """Strip any client-supplied path and keep only a reasonable display name."""

    return filename.replace("\\", "/").rsplit("/", maxsplit=1)[-1][:255]


def _extract_pdf(file_bytes: bytes, filename: str) -> list[Document]:
    try:
        reader = PdfReader(BytesIO(file_bytes))
        pages = [
            Document(
                page_content=page.extract_text() or "",
                metadata={
                    "filename": filename,
                    "source_type": "pdf",
                    "source_page": page_number,
                    "source_section": f"Page {page_number}",
                },
            )
            for page_number, page in enumerate(reader.pages, start=1)
        ]
    except Exception as exc:
        raise DocumentProcessingError("Could not read this PDF file.") from exc
    return [page for page in pages if page.page_content.strip()]


def _extract_docx(file_bytes: bytes, filename: str) -> list[Document]:
    try:
        source = WordDocument(BytesIO(file_bytes))
    except Exception as exc:
        raise DocumentProcessingError("Could not read this DOCX file.") from exc

    sections: list[Document] = []
    section_name = "Document body"
    section_start = 1
    paragraph_text: list[str] = []

    def flush_section() -> None:
        if paragraph_text:
            sections.append(
                Document(
                    page_content="\n".join(paragraph_text),
                    metadata={
                        "filename": filename,
                        "source_type": "docx",
                        "source_section": section_name,
                        "source_paragraph": section_start,
                    },
                )
            )
            paragraph_text.clear()

    for paragraph_number, paragraph in enumerate(source.paragraphs, start=1):
        text = paragraph.text.strip()
        if not text:
            continue
        style_name = paragraph.style.name if paragraph.style else ""
        if style_name.lower().startswith("heading"):
            flush_section()
            section_name = text
            section_start = paragraph_number
        else:
            if not paragraph_text:
                section_start = paragraph_number
            paragraph_text.append(text)
    flush_section()

    # Include table content too; policy controls are often presented in tables.
    for table_number, table in enumerate(source.tables, start=1):
        rows = [
            " | ".join(cell.text.strip().replace("\n", " ") for cell in row.cells)
            for row in table.rows
        ]
        table_text = "\n".join(row for row in rows if row.strip(" |"))
        if table_text:
            sections.append(
                Document(
                    page_content=table_text,
                    metadata={
                        "filename": filename,
                        "source_type": "docx",
                        "source_section": f"Table {table_number}",
                    },
                )
            )
    return sections


def _extract(file_bytes: bytes, filename: str) -> list[Document]:
    extension = Path(filename).suffix.lower()
    if extension == ".pdf":
        pages = _extract_pdf(file_bytes, filename)
    elif extension == ".docx":
        pages = _extract_docx(file_bytes, filename)
    else:
        raise DocumentProcessingError("Only PDF and DOCX files are supported.")

    if not any(item.page_content.strip() for item in pages):
        raise DocumentProcessingError(
            "No readable text was found. Scanned PDFs need OCR before upload."
        )
    return pages


def ingest_document(
    user: UserContext | None,
    filename: str,
    file_bytes: bytes,
    document_kind: str,
) -> DocumentRecord:
    """Extract, split, embed, and store a document for an Admin's organization."""

    current_user = require_role(user, Role.ADMIN)
    safe_filename = _safe_filename(filename)
    extension = Path(safe_filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise DocumentProcessingError("Only PDF and DOCX files are supported.")
    if not file_bytes:
        raise DocumentProcessingError("The uploaded file is empty.")
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise DocumentProcessingError("Files must be 20 MB or smaller.")
    if document_kind not in {"Policy", "Reference framework"}:
        raise DocumentProcessingError("Choose a policy or reference framework.")

    extracted = _extract(file_bytes, safe_filename)
    document_id = str(uuid4())
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=900,
        chunk_overlap=120,
        add_start_index=True,
    )
    chunks = splitter.split_documents(extracted)
    if not chunks:
        raise DocumentProcessingError("No text chunks could be created.")

    for chunk_index, chunk in enumerate(chunks):
        chunk.metadata.update(
            {
                "document_id": document_id,
                "organization_id": current_user.organization_id,
                "document_kind": document_kind,
                "chunk_index": chunk_index,
                "processing_status": "Completed",
            }
        )

    get_vector_store().add_documents(
        documents=chunks,
        ids=[f"{document_id}:{index}" for index in range(len(chunks))],
    )
    return DocumentRecord(
        document_id=document_id,
        filename=safe_filename,
        document_kind=document_kind,
        organization_id=current_user.organization_id,
        chunk_count=len(chunks),
        status="Completed",
    )


def list_documents(user: UserContext | None) -> list[DocumentRecord]:
    """List distinct document records for only the authenticated organization."""

    current_user = require_authenticated_user(user)
    collection = get_chroma_client().get_or_create_collection(COLLECTION_NAME)
    result = collection.get(
        where=organization_chroma_filter(current_user),
        include=["metadatas"],
    )
    records: dict[str, DocumentRecord] = {}
    for metadata in result.get("metadatas") or []:
        if not metadata:
            continue
        authorize_retrieved_metadata(current_user, metadata)
        authorize_document_read(current_user, str(metadata.get("organization_id", "")))
        document_id = str(metadata.get("document_id", ""))
        if not document_id:
            raise AccessDeniedError("Stored document is missing its document ID.")
        if document_id not in records:
            records[document_id] = DocumentRecord(
                document_id=document_id,
                filename=str(metadata.get("filename", "Unknown file")),
                document_kind=str(metadata.get("document_kind", "Unknown")),
                organization_id=current_user.organization_id,
                chunk_count=0,
                status=str(metadata.get("processing_status", "Unknown")),
            )
        current = records[document_id]
        records[document_id] = DocumentRecord(
            document_id=current.document_id,
            filename=current.filename,
            document_kind=current.document_kind,
            organization_id=current.organization_id,
            chunk_count=current.chunk_count + 1,
            status=current.status,
        )
    return sorted(records.values(), key=lambda item: item.filename.lower())


def load_document_chunks(
    user: UserContext | None, document_id: str
) -> tuple[Document, ...]:
    """Load a selected document only after checking its tenant and stored metadata."""

    current_user = require_authenticated_user(user)
    result = get_vector_store().get(
        where={
            "$and": [
                {"organization_id": current_user.organization_id},
                {"document_id": document_id},
            ]
        },
        include=["documents", "metadatas"],
    )
    chunks: list[Document] = []
    for text, metadata in zip(
        result.get("documents") or [], result.get("metadatas") or []
    ):
        if not metadata:
            continue
        authorize_retrieved_metadata(current_user, metadata)
        if metadata.get("document_id") != document_id:
            raise AccessDeniedError("Stored document does not match the requested ID.")
        chunks.append(Document(page_content=text or "", metadata=metadata))
    return tuple(
        sorted(chunks, key=lambda chunk: int(chunk.metadata.get("chunk_index", 0)))
    )
