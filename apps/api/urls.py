from django.urls import path
from apps.api.views import (
    DemoSeedView,
    DocumentsListView,
    HealthView,
    IngestView,
    QueryView,
    SchemaView,
)

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("query/", QueryView.as_view(), name="query"),
    path("ingest/", IngestView.as_view(), name="ingest"),
    path("demo/seed/", DemoSeedView.as_view(), name="demo-seed"),
    path("documents/", DocumentsListView.as_view(), name="documents"),
    path("schema/", SchemaView.as_view(), name="schema"),
]
