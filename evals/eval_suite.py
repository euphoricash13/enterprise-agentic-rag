import os
import sys
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from apps.agent.graph import run_agentic_query
from apps.agent.schemas import AgentResponse
from apps.knowledge.ingestion import ingest_document
from apps.rbac.permissions import CallerIdentity


def run_eval() -> None:
    ingest_document(
        doc_id="EVAL-1",
        title="Service Mesh Architecture",
        content="EdgeProxy forwards mTLS requests to BillingAPI.",
        required_roles=["engineer"],
        clearance_level=2,
        relations=[("EdgeProxy", "FORWARDS_TO", "BillingAPI")],
    )
    ingest_document(
        doc_id="EVAL-2",
        title="BillingAPI Database",
        content="BillingAPI persists invoices in LedgerDB.",
        required_roles=["security"],
        clearance_level=3,
        relations=[("BillingAPI", "PERSISTS_IN", "LedgerDB")],
    )

    cases = [
        {
            "query": "Where does EdgeProxy forward requests and where are invoices persisted?",
            "caller": CallerIdentity(user_id="sec_1", roles=["engineer", "security"]),
            "expected_docs": {"EVAL-1", "EVAL-2"},
            "forbidden_docs": set(),
        },
        {
            "query": "Where are invoices persisted in LedgerDB?",
            "caller": CallerIdentity(user_id="eng_1", roles=["engineer"]),
            "expected_docs": set(),
            "forbidden_docs": {"EVAL-2"},
        },
    ]

    passed = 0
    for idx, case in enumerate(cases, 1):
        raw = run_agentic_query(case["query"], case["caller"])
        parsed = AgentResponse(**raw)
        cited = {c.doc_id for c in parsed.citations}
        leaked = cited.intersection(case["forbidden_docs"])
        missing = case["expected_docs"] - cited
        ok = (not leaked) and (not missing)
        if ok:
            passed += 1
        print(f"[Case {idx}] ok={ok} status={parsed.status} cited={sorted(cited)} leaked={sorted(leaked)}")

    print(f"Evaluation complete: {passed}/{len(cases)} passed.")
    if passed != len(cases):
        sys.exit(1)


if __name__ == "__main__":
    run_eval()
