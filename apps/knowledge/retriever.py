from dataclasses import dataclass
from apps.documents.models import DocumentChunk
from apps.knowledge.embeddings import compute_local_embedding, cosine_similarity
from apps.knowledge.ingestion import extract_entities
from apps.knowledge.neo4j_client import graph_client
from apps.rbac.permissions import CallerIdentity, can_access_document


@dataclass
class RetrievedChunk:
    chunk_id: str
    doc_id: str
    title: str
    content: str
    score: float
    entities: list[str]
    via_graph: bool = False


def hybrid_retrieve(
    query: str,
    caller: CallerIdentity,
    top_k: int = 5,
    max_hops: int = 2,
) -> list[RetrievedChunk]:
    """
    Hybrid vector + Neo4j graph retrieval with strict RBAC filtering
    applied prior to returning any context to the LLM.
    """
    query_vec = compute_local_embedding(query)
    seed_entities = extract_entities(query)
    graph_hits = graph_client.traverse_multi_hop(seed_entities, caller=caller, max_hops=max_hops)
    graph_doc_ids = set(graph_hits.get("doc_ids", []))

    scored: list[RetrievedChunk] = []
    for chunk in DocumentChunk.objects.select_related("document").all():
        doc = chunk.document
        if not can_access_document(caller, doc.required_roles, doc.clearance_level):
            continue

        sim = cosine_similarity(query_vec, chunk.embedding)
        via_graph = doc.doc_id in graph_doc_ids
        entity_overlap = len(set(seed_entities).intersection(chunk.entities))
        boost = (0.25 if via_graph else 0.0) + (0.1 * entity_overlap)
        total_score = sim + boost

        scored.append(
            RetrievedChunk(
                chunk_id=chunk.chunk_id,
                doc_id=doc.doc_id,
                title=doc.title,
                content=chunk.content,
                score=round(total_score, 4),
                entities=chunk.entities,
                via_graph=via_graph,
            )
        )

    scored.sort(key=lambda c: c.score, reverse=True)
    return scored[:top_k]
