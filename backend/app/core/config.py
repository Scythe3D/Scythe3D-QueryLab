from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="QUERYLAB_", env_file=".env", extra="ignore")

    backend_host: str = "127.0.0.1"
    backend_port: int = 8020
    data_directory: Path = Path(__file__).resolve().parents[2] / "data"
    frontend_dist: Path = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    max_sql_chars: int = 100_000
    max_result_rows: int = 5_000
    max_result_bytes: int = 4_000_000
    max_preview_rows: int = 100
    max_schema_objects: int = 500
    query_timeout_seconds: float = 5.0
    history_limit: int = 500
    cors_origins: str = "http://127.0.0.1:5175,http://localhost:5175"
    cookie_secure: bool = False
    session_ttl_days: int = 30
    # Storage quotas (0 disables the corresponding limit)
    max_databases_per_user: int = 25
    max_user_storage_bytes: int = 500 * 1024 * 1024
    max_total_storage_bytes: int = 2 * 1024 * 1024 * 1024
    max_import_size_bytes: int = 500 * 1024 * 1024
    tmp_max_age_hours: float = 24.0
    backup_max_age_days: int = 30
    max_backups_per_database: int = 10
    # Rate limits (0 disables)
    query_rate_limit_per_hour: int = 300
    database_rate_limit_per_hour: int = 60
    auth_rate_limit: int = 10
    auth_rate_window_seconds: int = 300


@lru_cache
def get_settings() -> Settings:
    return Settings()
