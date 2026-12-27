from datetime import datetime
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.db import settings
from app.services.bases import KnowledgeBase
from app.services.identity import Principal


class Document(BaseModel):
    id: UUID
    base_id: UUID
    filename: str
    size_bytes: int
    pages: int
    status: str
    chunk_count: int
    created_at: datetime


class Conversation(BaseModel):
    id: UUID
    base_id: UUID
    title: str
    updated_at: datetime | None


class ChatStats(BaseModel):
    queries: int
    timed: int
    mean_ms: float | None
    p95_ms: float | None


class Workspace(BaseModel):
    chat: ChatStats
    account: Principal
    email: str
    bases: list[KnowledgeBase]
    documents: list[Document]
    conversations: list[Conversation]
    gemini_model: str | None
    max_upload_mb: int


async def overview(db: AsyncConnection, user: Principal) -> Workspace:
    params = dict(w=user.workspace_id, u=user.user_id)

    async def rows(sql: str) -> list[dict]:
        return [dict(r) for r in (await db.execute(text(sql), params)).mappings()]

    email = await db.scalar(text("""
        SELECT email FROM users JOIN memberships ON users.id=memberships.user_id
        WHERE workspace_id=:w AND user_id=:u
    """), params)
    bases = await rows("""
        SELECT id,name FROM knowledge_bases WHERE workspace_id=:w ORDER BY lower(name),id
    """)
    documents = await rows("""
        SELECT d.id,d.base_id,d.filename,d.pages,d.created_at,d.status,
               octet_length(d.source) AS size_bytes,
               (SELECT count(*) FROM chunks c WHERE c.workspace_id=:w
                AND c.document_id=d.id AND d.status='ready') AS chunk_count
        FROM documents d WHERE d.workspace_id=:w ORDER BY d.created_at DESC
    """)
    conversations = await rows("""
        SELECT DISTINCT ON (c.id) c.id,c.base_id,left(t.question,140) AS title,
               max(t.created_at) OVER (PARTITION BY c.id) AS updated_at,
               max(t.seq) OVER (PARTITION BY c.id) AS last_seq
        FROM conversations c JOIN turns t ON t.workspace_id=c.workspace_id AND t.conversation_id=c.id
        WHERE c.workspace_id=:w AND c.user_id=:u ORDER BY c.id,t.seq
    """)
    conversations.sort(key=lambda c: c["last_seq"], reverse=True)
    chat = (await db.execute(text("""
        SELECT count(*) AS queries, count(t.response->>'elapsed_ms') AS timed,
               avg((t.response->>'elapsed_ms')::float) AS mean_ms,
               percentile_cont(0.95) WITHIN GROUP (ORDER BY (t.response->>'elapsed_ms')::float) AS p95_ms
        FROM turns t JOIN conversations c ON t.workspace_id=c.workspace_id AND t.conversation_id=c.id
        WHERE t.workspace_id=:w AND c.user_id=:u
    """),params)).mappings().one()
    configured = settings.gemini_enabled and settings.gemini_api_key and settings.gemini_api_key.get_secret_value()
    return Workspace(chat=dict(chat), account=user, email=email, bases=bases, documents=documents,
                     conversations=conversations, max_upload_mb=settings.max_upload_mb,
                     gemini_model=settings.gemini_model if configured else None)
