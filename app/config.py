from functools import lru_cache
from typing import Optional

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

    @property
    def database_url_sync(self) -> str:
        return self.database_url.replace(
            "postgresql+asyncpg", "postgresql+psycopg", 1
        )

    @property
    def has_llm(self) -> bool:
        return bool(self.openai_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
