from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CASHANDO_", env_file=".env", extra="ignore")

    env: str = "development"
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    database_url: str = "postgresql+psycopg://cashando:cashando@localhost:5432/cashando"
    redis_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    temp_storage_path: Path = Path("/data/temporary")
    secret_key: str = "development-only"
    frontend_origin: str = "http://localhost:5173"


@lru_cache

def get_settings() -> Settings:
    return Settings()
