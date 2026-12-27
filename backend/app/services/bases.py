from uuid import UUID, uuid4

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.services.identity import Principal


class NewBase(BaseModel, extra="forbid", str_strip_whitespace=True):
    name: str = Field(min_length=1, max_length=120)


class KnowledgeBase(NewBase):
    id: UUID


async def create(body: NewBase, principal: Principal, conn: AsyncConnection) -> KnowledgeBase:
    if principal.role != "owner":
        raise HTTPException(403, "Owner required")
    base = KnowledgeBase(id=uuid4(), name=body.name)
    await conn.execute(text("""
        INSERT INTO knowledge_bases(id, workspace_id, name) VALUES (:id,:w,:name)
    """), dict(w=principal.workspace_id, **base.model_dump()))
    return base


async def read(base_id: UUID, principal: Principal, conn: AsyncConnection) -> KnowledgeBase:
    row = (await conn.execute(text("""
        SELECT id,name FROM knowledge_bases WHERE workspace_id=:w AND id=:id
    """), dict(w=principal.workspace_id, id=base_id))).mappings().first()
    if not row:
        raise HTTPException(404, "Knowledge base unavailable")
    return KnowledgeBase(**row)
