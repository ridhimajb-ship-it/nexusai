from typing import ClassVar
from collections.abc import AsyncIterator
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env", extra="ignore", hide_input_in_errors=True
    )
    root: ClassVar[Path] = Path(__file__).resolve().parents[3]
    qdrant_path: Path = root / ".local/qdrant"
    model_path: Path = root / ".local/bge"
    reranker_path: Path = root / ".local/reranker"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.1-flash-lite"
    gemini_enabled: bool = False
    gemini_timeout: int = Field(25, ge=1, le=90)
    chunk_size: int = Field(default=800, ge=64, le=1600)
    chunk_overlap: int = Field(default=120, ge=0)
    max_upload_mb: int = Field(default=20, ge=1, le=50)

    def model_post_init(self, context: object) -> None:
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("Overlap must be smaller than chunk size")
    auth_per_minute: int = Field(60, ge=1, le=600)
    api_per_minute: int = Field(600, ge=1, le=6000)
    database_url: SecretStr
    jwt_secret: SecretStr = Field(min_length=32)
    jwt_expire_minutes: int = Field(default=30, ge=1, le=1440)


settings = Settings()
engine = create_async_engine(settings.database_url.get_secret_value(), hide_parameters=True, pool_pre_ping=True, pool_timeout=10,
                             connect_args={"timeout": 5})


async def connection() -> AsyncIterator[AsyncConnection]:
    async with engine.connect() as conn:
        yield conn
        await conn.commit()
