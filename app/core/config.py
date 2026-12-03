from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "FinRecon AI"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    DATABASE_URL: str

    # Fintech API integration
    FINTECH_API_BASE_URL: str = "http://localhost:9000"
    FINTECH_API_TOKEN: str | None = None
    FINTECH_TRANSACTIONS_PATH: str = "/api/v1/transactions"

    FINTECH_API_TIMEOUT: float = 10.0
    FINTECH_API_MAX_RETRIES: int = 3
    FINTECH_API_RETRY_DELAY: float = 0.5
    FINTECH_API_PAGE_SIZE: int = 100
    FINTECH_API_MAX_PAGES: int = 1000

    FINTECH_SOURCE_SYSTEM: str = "fintech_app"
    

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore", 
    )

@lru_cache
def get_settings() -> Settings:
    return Settings()

settings = get_settings()