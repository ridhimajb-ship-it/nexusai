from functools import lru_cache
from uuid import UUID

from qdrant_client import QdrantClient, models
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

from app.core.db import settings

COLLECTION = "nexus_bge_v1"


@lru_cache(maxsize=1)
def encoder() -> "SentenceTransformer":
    from sentence_transformers import SentenceTransformer

    if not (settings.model_path / "model.safetensors").is_file():
        raise RuntimeError("Missing local BGE weights")
    return SentenceTransformer(str(settings.model_path), device="cpu", local_files_only=True)


def scope(workspace: UUID, document: UUID) -> models.Filter:
    return models.Filter(must=[
        models.FieldCondition(key=k, match=models.MatchValue(value=str(v)))
        for k, v in (("workspace_id", workspace), ("document_id", document))
    ])


class Index:
    def __init__(self, *, memory: bool = False) -> None:
        self.sparse_key = self.sparse = None
        self.client = QdrantClient(":memory:") if memory else QdrantClient(path=str(settings.qdrant_path))
        if not self.client.collection_exists(COLLECTION):
            self.client.create_collection(COLLECTION, vectors_config=models.VectorParams(
                size=384, distance=models.Distance.COSINE))

    def clear_sparse(self) -> None:
        if self.sparse is not None:
            self.sparse.client.close()
        self.sparse_key = self.sparse = None

    def remove(self, workspace: UUID, document: UUID) -> None:
        self.clear_sparse()
        self.client.delete(COLLECTION, points_selector=scope(workspace, document), wait=True)

    def replace(self, workspace: UUID, document: UUID, base: UUID, name: str,
                chunks: list[dict]) -> None:
        self.remove(workspace, document)
        self.insert(workspace, base, [dict(c, document=document, name=name) for c in chunks])

    def insert(self, workspace: UUID, base: UUID, chunks: list[dict]) -> None:
        """Insert new points, batching across small synthetic files."""
        for start in range(0, len(chunks), 32):
            batch = chunks[start:start + 32]
            vectors = encoder().encode([c["content"] for c in batch],
                                       normalize_embeddings=True, show_progress_bar=False)
            points = [models.PointStruct(
                id=str(c["id"]), vector=v.tolist(),
                payload=dict(workspace_id=str(workspace), document_id=str(c["document"]),
                             base_id=str(base), filename=c["name"], page=c["page"],
                             ordinal=c["ordinal"], content=c["content"]))
                for c, v in zip(batch, vectors, strict=True)]
            self.client.upsert(COLLECTION, points=points, wait=True)
