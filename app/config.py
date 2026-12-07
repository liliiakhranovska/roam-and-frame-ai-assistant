from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    jwt_public_key: str  # required, no default
    anthropic_model: str = "claude-haiku-5-5"
    catalog_mcp_url: str = "http://localhost:8084/mcp"
    customer_mcp_url: str = "http://localhost:8085/mcp"
    cart_mcp_url: str = "http://localhost:8086/mcp"
    order_mcp_url: str = "http://localhost:8088/mcp"
    server_port: int = 8091
    request_timeout_seconds: float = 60
    database_url: str = "postgresql+asyncpg://assistant_svc:assistant@localhost:5433/assistant"
    history_max_turns: int = 10
    history_max_chars: int = 20000
    log_level: str = "INFO"

settings = Settings()