from typing import Any, TypedDict
from langgraph.graph import END, StateGraph

from apps.agent.llm import generate_answer
from apps.agent.schemas import AgentResponse, Citation
from apps.knowledge.retriever import RetrievedChunk, hybrid_retrieve
from apps.rbac.permissions import CallerIdentity


class AgentState(TypedDict):
    query: str
    caller: CallerIdentity
    sub_queries: list[str]
    retrieved: list[RetrievedChunk]
    hop_count: int
    verified: bool
    response: dict[str, Any]


def decompose_node(state: AgentState) -> dict[str, Any]:
    """Decompose multi-hop technical queries into focused sub-queries."""
    query = state["query"]
    parts = [p.strip() for p in query.replace(" and ", "? ").split("?") if p.strip()]
    sub_queries = parts if len(parts) > 1 else [query]
    return {"sub_queries": sub_queries, "hop_count": 0, "retrieved": []}


def retrieve_node(state: AgentState) -> dict[str, Any]:
    """Execute RBAC-filtered hybrid retrieval across sub-queries."""
    caller = state["caller"]
    seen_ids: set[str] = {c.chunk_id for c in state.get("retrieved", [])}
    chunks = list(state.get("retrieved", []))

    for sq in state["sub_queries"]:
        for hit in hybrid_retrieve(sq, caller=caller, top_k=3, max_hops=2):
            if hit.chunk_id not in seen_ids:
                seen_ids.add(hit.chunk_id)
                chunks.append(hit)

    chunks.sort(key=lambda c: c.score, reverse=True)
    return {"retrieved": chunks[:6], "hop_count": state.get("hop_count", 0) + 1}


def verify_node(state: AgentState) -> dict[str, Any]:
    """Verify whether retrieved evidence is sufficient and grounded."""
    chunks = state.get("retrieved", [])
    verified = len(chunks) > 0 and chunks[0].score >= 0.1
    return {"verified": verified}


def route_after_verify(state: AgentState) -> str:
    if state.get("verified"):
        return "synthesize"
    if state.get("hop_count", 1) < 2:
        return "retrieve"
    return "synthesize"


def synthesize_node(state: AgentState) -> dict[str, Any]:
    """Synthesize final answer and enforce strict Pydantic JSON schema contract."""
    chunks = state.get("retrieved", [])
    verified = state.get("verified", False)

    if not chunks:
        payload = AgentResponse(
            query=state["query"],
            answer="Insufficient authorized evidence found to answer the query.",
            grounded=False,
            confidence=0.0,
            sub_queries=state["sub_queries"],
            citations=[],
            hop_count=max(1, state.get("hop_count", 1)),
            status="insufficient_evidence",
        )
        return {"response": payload.model_dump()}

    context_blocks = [f"[{c.doc_id}] {c.content}" for c in chunks]
    answer_text = generate_answer(state["query"], context_blocks)
    citations = [
        Citation(
            doc_id=c.doc_id,
            chunk_id=c.chunk_id,
            title=c.title,
            relevance_score=max(0.0, c.score),
        )
        for c in chunks[:3]
    ]
    confidence = min(1.0, round(sum(c.score for c in chunks[:3]) / max(1, len(chunks[:3])), 2))

    payload = AgentResponse(
        query=state["query"],
        answer=answer_text,
        grounded=verified,
        confidence=confidence,
        sub_queries=state["sub_queries"],
        citations=citations,
        hop_count=max(1, state.get("hop_count", 1)),
        status="answered" if verified else "insufficient_evidence",
    )
    return {"response": payload.model_dump()}


def build_agent_graph():
    workflow = StateGraph(AgentState)
    workflow.add_node("decompose", decompose_node)
    workflow.add_node("retrieve", retrieve_node)
    workflow.add_node("verify", verify_node)
    workflow.add_node("synthesize", synthesize_node)

    workflow.set_entry_point("decompose")
    workflow.add_edge("decompose", "retrieve")
    workflow.add_edge("retrieve", "verify")
    workflow.add_conditional_edges(
        "verify",
        route_after_verify,
        {
            "retrieve": "retrieve",
            "synthesize": "synthesize",
        },
    )
    workflow.add_edge("synthesize", END)
    return workflow.compile()


agent_graph = build_agent_graph()


def run_agentic_query(query: str, caller: CallerIdentity) -> dict[str, Any]:
    result = agent_graph.invoke({"query": query, "caller": caller})
    return result["response"]
