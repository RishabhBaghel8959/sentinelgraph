from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SENTINELGRAPH_", env_file=".env", extra="ignore")

    env: str = "development"
    log_level: str = "INFO"
    api_key: str | None = None
    model_path: str = "artifacts/model.joblib"
    max_batch_size: int = 500
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
