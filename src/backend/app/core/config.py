"""Application settings, read from environment variables (and a local .env file).

The variable names are listed in the repository's .env.example. Values are never committed.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["local", "test", "production"]


def _local_env_files() -> tuple[Path, ...]:
    """Return the .env files to read when running outside Docker (repo root, then backend)."""
    here = Path(__file__).resolve()
    candidates = [parent / ".env" for parent in here.parents[2:5]]
    return tuple(path for path in candidates if path.is_file())


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_local_env_files(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # local | test | production. The test clock exists only when APP_ENV=test (PA4 TR2).
    app_env: AppEnv = "local"

    supabase_url: str = ""
    supabase_anon_key: SecretStr = SecretStr("")
    supabase_service_role_key: SecretStr = SecretStr("")
    # Symmetric secret, used only by the local Supabase stack and legacy HS256 projects.
    # Hosted projects with asymmetric signing keys are verified through their JWKS endpoint.
    supabase_jwt_secret: SecretStr = SecretStr("")

    # SQLAlchemy URL, e.g. postgresql+psycopg://user:password@host:5432/postgres
    database_url: SecretStr = SecretStr("")

    # Comma-separated list of allowed browser origins.
    cors_origins: str = ""
    # Optional regular expression for extra origins, e.g. the Vercel preview deployments
    # of the test environment: https://padminton-[a-z0-9-]+\.vercel\.app
    cors_origin_regex: str = ""

    # Business time zone (BR-02, NFR-07). Instants are stored as timestamptz in UTC.
    business_timezone: str = "Asia/Ho_Chi_Minh"

    # Commit deployed on Render; Render sets RENDER_GIT_COMMIT automatically.
    git_commit: str | None = Field(default=None, validation_alias="RENDER_GIT_COMMIT")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def test_clock_enabled(self) -> bool:
        return self.app_env == "test"


@lru_cache
def get_settings() -> Settings:
    return Settings()
