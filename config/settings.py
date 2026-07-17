"""
config/settings.py - Configuración centralizada con Pydantic
"""
from pydantic_settings import BaseSettings
from pydantic import Field
from pathlib import Path


class Settings(BaseSettings):
    # PostgreSQL
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "cineagent"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "cineagent123"
    DATABASE_URL: str = "postgresql+asyncpg://postgres:cineagent123@localhost:5432/cineagent"

    # Ollama
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_LLM_MODEL: str = "llama3"
    OLLAMA_EMBED_MODEL: str = "nomic-embed-text"

    # FastAPI
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    APP_SECRET_KEY: str = "cambia_esto_en_produccion"

    # Scheduler
    SCRAPE_INTERVAL_MINUTES: int = 60
    EMBED_INTERVAL_MINUTES: int = 30
    CLEANUP_INTERVAL_HOURS: int = 24

    # Scraping
    REQUEST_DELAY_SECONDS: float = 2.0
    MAX_ITEMS_PER_RUN: int = 20
    REQUEST_TIMEOUT: int = 30

    # Embeddings
    EMBEDDING_DIMENSIONS: int = 768
    SIMILARITY_THRESHOLD: float = 0.75

    # App
    APP_NAME: str = "CineAgent"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/cineagent.log"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()

# Crear directorio de logs si no existe
Path("logs").mkdir(exist_ok=True)
