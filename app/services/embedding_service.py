"""
Embedding Service - OpenAI Embeddings wrapper.
Phase 8: RAG Integration

Provides text embedding functionality using OpenAI's embedding models.
"""
from openai import OpenAI
from typing import List
from app.config import settings


class EmbeddingService:
    """
    Service for generating text embeddings using OpenAI API.
    
    Uses text-embedding-3-small by default (1536 dimensions).
    """
    
    # Embedding dimensions for different models
    MODEL_DIMENSIONS = {
        "text-embedding-3-small": 1536,
        "text-embedding-3-large": 3072,
        "text-embedding-ada-002": 1536
    }
    
    def __init__(self):
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.OPENAI_EMBEDDING_MODEL
    
    @property
    def dimensions(self) -> int:
        """Get vector dimensions for current model."""
        return self.MODEL_DIMENSIONS.get(self.model, 1536)
    
    def embed_text(self, text: str) -> List[float]:
        """
        Embed a single text string.
        
        Args:
            text: Text to embed
            
        Returns:
            List of floats (embedding vector)
        """
        response = self.client.embeddings.create(
            model=self.model,
            input=text
        )
        return response.data[0].embedding
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Embed multiple texts in a single API call.
        More efficient than calling embed_text() multiple times.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of embedding vectors
        """
        if not texts:
            return []
        
        response = self.client.embeddings.create(
            model=self.model,
            input=texts
        )
        return [item.embedding for item in response.data]


# Singleton instance
embedding_service = EmbeddingService()
