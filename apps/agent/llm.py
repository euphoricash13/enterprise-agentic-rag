import os
from django.conf import settings


def generate_answer(query: str, context_blocks: list[str]) -> str:
    """
    Generate a grounded answer using the configured LLM provider.
    Falls back to deterministic mock synthesis when LLM_PROVIDER=mock.
    """
    provider = getattr(settings, "LLM_PROVIDER", "mock").lower()
    joined_context = "\n\n".join(context_blocks)

    if provider == "openai" and os.getenv("OPENAI_API_KEY"):
        from langchain_openai import ChatOpenAI

        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
        prompt = (
            "Answer the technical query using ONLY the provided context. "
            "If the context is insufficient, say so.\n\n"
            f"Context:\n{joined_context}\n\nQuery: {query}"
        )
        return str(llm.invoke(prompt).content)

    if provider == "gemini" and os.getenv("GOOGLE_API_KEY"):
        from langchain_google_genai import ChatGoogleGenerativeAI

        llm = ChatGoogleGenerativeAI(model="gemini-2.0-flash", temperature=0)
        prompt = (
            "Answer the technical query using ONLY the provided context. "
            "If the context is insufficient, say so.\n\n"
            f"Context:\n{joined_context}\n\nQuery: {query}"
        )
        return str(llm.invoke(prompt).content)

    # Deterministic offline mock synthesis grounded in retrieved chunks
    if not context_blocks:
        return "Insufficient authorized evidence found to answer the query."
    summary_lines = [line.strip() for line in context_blocks[:3]]
    return "Based on authorized technical documentation: " + " | ".join(summary_lines)
