from typing import Literal
from pydantic import BaseModel, Field


class Citation(BaseModel):
    doc_id: str
    chunk_id: str
    title: str
    relevance_score: float = Field(ge=0.0)


class AgentResponse(BaseModel):
    """Strict JSON schema contract for downstream API consumers."""

    query: str
    answer: str
    grounded: bool
    confidence: float = Field(ge=0.0, le=1.0)
    sub_queries: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    hop_count: int = Field(ge=1)
    status: Literal["answered", "insufficient_evidence", "access_denied"] = "answered"
