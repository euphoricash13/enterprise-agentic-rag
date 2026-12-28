import re
from typing import Iterable
from apps.documents.models import Document, DocumentChunk
from apps.knowledge.embeddings import compute_local_embedding
from apps.knowledge.neo4j_client import graph_client


def extract_entities(text: str) -> list[str]:
    """Extract capitalized technical terms, acronyms, and service identifiers."""
    candidates = re.findall(r"\b(?:[A-Z][A-Za-z0-9_-]{2,}|[A-Z]{2,}[0-9]*)\b", text)
    seen: set[str] = set()
    ordered: list[str] = []
    for c in candidates:
        if c not in seen:
            seen.add(c)
            ordered.append(c)
    return ordered[:25]


def chunk_text(text: str, max_chars: int = 600) -> list[str]:
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if len(current) + len(para) + 2 <= max_chars:
            current = f"{current}\n\n{para}".strip()
        else:
            if current:
                chunks.append(current)
            current = para
    if current:
        chunks.append(current)
    return chunks or [text.strip()]


def ingest_document(
    doc_id: str,
    title: str,
    content: str,
    required_roles: Iterable[str] = (),
    clearance_level: int = 1,
    source: str = "internal",
    relations: list[tuple[str, str, str]] | None = None,
) -> Document:
    """Ingest a document into SQLite (ORM) and the Knowledge Graph with RBAC metadata."""
    roles_list = list(required_roles)
    relations_list = [list(r) for r in (relations or [])]
    doc, _ = Document.objects.update_or_create(
        doc_id=doc_id,
        defaults={
            "title": title,
            "source": source,
            "required_roles": roles_list,
            "clearance_level": clearance_level,
            "relations": relations_list,
        },
    )
    doc.chunks.all().delete()

    all_entities: set[str] = set()
    for idx, chunk_str in enumerate(chunk_text(content)):
        ents = extract_entities(chunk_str)
        all_entities.update(ents)
        DocumentChunk.objects.create(
            chunk_id=f"{doc_id}#c{idx}",
            document=doc,
            content=chunk_str,
            entities=ents,
            embedding=compute_local_embedding(chunk_str),
            chunk_index=idx,
        )

    graph_client.index_document_entities(
        doc_id=doc_id,
        entities=sorted(all_entities),
        relations=relations or [],
        required_roles=roles_list,
        clearance_level=clearance_level,
    )
    return doc
