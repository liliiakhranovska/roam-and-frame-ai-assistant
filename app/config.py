from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    jwt_public_key: str  # required, no default
    anthropic_model: str = "claude-haiku-5-5"
    mcp_url: str = "http://localhost:8090/mcp"
    server_port: int = 8091
    request_timeout_seconds: float = 60


settings = Settings()