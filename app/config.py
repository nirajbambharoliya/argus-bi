import re
from functools import lru_cache
from typing import Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "argus-bi"
    debug: bool = False

    database_url: str = "postgresql+asyncpg://bi_user:bi_password@localhost:5432/bi_db"
    redis_url: str = "redis://localhost:6379/0"

    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    tavily_api_key: Optional[str] = None

    sec_user_agent: str = "argus-bi research-bot contact@example.com"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        url = value.strip()
        if url.startswith("postgresql://"):
            url = "postgresql+asyncpg://" + url.removeprefix("postgresql://")
        url = url.replace("sslmode=require", "ssl=require")
        url = url.replace("&channel_binding=require", "")
        url = url.replace("channel_binding=require&", "")
        # DDL (CREATE EXTENSION, create_all) fails on Neon pooler endpoints.
        if "neon.tech" in url:
            url = url.replace("-pooler", "")
        return url

    @field_validator("redis_url", mode="before")
    @classmethod
    def normalize_redis_url(cls, value: str) -> str:
        url = value.strip()
        match = re.search(r"rediss?://\S+", url)
        if match:
            url = match.group(0)
        if url.startswith("redis://") and "upstash.io" in url:
            url = "rediss://" + url.removeprefix("redis://")
        return url

    @property
    def database_url_sync(self) -> str:
        url = self.database_url.replace("postgresql+asyncpg", "postgresql+psycopg", 1)
        return url.replace("ssl=require", "sslmode=require")

    @property
    def has_llm(self) -> bool:
        return bool(self.openai_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
