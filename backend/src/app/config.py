from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Matches docker-compose.yml, so local development needs no database setting.
    database_url: str = "postgresql+asyncpg://app:app@localhost:5432/app"
    # Matches docker-compose.yml. Any S3-compatible storage works.
    s3_endpoint_url: str = "http://localhost:9000"
    s3_region: str = "us-east-1"
    s3_bucket: str = "materials"
    s3_access_key: str = "minioadmin"
    s3_secret_key: SecretStr = SecretStr("minioadmin")
    # Where users open the app. Google sends them back to an address under it.
    app_url: str = "http://localhost:5173"
    # Empty by default so tests and the API client generator run without a .env file.
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    # What pays for writing lessons: API credit, or the Claude plan that Claude Code on
    # this computer is signed in to.
    claude_billing: Literal["api", "plan"] = "api"
    # Only the worker needs it, for "api". Without it, uploads work but lessons can't be
    # written.
    anthropic_api_key: SecretStr = SecretStr("")
