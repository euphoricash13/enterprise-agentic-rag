import json

from django.conf import settings
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.agent.graph import run_agentic_query
from apps.agent.schemas import AgentResponse
from apps.api.serializers import IngestRequestSerializer, QueryRequestSerializer
from apps.documents.models import Document
from apps.knowledge.demo_data import DEMO_PRESET_QUERIES, seed_demo_corpus
from apps.knowledge.ingestion import ingest_document
from apps.knowledge.neo4j_client import graph_client
from apps.rbac.permissions import CallerIdentity, can_access_document


class HealthView(APIView):
    def get(self, request):
        return Response(
            {
                "status": "ok",
                "service": "enterprise-agentic-rag",
                "llm_provider": settings.LLM_PROVIDER,
                "graph_backend": graph_client.backend_name,
                "documents_indexed": Document.objects.count(),
            }
        )


class QueryView(APIView):
    def post(self, request):
        serializer = QueryRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        caller = CallerIdentity(
            user_id=data["user_id"],
            roles=data.get("roles") or ["viewer"],
            clearance_level=data.get("clearance_level"),
        )
        result = run_agentic_query(query=data["query"], caller=caller)
        return Response(result, status=status.HTTP_200_OK)


class IngestView(APIView):
    def post(self, request):
        serializer = IngestRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        relations = [tuple(r) for r in data.get("relations", [])]
        doc = ingest_document(
            doc_id=data["doc_id"],
            title=data["title"],
            content=data["content"],
            required_roles=data.get("required_roles", []),
            clearance_level=data.get("clearance_level", 1),
            source=data.get("source", "internal"),
            relations=relations,
        )
        return Response(
            {
                "doc_id": doc.doc_id,
                "title": doc.title,
                "chunks_indexed": doc.chunks.count(),
                "status": "ingested",
            },
            status=status.HTTP_201_CREATED,
        )


class DemoSeedView(APIView):
    def post(self, request):
        summary = seed_demo_corpus()
        return Response({"status": "seeded", **summary}, status=status.HTTP_200_OK)


class DocumentsListView(APIView):
    def get(self, request):
        raw_roles = request.query_params.get("roles", "viewer")
        roles = [r.strip() for r in raw_roles.split(",") if r.strip()] or ["viewer"]

        raw_clearance = request.query_params.get("clearance_level")
        clearance_level = None
        if raw_clearance is not None and raw_clearance != "":
            try:
                clearance_level = int(raw_clearance)
            except ValueError:
                return Response(
                    {"detail": "clearance_level must be an integer."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        caller = CallerIdentity(
            user_id="demo-user",
            roles=roles,
            clearance_level=clearance_level,
        )
        all_docs = list(Document.objects.prefetch_related("chunks").all().order_by("clearance_level", "doc_id"))
        allowed = []
        for doc in all_docs:
            if can_access_document(caller, doc.required_roles, doc.clearance_level):
                allowed.append(
                    {
                        "doc_id": doc.doc_id,
                        "title": doc.title,
                        "source": doc.source,
                        "required_roles": doc.required_roles,
                        "clearance_level": doc.clearance_level,
                        "chunks": doc.chunks.count(),
                        "relations_count": len(doc.relations or []),
                    }
                )

        total = len(all_docs)
        return Response(
            {
                "roles": roles,
                "effective_clearance": caller.effective_clearance,
                "total_documents": total,
                "accessible_count": len(allowed),
                "restricted_count": total - len(allowed),
                "documents": allowed,
            }
        )


class SchemaView(APIView):
    def get(self, request):
        return Response(AgentResponse.model_json_schema())


@never_cache
def demo_page(request):
    if not Document.objects.filter(doc_id="DOC-ARCH-001").exists():
        seed_demo_corpus()
    return render(
        request,
        "demo.html",
        {
            "preset_queries_json": json.dumps(DEMO_PRESET_QUERIES),
            "llm_provider": settings.LLM_PROVIDER,
            "graph_backend": graph_client.backend_name,
        },
    )
