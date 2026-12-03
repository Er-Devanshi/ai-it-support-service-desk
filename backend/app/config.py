"""
ServiceDesk-AI Configuration module.
Loads settings from environment variables and provides centralized configuration.
"""

import os
from typing import List
from pathlib import Path
from dotenv import load_dotenv

# Base directory for the repository
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Load .env file from repository root if it exists
env_path = BASE_DIR / ".env"
if env_path.exists():
    load_dotenv(dotenv_path=env_path)
else:
    load_dotenv()


class Settings:
    # Application settings
    APP_ENV: str = os.getenv("APP_ENV", "development")
    APP_HOST: str = os.getenv("APP_HOST", "127.0.0.1")
    APP_PORT: int = int(os.getenv("APP_PORT", "8000"))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    # CORS origins
    CORS_ORIGINS: List[str] = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:5500,file://*").split(",")
        if origin.strip()
    ]
    # In development, allow wildcard if configured or if origins contain '*'
    ALLOW_ALL_ORIGINS: bool = "*" in os.getenv("CORS_ORIGINS", "*")

    # In-house NLP Configuration
    CLASSIFIER_CONFIDENCE_THRESHOLD: float = float(os.getenv("CLASSIFIER_CONFIDENCE_THRESHOLD", "0.5"))
    RAG_STRONG_MATCH_THRESHOLD: float = float(os.getenv("RAG_STRONG_MATCH_THRESHOLD", "0.20"))

    # Intent Engine Configuration
    # Set USE_INTENT=true to enable the intent routing layer.
    # When False (default), behaviour is identical to the original pipeline.
    USE_INTENT: bool = os.getenv("USE_INTENT", "false").lower() in ("true", "1", "yes")
    # Minimum classifier confidence to handle ticket intents directly
    INTENT_CONFIDENCE_THRESHOLD: float = float(os.getenv("INTENT_CONFIDENCE_THRESHOLD", "0.6"))
    # Maximum token count for a message to be treated as pure small-talk
    INTENT_SHORT_MSG_TOKENS: int = int(os.getenv("INTENT_SHORT_MSG_TOKENS", "6"))
    # Minimum classifier confidence for small-talk (greeting/thanks/goodbye) handlers.
    # Must be lower than INTENT_CONFIDENCE_THRESHOLD because single-word greetings
    # ("Hi" = 0.514, "Hello" = 0.458, "Bye" = 0.581) score below 0.60 with Naive Bayes
    # on this training corpus. Set to 0.35 to block clear misclassifications like
    # "Print job is stuck in queue" (greeting, conf 0.322) while passing canonical greetings.
    # Goodbye scores about 0.37, so 0.35 catches edge cases.
    INTENT_SMALL_TALK_CONFIDENCE_THRESHOLD: float = float(
        os.getenv("INTENT_SMALL_TALK_CONFIDENCE_THRESHOLD", "0.35")
    )


    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{BASE_DIR / 'backend' / 'servicedesk.db'}"
    )

    # JWT Authentication
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "servicedesk-secret-key-change-in-production-2026")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    JWT_EXPIRY_MINUTES: int = int(os.getenv("JWT_EXPIRY_MINUTES", "120"))

    # RAG & Knowledge Base settings
    KNOWLEDGE_BASE_DIR: Path = Path(os.getenv("KNOWLEDGE_BASE_DIR", str(BASE_DIR / "data" / "knowledge_base")))
    BM25_INDEX_PATH: Path = Path(os.getenv("BM25_INDEX_PATH", str(BASE_DIR / "data" / "index" / "bm25_index.json")))
    QUERY_SYNONYMS_PATH: Path = Path(os.getenv("QUERY_SYNONYMS_PATH", str(BASE_DIR / "data" / "config" / "query_synonyms.json")))
    RAG_TOP_K: int = int(os.getenv("RAG_TOP_K", "4"))
    RAG_RELEVANCE_THRESHOLD: float = float(os.getenv("RAG_RELEVANCE_THRESHOLD", "0.30"))
    RAG_CHUNK_SIZE: int = int(os.getenv("RAG_CHUNK_SIZE", "600"))
    RAG_CHUNK_OVERLAP: int = int(os.getenv("RAG_CHUNK_OVERLAP", "80"))
    RAG_ENABLED: bool = os.getenv("RAG_ENABLED", "true").lower() in ("true", "1", "yes")

        # Qwen2.5-3B-Instruct Local Provider
    QWEN_ENABLED: bool = os.getenv("QWEN_ENABLED", "false").lower() in ("true", "1", "yes")
    QWEN_MODEL_PATH: str = os.getenv("QWEN_MODEL_PATH", "")
    QWEN_N_THREADS: int = int(os.getenv("QWEN_N_THREADS", "8"))
    QWEN_N_GPU_LAYERS: int = int(os.getenv("QWEN_N_GPU_LAYERS", "20"))
    QWEN_N_CTX: int = int(os.getenv("QWEN_N_CTX", "2048"))
    QWEN_MAX_TOKENS: int = int(os.getenv("QWEN_MAX_TOKENS", "500"))
    QWEN_TEMPERATURE: float = float(os.getenv("QWEN_TEMPERATURE", "0.3"))
    QWEN_TIMEOUT: int = int(os.getenv("QWEN_TIMEOUT", "30"))


settings = Settings()
