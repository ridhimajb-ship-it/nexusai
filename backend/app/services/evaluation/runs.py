import json
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.services.identity import Principal


class Runs:
    def __init__(self, db: AsyncConnection, user: Principal):
        self.db = db
        self.user = user
        self.workspace = user.workspace_id

    def require_owner(self) -> None:
        if self.user.role != "owner":
            raise HTTPException(403, "Only workspace owners can run benchmarks")

    async def create(self, config: dict) -> UUID:
        self.require_owner()
        run_id = uuid4()
        await self.db.execute(text("""
            INSERT INTO eval_runs(workspace_id,id,creator_id,config)
            VALUES (:w,:r,:u,CAST(:c AS jsonb))
        """), dict(w=self.workspace, r=run_id, u=self.user.user_id, c=json.dumps(config)))
        return run_id

    async def recent(self) -> list[dict]:
        rows = await self.db.execute(text("""
            SELECT id,created_at,finished_at,config,summary,
                   (SELECT count(*) FROM eval_results e
                    WHERE e.workspace_id=:w AND e.run_id=r.id) AS completed
            FROM eval_runs r WHERE workspace_id=:w ORDER BY created_at DESC LIMIT 50
        """), dict(w=self.workspace))
        return [dict(row) for row in rows.mappings()]

    async def read(self, run_id: UUID, lock: bool = False) -> dict:
        params = dict(w=self.workspace, r=run_id)
        statement = """SELECT id,created_at,finished_at,config,summary
                       FROM eval_runs WHERE workspace_id=:w AND id=:r"""
        if lock:
            self.require_owner()
            statement += " FOR UPDATE"
        row = (await self.db.execute(text(statement), params)).mappings().first()
        if not row:
            raise HTTPException(404, "Evaluation unavailable")
        rows = await self.db.execute(text("""
            SELECT result FROM eval_results WHERE workspace_id=:w AND run_id=:r
            ORDER BY case_id,strategy
        """), params)
        failures = await self.db.execute(text("""
            SELECT case_id,strategy,error_type,failed_at FROM eval_failures
            WHERE workspace_id=:w AND run_id=:r ORDER BY attempt DESC
        """), params)
        return dict(row, results=list(rows.scalars()),
                    failures=[dict(f) for f in failures.mappings()])

    async def record_failure(self, run_id: UUID, case_id: str | None,
                             strategy: str | None, error_type: str) -> None:
        self.require_owner()
        await self.db.execute(text("""
            INSERT INTO eval_failures(workspace_id,run_id,case_id,strategy,error_type)
            VALUES (:w,:r,:c,:s,:e)
        """), dict(w=self.workspace, r=run_id, c=case_id, s=strategy, e=error_type))

    async def save(self, run_id: UUID, results: list[dict], summary: dict | None) -> None:
        self.require_owner()
        if results:
            await self.db.execute(text("""
                INSERT INTO eval_results(workspace_id,run_id,case_id,strategy,result)
                VALUES (:w,:r,:q,:s,CAST(:j AS jsonb))
            """), [dict(w=self.workspace, r=run_id, q=row["case_id"], s=row["strategy"],
                        j=json.dumps(row, allow_nan=False)) for row in results])
        if summary is not None:
            await self.db.execute(text("""
                UPDATE eval_runs SET finished_at=now(),summary=CAST(:j AS jsonb)
                WHERE workspace_id=:w AND id=:r AND finished_at IS NULL
            """), dict(w=self.workspace, r=run_id, j=json.dumps(summary, allow_nan=False)))
