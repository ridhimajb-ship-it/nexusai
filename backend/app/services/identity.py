from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field, SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from starlette.concurrency import run_in_threadpool

from app.core.db import connection, settings

hasher = PasswordHasher()
dummy = hasher.hash(uuid4().hex)


class Credentials(BaseModel, extra="forbid"):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=256)


class Principal(BaseModel):
    user_id: UUID
    workspace_id: UUID
    role: str


def token(user: UUID, workspace: UUID) -> dict[str, str]:
    now = datetime.now(timezone.utc)
    claims = dict(sub=str(user), wid=str(workspace), iat=now,
                  exp=now + timedelta(minutes=settings.jwt_expire_minutes))
    return {"access_token": jwt.encode(claims, settings.jwt_secret.get_secret_value(),
                                       algorithm="HS256"), "token_type": "bearer"}


async def register(body: Credentials, conn: AsyncConnection) -> dict[str, str]:
    user, workspace = uuid4(), uuid4()
    digest = await run_in_threadpool(hasher.hash, body.password.get_secret_value())
    created = await conn.scalar(text("""
        INSERT INTO users(id,email,digest) VALUES (:u,:email,:digest)
        ON CONFLICT(email) DO NOTHING RETURNING id
    """), dict(u=user, email=body.email.casefold(), digest=digest))
    if not created:
        raise HTTPException(409, "Email already registered")
    await conn.execute(text("INSERT INTO workspaces(id) VALUES (:w)"), dict(w=workspace))
    await conn.execute(text("""
        INSERT INTO memberships(user_id,workspace_id,role) VALUES (:u,:w,'owner')
    """), dict(u=user, w=workspace))
    return token(user, workspace)


async def login(body: Credentials, conn: AsyncConnection) -> dict[str, str]:
    row = (await conn.execute(text("""
        SELECT u.id,u.digest,m.workspace_id FROM users u
        JOIN memberships m ON m.user_id=u.id WHERE u.email=:email
    """), dict(email=body.email.casefold()))).first()
    try:
        await run_in_threadpool(hasher.verify, row.digest if row else dummy,
                                body.password.get_secret_value())
    except VerifyMismatchError:
        raise HTTPException(401, "Invalid credentials") from None
    if not row:
        raise HTTPException(401, "Invalid credentials")
    return token(row.id, row.workspace_id)


async def current(auth: HTTPAuthorizationCredentials = Depends(HTTPBearer()),
                  conn: AsyncConnection = Depends(connection)) -> Principal:
    try:
        claims = jwt.decode(auth.credentials, settings.jwt_secret.get_secret_value(),
                            algorithms=["HS256"], options={"require": ["sub","wid","exp","iat"]})
        user, workspace = UUID(claims["sub"]), UUID(str(claims["wid"]))
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(401, "Invalid token") from None
    role = await conn.scalar(text("""
        SELECT role FROM memberships WHERE user_id=:u AND workspace_id=:w FOR SHARE
    """), dict(u=user, w=workspace))
    if not role:
        raise HTTPException(401, "Membership unavailable")
    return Principal(user_id=user, workspace_id=workspace, role=role)
