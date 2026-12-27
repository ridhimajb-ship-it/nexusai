import asyncio
import hashlib
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from starlette.concurrency import run_in_threadpool

from app.core.db import settings
from app.services import bases
from app.services.identity import Principal
from app.services.embeddings.index import Index
from app.services.ingestion.extract import extract


def owner(user: Principal) -> None:
    if user.role != "owner":
        raise HTTPException(403, "Owner required")


async def status(db: AsyncConnection, user: Principal, doc: UUID) -> dict:
    row = (await db.execute(text("""
        SELECT id,base_id,filename,sha256,pages,status,created_at,
               octet_length(source) AS size_bytes,
               (SELECT count(*) FROM chunks WHERE workspace_id=:w AND document_id=:d)
               AS chunk_count
        FROM documents WHERE workspace_id=:w AND id=:d
    """), dict(w=user.workspace_id, d=doc))).mappings().first()
    if not row:
        raise HTTPException(404, "Document unavailable")
    return dict(row)


async def upload(db: AsyncConnection, user: Principal, base: UUID, file: UploadFile) -> tuple[UUID, list[tuple[int, str]]]:
    owner(user)
    await bases.read(base, user, db)
    limit = settings.max_upload_mb * 1024**2
    raw = await file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(413, "File too large")
    name = file.filename or ""
    pages, parts = await run_in_threadpool(extract, name, file.content_type or "", raw)
    doc = uuid4()
    created = await db.scalar(text("""
        INSERT INTO documents(workspace_id,base_id,id,filename,sha256,source,pages,status)
        VALUES (:w,:b,:d,:name,:digest,:raw,:pages,'processing')
        ON CONFLICT(workspace_id,base_id,sha256) DO NOTHING RETURNING id
    """), dict(w=user.workspace_id, b=base, d=doc, name=name, raw=raw, pages=pages,
               digest=hashlib.sha256(raw).hexdigest()))
    if not created:
        raise HTTPException(409, "File already exists in this knowledge base")
    return doc, parts


async def process(db: AsyncConnection, user: Principal, doc: UUID, index: Index,
                  lock: asyncio.Lock, delete: bool = False,
                  parts: list[tuple[int, str]] | None = None) -> dict:
    owner(user)
    args = dict(w=user.workspace_id, d=doc)
    async with lock:
        data = (await db.execute(text("""
            SELECT base_id,filename,source FROM documents
            WHERE workspace_id=:w AND id=:d FOR UPDATE
        """), args)).mappings().first()
        if not data:
            raise HTTPException(404, "Document unavailable")
        await db.execute(text("""
            UPDATE documents SET status='processing' WHERE workspace_id=:w AND id=:d
        """), args)
        await db.commit()
        try:
            if delete:
                await run_in_threadpool(index.remove, user.workspace_id, doc)
                await db.execute(text("""
                    DELETE FROM documents WHERE workspace_id=:w AND id=:d
                """), args)
                await db.commit()
                return {"deleted": doc}
            if parts is None:
                _, parts = await run_in_threadpool(
                    extract, data["filename"], "application/octet-stream", data["source"])
            chunks = [dict(**args, id=uuid4(), ordinal=i, page=p, content=s)
                      for i, (p, s) in enumerate(parts)]
            await run_in_threadpool(index.replace, user.workspace_id, doc,
                                    data["base_id"], data["filename"], chunks)
            await db.execute(text("""
                DELETE FROM chunks WHERE workspace_id=:w AND document_id=:d
            """), args)
            await db.execute(text("""
                INSERT INTO chunks(workspace_id,document_id,id,ordinal,page,content)
                VALUES (:w,:d,:id,:ordinal,:page,:content)
            """), chunks)
            await db.execute(text("""
                UPDATE documents SET status='ready' WHERE workspace_id=:w AND id=:d
            """), args)
            await db.commit()
        except Exception as exc:
            await db.rollback()
            await db.execute(text("""
                UPDATE documents SET status='failed' WHERE workspace_id=:w AND id=:d
            """), args)
            await db.commit()
            raise HTTPException(503, {"id": str(doc), "error": "Processing failed. Retry or delete."}) from exc
        return await status(db, user, doc)
