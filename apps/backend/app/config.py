from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CS_", env_file=".env")

    database_url: str = "postgresql+psycopg://cloudsentinel:cloudsentinel@localhost:5432/cloudsentinel"
    # Required to create repositories / API keys. Leave empty to disable the admin endpoints.
    admin_token: str = ""
    cors_origins: list[str] = ["http://localhost:5173"]


settings = Settings()
