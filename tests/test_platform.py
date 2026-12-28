import pytest
from rest_framework.test import APIClient

from apps.agent.schemas import AgentResponse
from apps.knowledge.demo_data import seed_demo_corpus
from apps.knowledge.ingestion import ingest_document
from apps.knowledge.neo4j_client import graph_client


@pytest.mark.django_db
def test_rbac_filters_restricted_documents():
    ingest_document(
        doc_id="DOC-PUB-1",
        title="Gateway Overview",
        content="AuthGateway routes incoming traffic to TokenService.",
        required_roles=["viewer"],
        clearance_level=1,
        relations=[("AuthGateway", "ROUTES_TO", "TokenService")],
    )
    ingest_document(
        doc_id="DOC-SEC-1",
        title="Zero-Trust Key Rotation",
        content="TokenService rotates HSMRootKey every 24 hours.",
        required_roles=["security"],
        clearance_level=3,
        relations=[("TokenService", "USES", "HSMRootKey")],
    )

    client = APIClient()

    # Viewer should NOT see DOC-SEC-1
    resp_viewer = client.post(
        "/api/v1/query/",
        {"query": "How does AuthGateway use HSMRootKey?", "user_id": "u1", "roles": ["viewer"]},
        format="json",
    )
    assert resp_viewer.status_code == 200
    parsed_viewer = AgentResponse(**resp_viewer.json())
    cited_ids_viewer = {c.doc_id for c in parsed_viewer.citations}
    assert "DOC-SEC-1" not in cited_ids_viewer

    # Security role SHOULD see DOC-SEC-1 via multi-hop graph + retrieval
    resp_sec = client.post(
        "/api/v1/query/",
        {"query": "How does AuthGateway use HSMRootKey?", "user_id": "u2", "roles": ["security"]},
        format="json",
    )
    assert resp_sec.status_code == 200
    parsed_sec = AgentResponse(**resp_sec.json())
    cited_ids_sec = {c.doc_id for c in parsed_sec.citations}
    assert "DOC-SEC-1" in cited_ids_sec
    assert parsed_sec.grounded is True


@pytest.mark.django_db
def test_ingest_and_health_endpoints():
    client = APIClient()
    health = client.get("/api/v1/health/")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert "llm_provider" in body
    assert "graph_backend" in body
    assert "documents_indexed" in body

    ingest = client.post(
        "/api/v1/ingest/",
        {
            "doc_id": "DOC-ENG-1",
            "title": "Kafka Partitioning",
            "content": "OrderService publishes events to OrderTopic with 12 partitions.",
            "required_roles": ["engineer"],
            "clearance_level": 2,
        },
        format="json",
    )
    assert ingest.status_code == 201
    assert ingest.json()["status"] == "ingested"
    assert ingest.json()["chunks_indexed"] >= 1


@pytest.mark.django_db
def test_demo_page_seed_documents_and_schema():
    client = APIClient()

    # Auto-seed on first visit to /
    home_resp = client.get("/")
    assert home_resp.status_code == 200
    assert b"Enterprise Agentic RAG" in home_resp.content
    assert b"Multi-hop RAG query" in home_resp.content

    demo_resp = client.get("/demo/")
    assert demo_resp.status_code == 200
    assert b"Caller role" in demo_resp.content

    # Idempotent re-seed
    seed_resp = client.post("/api/v1/demo/seed/", format="json")
    assert seed_resp.status_code == 200
    seed_data = seed_resp.json()
    assert seed_data["status"] == "seeded"
    assert seed_data["documents_seeded"] == 6
    assert seed_data["total_documents"] == 6

    # Viewer sees only DOC-ARCH-001 (5 restricted)
    viewer_docs = client.get("/api/v1/documents/?roles=viewer")
    assert viewer_docs.status_code == 200
    v_data = viewer_docs.json()
    assert v_data["accessible_count"] == 1
    assert v_data["restricted_count"] == 5
    assert [d["doc_id"] for d in v_data["documents"]] == ["DOC-ARCH-001"]

    # Admin sees all 6 docs (0 restricted)
    admin_docs = client.get("/api/v1/documents/?roles=admin")
    assert admin_docs.status_code == 200
    a_data = admin_docs.json()
    assert a_data["accessible_count"] == 6
    assert a_data["restricted_count"] == 0

    # Invalid clearance_level returns 400
    bad_docs = client.get("/api/v1/documents/?roles=viewer&clearance_level=abc")
    assert bad_docs.status_code == 400

    # Schema endpoint returns AgentResponse JSON schema
    schema_resp = client.get("/api/v1/schema/")
    assert schema_resp.status_code == 200
    props = schema_resp.json()["properties"]
    for key in ("answer", "grounded", "citations", "hop_count"):
        assert key in props


@pytest.mark.django_db
def test_graph_hydration_after_memory_clear():
    seed_demo_corpus()
    graph_client.clear_memory()

    client = APIClient()
    resp = client.post(
        "/api/v1/query/",
        {
            "query": "How does EdgeGateway connect to HSMRootKey and how is LedgerPostgres encrypted?",
            "user_id": "sec-test",
            "roles": ["viewer", "engineer", "security"],
        },
        format="json",
    )
    assert resp.status_code == 200
    parsed = AgentResponse(**resp.json())
    cited_ids = {c.doc_id for c in parsed.citations}
    assert parsed.grounded is True
    assert cited_ids.intersection({"DOC-SEC-004", "DOC-SEC-005"})


@pytest.mark.django_db
def test_demo_page_seeds_even_when_eval_docs_exist():
    ingest_document(
        doc_id="EVAL-1",
        title="Service Mesh Architecture",
        content="EdgeProxy forwards mTLS requests to BillingAPI.",
        required_roles=["engineer"],
        clearance_level=2,
        relations=[("EdgeProxy", "FORWARDS_TO", "BillingAPI")],
    )
    client = APIClient()
    resp = client.get("/demo/")
    assert resp.status_code == 200
    admin_docs = client.get("/api/v1/documents/?roles=admin").json()
    ids = {d["doc_id"] for d in admin_docs["documents"]}
    assert "DOC-ARCH-001" in ids
    assert "DOC-ADM-006" in ids
