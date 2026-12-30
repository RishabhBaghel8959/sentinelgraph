from functools import lru_cache

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SENTINELGRAPH_", env_file=".env", extra="ignore")

    env: str = "development"
    log_level: str = "INFO"
    model_path: str = "artifacts/model.joblib"
    max_batch_size: int = 500
    cors_origins: str = "http://localhost:3000"
    database_url: str = "sqlite:///./data/sentinelgraph.db"
    jwt_secret_key: SecretStr | None = None
    jwt_access_token_minutes: int = Field(default=30, ge=5, le=1440)
    jwt_issuer: str = Field(default="sentinelgraph-api", min_length=3, max_length=120)
    drift_threshold: float = Field(default=0.25, gt=0.0, le=10.0)
    drift_window_size: int = Field(default=500, ge=1, le=10000)
    drift_min_samples: int = Field(default=100, ge=1, le=10000)

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and len(value.get_secret_value()) < 32:
            raise ValueError("jwt_secret_key must contain at least 32 characters")
        return value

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
