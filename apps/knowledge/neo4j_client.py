from collections import defaultdict
from typing import Any
from django.conf import settings

from apps.rbac.permissions import CallerIdentity, can_access_document


class KnowledgeGraphClient:
    """
    Neo4j knowledge graph client with an in-memory graph fallback when NEO4J_URI is unset.
    Enforces RBAC on all graph traversals.
    """

    def __init__(self) -> None:
        self._uri = getattr(settings, "NEO4J_URI", "")
        self._driver = None
        if self._uri:
            from neo4j import GraphDatabase

            self._driver = GraphDatabase.driver(
                self._uri,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
            )
        # In-memory fallback structures
        self._entities_by_doc: dict[str, set[str]] = defaultdict(set)
        self._docs_by_entity: dict[str, set[str]] = defaultdict(set)
        self._edges: dict[str, set[tuple[str, str]]] = defaultdict(set)
        self._doc_rbac: dict[str, tuple[list[str], int]] = {}

    @property
    def backend_name(self) -> str:
        return "neo4j" if self._driver is not None else "in_memory"

    def clear_memory(self) -> None:
        self._entities_by_doc.clear()
        self._docs_by_entity.clear()
        self._edges.clear()
        self._doc_rbac.clear()

    def ensure_hydrated(self) -> None:
        if self._driver is not None or self._doc_rbac:
            return
        from apps.documents.models import Document

        for doc in Document.objects.prefetch_related("chunks").all():
            entities: set[str] = set()
            for chunk in doc.chunks.all():
                entities.update(chunk.entities or [])
            relations = [
                (r[0], r[1], r[2])
                for r in (doc.relations or [])
                if isinstance(r, (list, tuple)) and len(r) == 3
            ]
            self.index_document_entities(
                doc_id=doc.doc_id,
                entities=sorted(entities),
                relations=relations,
                required_roles=list(doc.required_roles or []),
                clearance_level=doc.clearance_level,
            )

    def close(self) -> None:
        if self._driver is not None:
            self._driver.close()

    def index_document_entities(
        self,
        doc_id: str,
        entities: list[str],
        relations: list[tuple[str, str, str]],
        required_roles: list[str],
        clearance_level: int,
    ) -> None:
        if self._driver is not None:
            with self._driver.session() as session:
                session.run(
                    """
                    MERGE (d:Document {doc_id: $doc_id})
                    SET d.required_roles = $roles, d.clearance_level = $clearance
                    WITH d
                    UNWIND $entities AS ent
                    MERGE (e:Entity {name: ent})
                    MERGE (d)-[:MENTIONS]->(e)
                    """,
                    doc_id=doc_id,
                    roles=required_roles,
                    clearance=clearance_level,
                    entities=entities,
                )
                for src, rel, dst in relations:
                    session.run(
                        """
                        MERGE (a:Entity {name: $src})
                        MERGE (b:Entity {name: $dst})
                        MERGE (a)-[r:RELATES_TO {type: $rel}]->(b)
                        """,
                        src=src,
                        rel=rel,
                        dst=dst,
                    )
            return

        self._doc_rbac[doc_id] = (required_roles, clearance_level)
        for ent in entities:
            norm = ent.strip()
            if norm:
                self._entities_by_doc[doc_id].add(norm)
                self._docs_by_entity[norm].add(doc_id)
        for src, rel, dst in relations:
            self._edges[src].add((rel, dst))
            self._edges[dst].add((f"REV_{rel}", src))

    def traverse_multi_hop(
        self,
        seed_entities: list[str],
        caller: CallerIdentity,
        max_hops: int = 2,
    ) -> dict[str, Any]:
        """Return RBAC-filtered related entities and document IDs reachable within max_hops."""
        if self._driver is not None:
            with self._driver.session() as session:
                result = session.run(
                    """
                    MATCH (e:Entity)
                    WHERE e.name IN $seeds
                    OPTIONAL MATCH path = (e)-[:RELATES_TO*1..2]-(related:Entity)
                    WITH collect(DISTINCT e) + collect(DISTINCT related) AS all_ents
                    UNWIND all_ents AS ent
                    MATCH (d:Document)-[:MENTIONS]->(ent)
                    WHERE d.clearance_level <= $clearance
                      AND (size(d.required_roles) = 0 OR any(r IN d.required_roles WHERE r IN $roles) OR 'admin' IN $roles)
                    RETURN collect(DISTINCT ent.name) AS entities, collect(DISTINCT d.doc_id) AS doc_ids
                    """,
                    seeds=seed_entities,
                    clearance=caller.effective_clearance,
                    roles=caller.roles,
                )
                record = result.single()
                return {
                    "entities": record["entities"] if record else [],
                    "doc_ids": record["doc_ids"] if record else [],
                }

        visited: set[str] = set()
        self.ensure_hydrated()
        frontier = set(seed_entities)
        for _ in range(max_hops):
            next_frontier: set[str] = set()
            for ent in frontier:
                if ent in visited:
                    continue
                visited.add(ent)
                for _rel, neighbor in self._edges.get(ent, set()):
                    if neighbor not in visited:
                        next_frontier.add(neighbor)
            frontier = next_frontier
        visited.update(frontier)

        allowed_docs: set[str] = set()
        for ent in visited:
            for doc_id in self._docs_by_entity.get(ent, set()):
                roles, clearance = self._doc_rbac.get(doc_id, ([], 1))
                if can_access_document(caller, roles, clearance):
                    allowed_docs.add(doc_id)

        return {"entities": sorted(visited), "doc_ids": sorted(allowed_docs)}


graph_client = KnowledgeGraphClient()
