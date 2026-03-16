from dotenv import load_dotenv
from typing import Optional
import os

load_dotenv()

class Settings:
    PROJECT_NAME: str = os.getenv("PROJECT_NAME", os.getenv("APP_NAME", "AI Chatbot"))
    API_V1_STR: str = "/api/v1/chatbot-ai"
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL")
    
    # Database (Phase 7)
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql+asyncpg://chatbot:chatbot_secret@localhost:5432/chatbot_db"
    )
    
    # Qdrant Vector Database (Phase 8)
    QDRANT_HOST: str = os.getenv("QDRANT_HOST", "localhost")
    QDRANT_PORT: int = int(os.getenv("QDRANT_PORT", "6333"))
    QDRANT_API_KEY: str = os.getenv("QDRANT_API_KEY", "")  # Optional: API key for authentication
    QDRANT_COLLECTION: str = os.getenv("QDRANT_COLLECTION", "products")
    
    _max_tokens = os.getenv("OPENAI_MAX_TOKENS", os.getenv("MAX_OUTPUT_TOKENS"))
    MAX_OUTPUT_TOKENS: Optional[int] = int(_max_tokens) if _max_tokens else None

    # OpenAI Embedding (Phase 8)
    OPENAI_EMBEDDING_MODEL: str = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-large")

settings = Settings()