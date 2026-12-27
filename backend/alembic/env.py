import asyncio
from alembic import context
from sqlalchemy import Connection
from app.core.db import engine


def migrate(conn: Connection) -> None:
    context.configure(connection=conn)
    with context.begin_transaction():
        context.run_migrations()


async def run() -> None:
    async with engine.connect() as conn:
        await conn.run_sync(migrate)
    await engine.dispose()


asyncio.run(run())
