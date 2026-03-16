"""
Product Ingestion Service - Core processing logic.
Part of Data Ingestion Service.

Handles validation and ingestion of products into Vector Database.
"""
import time
from typing import List
from app.models.ingestion_schemas import ProductData, IngestionResult
from app.services.vector_store import vector_store


class ProductIngestionService:
    """
    Core service for product ingestion.
    
    Receives List[ProductData] from any adapter and processes it.
    Supports multiple strategies: FULL_RESET, INCREMENTAL.
    """
    
    def __init__(self):
        self.vector_store = vector_store
    
    def ingest(
        self, 
        products: List[ProductData], 
        strategy: str = "FULL_RESET"
    ) -> IngestionResult:
        """
        Main entry point for ingestion.
        
        Args:
            products: List of products to ingest
            strategy: "FULL_RESET" or "INCREMENTAL"
            
        Returns:
            IngestionResult with stats
        """
        start_time = time.time()
        
        # 1. Validate
        errors = self._validate(products)
        if errors:
            return IngestionResult(
                status="error",
                products_count=0,
                processing_time_ms=0,
                strategy=strategy,
                errors=errors
            )
        
        # 2. Process based on strategy
        if strategy == "FULL_RESET":
            count = self._full_reset(products)
        else:
            # INCREMENTAL - to be implemented
            count = self._full_reset(products)  # Fallback to full reset for now
        
        # 3. Calculate processing time
        processing_time_ms = (time.time() - start_time) * 1000
        
        return IngestionResult(
            status="success",
            products_count=count,
            processing_time_ms=round(processing_time_ms, 2),
            strategy=strategy
        )
    
    def _validate(self, products: List[ProductData]) -> List[str]:
        """
        Validate products before ingestion.
        
        Returns:
            List of error messages (empty if valid)
        """
        errors = []
        seen_ids = set()
        
        for i, product in enumerate(products):
            # Check for empty id
            if not product.id or not product.id.strip():
                errors.append(f"Product {i}: id is empty")
            
            # Check for duplicate id
            if product.id in seen_ids:
                errors.append(f"Product {i}: duplicate id '{product.id}'")
            seen_ids.add(product.id)
            
            # Check for empty title
            if not product.title or not product.title.strip():
                errors.append(f"Product {i}: title is empty")
        
        return errors
    
    def _full_reset(self, products: List[ProductData]) -> int:
        """
        Full reset strategy: Delete all → Re-ingest.
        
        Returns:
            Number of products ingested
        """
        # 1. Delete existing collection
        self.vector_store.delete_all()
        
        # 2. Ensure collection exists
        self.vector_store.ensure_collection()
        
        # 3. Prepare documents for ingestion
        documents = [
            {
                "id": p.id,
                "title": p.title,
                "desc": p.desc,
                "slug": p.slug,
                "cover_image": p.cover_image
            }
            for p in products
        ]
        
        # 4. Upsert to vector store
        count = self.vector_store.upsert_documents(documents)
        
        return count


# Singleton instance
ingestion_service = ProductIngestionService()
