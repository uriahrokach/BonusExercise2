from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Matches docker-compose.yml, so local development needs no database setting.
    database_url: str = "postgresql+asyncpg://app:app@localhost:5432/app"
    # Where users open the app. Google sends them back to an address under it.
    app_url: str = "http://localhost:5173"
    # Empty by default so tests and the API client generator run without a .env file.
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
