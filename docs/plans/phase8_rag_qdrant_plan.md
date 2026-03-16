# Phase 8: Vector Database + RAG Integration

Tích hợp **Qdrant** làm vector database và xây dựng **RAG (Retrieval Augmented Generation)** pipeline để thay thế keyword-based search hiện tại bằng semantic search.

## Mục tiêu

- Sử dụng Qdrant làm vector database
- Sử dụng OpenAI Embeddings (`text-embedding-3-small`)
- Thay thế keyword search bằng semantic search
- Quy mô: < 1000 sản phẩm

## Phạm vi

### Trong Phase 8
- ✅ Qdrant setup (Docker)
- ✅ OpenAI embeddings integration  
- ✅ Migrate `products.yml` to vector store
- ✅ Replace keyword search với semantic search

### Ngoài phạm vi (Phase 9+)
- ❌ PDF upload & processing
- ❌ Video transcript indexing
- ❌ API endpoints riêng cho documents

---

## Các bước triển khai

### Bước 1: Infrastructure - Docker Compose

Thêm Qdrant service vào `docker-compose.yml`:

```yaml
# Thêm sau postgres service:

  # Qdrant Vector Database (Phase 8)
  qdrant:
    image: qdrant/qdrant:latest
    container_name: chatbot_qdrant
    restart: unless-stopped
    ports:
      - "${QDRANT_PORT:-6333}:6333"
      - "6334:6334"
    volumes:
      - qdrant_data:/qdrant/storage
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:6333/readyz"]
      interval: 10s
      timeout: 5s
      retries: 5
```

Cập nhật API service để kết nối Qdrant:
```yaml
  api:
    environment:
      # ... existing vars
      - QDRANT_HOST=qdrant
      - QDRANT_PORT=6333
    depends_on:
      # ... existing
      qdrant:
        condition: service_healthy
```

Thêm volume:
```yaml
volumes:
  postgres_data:
  qdrant_data:
```

---

### Bước 2: Dependencies

Thêm vào `requirements.txt`:

```
# Vector Database & RAG (Phase 8)
qdrant-client>=1.7.0
tiktoken>=0.5.0
```

---

### Bước 3: Configuration

Thêm vào `app/config.py`:

```python
# Qdrant Vector Database (Phase 8)
QDRANT_HOST: str = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT: int = int(os.getenv("QDRANT_PORT", "6333"))
QDRANT_COLLECTION: str = os.getenv("QDRANT_COLLECTION", "products")

# OpenAI Embedding (Phase 8)
OPENAI_EMBEDDING_MODEL: str = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
```

---

### Bước 4: Embedding Service

Tạo file mới `app/services/embedding_service.py`:

```python
from openai import OpenAI
from typing import List
from app.config import settings

class EmbeddingService:
    def __init__(self):
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.OPENAI_EMBEDDING_MODEL
    
    def embed_text(self, text: str) -> List[float]:
        """Embed single text, returns 1536-dim vector."""
        response = self.client.embeddings.create(
            model=self.model,
            input=text
        )
        return response.data[0].embedding
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Embed multiple texts."""
        response = self.client.embeddings.create(
            model=self.model,
            input=texts
        )
        return [item.embedding for item in response.data]

embedding_service = EmbeddingService()
```

---

### Bước 5: Vector Store Service

Tạo file mới `app/services/vector_store.py`:

```python
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from typing import List, Dict, Optional
from app.config import settings
from app.services.embedding_service import embedding_service

class VectorStore:
    VECTOR_SIZE = 1536  # text-embedding-3-small dimension
    
    def __init__(self):
        self.client = QdrantClient(
            host=settings.QDRANT_HOST,
            port=settings.QDRANT_PORT
        )
        self.collection = settings.QDRANT_COLLECTION
    
    def ensure_collection(self):
        """Create collection if not exists."""
        collections = self.client.get_collections().collections
        if not any(c.name == self.collection for c in collections):
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(
                    size=self.VECTOR_SIZE,
                    distance=Distance.COSINE
                )
            )
    
    def upsert_documents(self, documents: List[Dict]):
        """
        Insert/update documents.
        Each doc: {"id": str, "title": str, "desc": str, "content": str}
        """
        points = []
        texts = [f"{d['title']} {d['desc']} {d['content']}" for d in documents]
        embeddings = embedding_service.embed_batch(texts)
        
        for doc, embedding in zip(documents, embeddings):
            points.append(PointStruct(
                id=hash(doc["id"]) % (10**12),  # Convert string ID to int
                vector=embedding,
                payload={
                    "product_id": doc["id"],
                    "title": doc["title"],
                    "desc": doc["desc"],
                    "content": doc["content"]
                }
            ))
        
        self.client.upsert(
            collection_name=self.collection,
            points=points
        )
    
    def search(self, query: str, limit: int = 5) -> List[Dict]:
        """Semantic search, returns top-k results."""
        query_vector = embedding_service.embed_text(query)
        
        results = self.client.search(
            collection_name=self.collection,
            query_vector=query_vector,
            limit=limit
        )
        
        return [{
            "id": hit.payload["product_id"],
            "title": hit.payload["title"],
            "desc": hit.payload["desc"],
            "score": hit.score
        } for hit in results]

vector_store = VectorStore()
```

---

### Bước 6: Ingestion Script

Tạo file `scripts/ingest_products.py`:

```python
"""
Script to ingest products.yml into Qdrant vector store.
Usage: python scripts/ingest_products.py
"""
import sys
sys.path.insert(0, '.')

from app.services.data_loader import data_loader
from app.services.vector_store import vector_store

def main():
    print("🚀 Starting product ingestion...")
    
    # Ensure collection exists
    vector_store.ensure_collection()
    print("✅ Collection ready")
    
    # Load products from YAML
    products = data_loader.get_products()
    print(f"📦 Found {len(products)} products")
    
    # Prepare documents
    documents = []
    for product_id, data in products.items():
        documents.append({
            "id": product_id,
            "title": data.get("title", ""),
            "desc": data.get("desc", ""),
            "content": data.get("content", "")
        })
    
    # Ingest into vector store
    vector_store.upsert_documents(documents)
    print(f"✅ Ingested {len(documents)} products into Qdrant")

if __name__ == "__main__":
    main()
```

---

### Bước 7: Update tools.py

Thay đổi `search_products()` và `smart_search_for_prefetch()` để sử dụng vector search:

```python
# Trong app/services/tools.py

from app.services.vector_store import vector_store

def search_products(query: str, category: Optional[str] = None) -> List[Dict]:
    """
    Search products using semantic search.
    """
    results = vector_store.search(query, limit=5)
    return results

def smart_search_for_prefetch(
    user_message: str, 
    exclude_product_id: Optional[str] = None,
    max_results: int = 3
) -> List[Dict]:
    """
    Semantic search for pre-fetch architecture.
    """
    results = vector_store.search(user_message, limit=max_results + 1)
    
    # Exclude current product if specified
    if exclude_product_id:
        results = [r for r in results if r["id"] != exclude_product_id]
    
    return results[:max_results]
```

---

## Kiểm tra

### 1. Khởi động services
```bash
docker compose up -d
```

### 2. Chạy ingestion script
```bash
python scripts/ingest_products.py
```

### 3. Test semantic search
```bash
# Test qua Qdrant API trực tiếp
curl http://localhost:6333/collections/products
```

### 4. Test chat với RAG
- Query: "Tôi muốn học về trí tuệ nhân tạo"  
- Expected: Gợi ý "Deep Learning & Neural Networks"

---

## So sánh Keyword vs Vector Search

| Query | Keyword Search | Vector Search |
|-------|----------------|---------------|
| "ML" | ❌ No match | ✅ Deep Learning |
| "AI" | ❌ No match | ✅ Deep Learning |
| "học máy" | ❌ No match | ✅ Data Science, Deep Learning |
| "lập trình web" | ✅ Match | ✅ Match + related courses |
