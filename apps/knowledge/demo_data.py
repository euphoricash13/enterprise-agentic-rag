from typing import Any

from apps.documents.models import Document
from apps.knowledge.ingestion import ingest_document

DEMO_DOCUMENTS: list[dict[str, Any]] = [
    {
        "doc_id": "DOC-ARCH-001",
        "title": "Edge API Gateway Architecture",
        "source": "architecture-wiki",
        "required_roles": ["viewer"],
        "clearance_level": 1,
        "content": (
            "EdgeGateway serves as the public ingress tier and terminates TLS 1.3 for all external clients.\n\n"
            "EdgeGateway routes external HTTPS traffic to AuthService for token validation and OrderAPI for checkout workflows."
        ),
        "relations": [
            ("EdgeGateway", "ROUTES_TO", "AuthService"),
            ("EdgeGateway", "ROUTES_TO", "OrderAPI"),
        ],
    },
    {
        "doc_id": "DOC-ENG-002",
        "title": "OrderAPI Event Pipeline",
        "source": "engineering-docs",
        "required_roles": ["engineer"],
        "clearance_level": 2,
        "content": (
            "OrderAPI handles synchronous cart validation and publishes checkout events to KafkaOrderTopic with 12 partitions.\n\n"
            "KafkaOrderTopic events are consumed asynchronously by BillingWorker using idempotent consumer offsets."
        ),
        "relations": [
            ("OrderAPI", "PUBLISHES_TO", "KafkaOrderTopic"),
            ("KafkaOrderTopic", "CONSUMED_BY", "BillingWorker"),
        ],
    },
    {
        "doc_id": "DOC-ENG-003",
        "title": "BillingWorker Ledger Sync",
        "source": "engineering-docs",
        "required_roles": ["engineer"],
        "clearance_level": 2,
        "content": (
            "BillingWorker writes immutable settlement records to LedgerPostgres inside serializable transactions.\n\n"
            "Before posting settlements, BillingWorker validates service tokens via AuthService."
        ),
        "relations": [
            ("BillingWorker", "WRITES_TO", "LedgerPostgres"),
            ("BillingWorker", "VALIDATES_WITH", "AuthService"),
        ],
    },
    {
        "doc_id": "DOC-SEC-004",
        "title": "AuthService HSM Key Rotation Policy",
        "source": "security-runbooks",
        "required_roles": ["security"],
        "clearance_level": 3,
        "content": (
            "AuthService signs short-lived JWTs using HSMRootKey stored inside a FIPS 140-2 Level 3 hardware module.\n\n"
            "HSMRootKey is rotated every 24 hours automatically by KeyVaultDaemon with zero-downtime dual signing."
        ),
        "relations": [
            ("AuthService", "SIGNS_WITH", "HSMRootKey"),
            ("KeyVaultDaemon", "ROTATES", "HSMRootKey"),
        ],
    },
    {
        "doc_id": "DOC-SEC-005",
        "title": "LedgerPostgres Encryption & Incident Runbook",
        "source": "security-runbooks",
        "required_roles": ["security"],
        "clearance_level": 3,
        "content": (
            "LedgerPostgres uses envelope encryption backed by HSMRootKey to protect regulated financial payloads at rest.\n\n"
            "During regional outages, primary failover of LedgerPostgres requires SOCOnCall approval and audit ticket verification."
        ),
        "relations": [
            ("LedgerPostgres", "ENCRYPTED_BY", "HSMRootKey"),
            ("LedgerPostgres", "FAILOVER_APPROVER", "SOCOnCall"),
        ],
    },
    {
        "doc_id": "DOC-ADM-006",
        "title": "Break-Glass Disaster Recovery Protocol",
        "source": "executive-secops",
        "required_roles": ["admin"],
        "clearance_level": 4,
        "content": (
            "If KeyVaultDaemon suffers a quorum failure, emergency recovery requires 3 of 5 HardwareYubiKeys held by executive officers.\n\n"
            "Every break-glass activation locks the audit stream and notifies the board security committee within 15 minutes."
        ),
        "relations": [
            ("KeyVaultDaemon", "RECOVERY_REQUIRES", "HardwareYubiKeys"),
        ],
    },
]

DEMO_PRESET_QUERIES: list[dict[str, str]] = [
    {
        "label": "Multi-hop Security",
        "query": "How does EdgeGateway connect to HSMRootKey and how is LedgerPostgres encrypted?",
        "hint": "Compare Viewer (L1) vs Security (L3) to see RBAC block DOC-SEC-004 & DOC-SEC-005.",
    },
    {
        "label": "Order -> Billing Flow",
        "query": "How do events flow from OrderAPI to BillingWorker and where are settlements written in LedgerPostgres?",
        "hint": "Visible to Engineer (L2) and above via multi-hop graph traversal.",
    },
    {
        "label": "Break-Glass Quorum",
        "query": "What is required for KeyVaultDaemon emergency recovery with HardwareYubiKeys?",
        "hint": "Restricted to Admin (L4) clearance only.",
    },
]


def seed_demo_corpus() -> dict[str, Any]:
    """Idempotently ingest the interconnected enterprise demo corpus."""
    for item in DEMO_DOCUMENTS:
        ingest_document(
            doc_id=item["doc_id"],
            title=item["title"],
            content=item["content"],
            required_roles=item["required_roles"],
            clearance_level=item["clearance_level"],
            source=item["source"],
            relations=item["relations"],
        )
    return {
        "documents_seeded": len(DEMO_DOCUMENTS),
        "total_documents": Document.objects.count(),
        "preset_queries": DEMO_PRESET_QUERIES,
    }
