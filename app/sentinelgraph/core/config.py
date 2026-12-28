from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SENTINELGRAPH_", env_file=".env", extra="ignore")

    env: str = "development"
    log_level: str = "INFO"
    api_key: str | None = None
    model_path: str = "artifacts/model.joblib"
    max_batch_size: int = 500
    cors_origins: str = "http://localhost:3000"
    drift_threshold: float = Field(default=0.25, gt=0.0, le=10.0)
    drift_window_size: int = Field(default=500, ge=1, le=10000)
    drift_min_samples: int = Field(default=100, ge=1, le=10000)

    @model_validator(mode="after")
    def validate_drift_window(self) -> "Settings":
        if self.drift_min_samples > self.drift_window_size:
            raise ValueError("drift_min_samples cannot exceed drift_window_size")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
