from django.db import models


class Document(models.Model):
    """Enterprise technical document with RBAC metadata."""

    doc_id = models.CharField(max_length=128, unique=True, db_index=True)
    title = models.CharField(max_length=512)
    source = models.CharField(max_length=256, default="internal")
    required_roles = models.JSONField(default=list)
    clearance_level = models.IntegerField(default=1)
    relations = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.doc_id}: {self.title}"


class DocumentChunk(models.Model):
    """Chunked text segment linked to a parent Document, with entity tags and embedding."""

    chunk_id = models.CharField(max_length=128, unique=True, db_index=True)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    content = models.TextField()
    entities = models.JSONField(default=list)
    embedding = models.JSONField(default=list)
    chunk_index = models.IntegerField(default=0)

    class Meta:
        ordering = ["document", "chunk_index"]

    def __str__(self) -> str:
        return f"{self.chunk_id} ({self.document.doc_id})"
