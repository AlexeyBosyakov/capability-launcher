from pathlib import Path
from typing import Annotated, Any, ClassVar, Self

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class AbstractSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", frozen=True)

    _instance: ClassVar[Self | None] = None

    @classmethod
    def setup(cls) -> Self:
        if not cls._instance:
            cls._instance = cls()
        return cls._instance


class PostgresConfig(AbstractSettings):
    model_config = SettingsConfigDict(env_prefix="postgres_")
    db_host: str
    db_name: str
    db_user: str
    db_password: str
    db_port: int = 5432


class ServiceSettings(AbstractSettings):
    log_level: str = "INFO"
    host: str = "localhost"
    port: int = 8000
    debug: bool = False
    data_dir: Path = Path("data")
    max_concurrent_runs: int = Field(default=4, gt=0)
    run_timeout_seconds: int = Field(default=60, gt=0)
    env_build_timeout_seconds: int = Field(default=900, gt=0)
    max_concurrent_builds: int = Field(default=2, gt=0)
    postgres: PostgresConfig = Field(default_factory=PostgresConfig)
    # Comma-separated in the environment: ALLOWED_ORIGINS=http://localhost:5173,http://localhost:8080
    allowed_origins: Annotated[list[str], NoDecode] = ["*"]

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: Any) -> Any:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value
