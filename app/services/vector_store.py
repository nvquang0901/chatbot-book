"""
Vector Store Service - Qdrant wrapper.
Phase 8: RAG Integration

Provides vector storage and semantic search using Qdrant.
"""
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, 
    VectorParams, 
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue
)
from typing import List, Dict, Optional
from app.config import settings
from app.services.embedding_service import embedding_service


class VectorStore:
    """
    Vector store using Qdrant for semantic search.
    
    Collection schema:
    - id: int (hash of product_id)
    - vector: List[float] (1536 dimensions)
    - payload: {product_id, title, desc, slug, cover_image}
    """
    
    def __init__(self):
        # Build client config with optional API key
        client_config = {
            "host": settings.QDRANT_HOST,
            "port": settings.QDRANT_PORT,
            "https": False,  # Force HTTP for internal container connection
        }
        
        # Add API key if provided (for Qdrant Cloud or secured instances)
        if settings.QDRANT_API_KEY:
            client_config["api_key"] = settings.QDRANT_API_KEY
            # If using API Key (likely Cloud), we might want HTTPS, 
            # but for this specific local Docker error, we force False.
            # Ideally: "https": settings.QDRANT_API_KEY is not None and len(settings.QDRANT_API_KEY) > 0
        
        self.client = QdrantClient(**client_config)
        self.collection = settings.QDRANT_COLLECTION
        self.vector_size = embedding_service.dimensions
    
    def ensure_collection(self) -> bool:
        """
        Create collection if it doesn't exist.
        
        Returns:
            True if collection was created, False if already exists
        """
        collections = self.client.get_collections().collections
        exists = any(c.name == self.collection for c in collections)
        
        if not exists:
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE
                )
            )
            print(f"✅ Created collection: {self.collection}")
            return True
        
        print(f"ℹ️ Collection already exists: {self.collection}")
        return False
    
    def upsert_documents(self, documents: List[Dict]) -> int:
        """
        Insert or update documents in the vector store.
        
        Args:
            documents: List of dicts with keys: id, title, desc, slug, cover_image
            
        Returns:
            Number of documents upserted
        """
        if not documents:
            return 0
        
        # Combine fields for embedding
        texts = [
            f"{doc['title']} {doc['desc']}"
            for doc in documents
        ]
        
        # Generate embeddings in batch
        print(f"🔄 Embedding {len(texts)} documents...")
        embeddings = embedding_service.embed_batch(texts)
        
        # Create points for Qdrant
        points = []
        for doc, embedding in zip(documents, embeddings):
            # Convert string ID to int (Qdrant requires int or UUID)
            point_id = abs(hash(doc["id"])) % (10**12)
            
            points.append(PointStruct(
                id=point_id,
                vector=embedding,
                payload={
                    "product_id": doc["id"],
                    "title": doc["title"],
                    "desc": doc["desc"],
                    "slug": doc.get("slug", ""),
                    "cover_image": doc.get("cover_image")
                }
            ))
        
        # Upsert to Qdrant
        self.client.upsert(
            collection_name=self.collection,
            points=points
        )
        
        print(f"✅ Upserted {len(points)} documents")
        return len(points)
    
    def search(
        self, 
        query: str, 
        limit: int = 5,
        score_threshold: float = 0.25  # Balanced: filters irrelevant, keeps related
    ) -> List[Dict]:
        """
        Semantic search for similar documents.
        
        Args:
            query: Search query text
            limit: Maximum number of results
            score_threshold: Minimum similarity score (0-1)
            
        Returns:
            List of matching documents with scores
        """
        # Embed the query
        query_vector = embedding_service.embed_text(query)
        
        # Search in Qdrant using query_points (qdrant-client 1.7+)
        results = self.client.query_points(
            collection_name=self.collection,
            query=query_vector,
            limit=limit,
            score_threshold=score_threshold
        )
        
        # Format results
        return [
            {
                "id": hit.payload["product_id"],
                "title": hit.payload["title"],
                "desc": hit.payload["desc"],
                "slug": hit.payload.get("slug", ""),
                "cover_image": hit.payload.get("cover_image"),
                "score": round(hit.score, 4)
            }
            for hit in results.points
        ]
    
    def delete_all(self) -> bool:
        """Delete the entire collection (for reset)."""
        try:
            self.client.delete_collection(self.collection)
            print(f"🗑️ Deleted collection: {self.collection}")
            return True
        except Exception:
            return False
    
    def get_stats(self) -> Dict:
        """Get collection statistics."""
        try:
            info = self.client.get_collection(self.collection)
            return {
                "collection": self.collection,
                "points_count": info.points_count,
                "status": str(info.status)
            }
        except Exception as e:
            return {"error": str(e)}


# Singleton instance
vector_store = VectorStore()
