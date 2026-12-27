from fastapi.responses import StreamingResponse
from app.services.retrieval import search
from app.services.evaluation import benchmark
from app.services.evaluation.runs import Runs
from app.services.llm import dialogue
import asyncio
from fastapi import UploadFile
from app.services.embeddings.index import Index
from app.services.ingestion import documents
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, Depends
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncConnection

import logging
from sqlalchemy.exc import DBAPIError, TimeoutError as PoolTimeout
from app.core.admission import Admission
from app.core.db import connection, engine
from app.services import identity, bases, workspace


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.index = Index()
    app.state.writer = asyncio.Lock()
    app.state.eval_lock = asyncio.Lock()
    app.state.corpus = None
    try:
        yield
    finally:
        if app.state.corpus:
            app.state.corpus.close()
        app.state.index.clear_sparse()
        app.state.index.client.close()
        await engine.dispose()


app = FastAPI(title="NexusAI", lifespan=lifespan)
app.add_middleware(Admission)


@app.exception_handler(DBAPIError)
@app.exception_handler(PoolTimeout)
@app.exception_handler(OSError)
@app.exception_handler(TimeoutError)
async def storage_error(request, exc):
    logging.getLogger("nexus.storage").error("storage_failure type=%s", type(exc).__name__)
    return JSONResponse({"detail": "Storage unavailable. Check service status before retrying."}, 503)


DB = Annotated[AsyncConnection, Depends(connection)]
User = Annotated[identity.Principal, Depends(identity.current)]


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    return JSONResponse({"detail": "Invalid request fields"}, status_code=422)


@app.post("/auth/register", status_code=201)
async def register(body: identity.Credentials, db: DB):
    return await identity.register(body, db)


@app.post("/auth/login")
async def login(body: identity.Credentials, db: DB):
    return await identity.login(body, db)


@app.get("/me")
async def me(user: User):
    return user


@app.post("/knowledge-bases", status_code=201)
async def create(body: bases.NewBase, user: User, db: DB):
    return await bases.create(body, user, db)


@app.get("/knowledge-bases/{base_id}")
async def read(base_id: UUID, user: User, db: DB):
    return await bases.read(base_id, user, db)


@app.post("/knowledge-bases/{base_id}/documents", status_code=201)
async def upload(base_id: UUID, file: UploadFile, user: User, db: DB):
    doc, parts = await documents.upload(db, user, base_id, file)
    return await documents.process(db, user, doc, app.state.index, app.state.writer, parts=parts)


@app.get("/documents/{doc}")
async def document_status(doc: UUID, user: User, db: DB):
    return await documents.status(db, user, doc)


@app.post("/documents/{doc}/reindex")
async def reindex(doc: UUID, user: User, db: DB):
    return await documents.process(db, user, doc, app.state.index, app.state.writer)


@app.delete("/documents/{doc}")
async def delete(doc: UUID, user: User, db: DB):
    return await documents.process(db, user, doc, app.state.index, app.state.writer, delete=True)

@app.post("/knowledge-bases/{base_id}/retrieve")
async def retrieve(base_id: UUID, body: search.Query, user: User, db: DB):
    return await search.retrieve(db, user, base_id, body, app.state)


@app.post("/knowledge-bases/{base_id}/compare")
async def compare(base_id: UUID, body: search.Query, user: User, db: DB):
    return await search.retrieve(db, user, base_id, body, app.state, compare=True)


@app.post("/knowledge-bases/{base_id}/chat")
async def ask(base_id: UUID, body: dialogue.Chat, user: User, db: DB, stream: bool = False):
    result = await dialogue.chat(db, user, base_id, body, app.state)
    if stream:
        return StreamingResponse(dialogue.events(result), media_type="text/event-stream",
                                 headers={"Cache-Control":"no-store", "X-Accel-Buffering":"no"})
    return result


@app.get("/knowledge-bases/{base_id}/conversations/{conversation}")
async def turns(base_id: UUID, conversation: UUID, user: User, db: DB):
    return await dialogue.history(db, user, base_id, conversation)


@app.get("/workspace")
async def overview(user: User, db: DB) -> workspace.Workspace:
    return await workspace.overview(db, user)


@app.get("/evaluations")
async def evaluations(user: User, db: DB):
    return await Runs(db, user).recent()


@app.post("/evaluations", status_code=201)
async def create_evaluation(body: benchmark.Options, user: User, db: DB):
    repo = Runs(db, user)
    run_id = await repo.create(benchmark.config(body))
    return await repo.read(run_id)


@app.get("/evaluations/{run_id}")
async def evaluation(run_id: UUID, user: User, db: DB):
    return await Runs(db, user).read(run_id)


@app.post("/evaluations/{run_id}/resume")
async def resume_evaluation(run_id: UUID, user: User, db: DB):
    return await benchmark.advance(db, user, run_id, app.state)
