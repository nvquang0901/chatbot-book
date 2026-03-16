"""
Ingestion Schemas - Data models for product ingestion.
Part of Data Ingestion Service.
"""
from pydantic import BaseModel, Field
from typing import List, Optional


class ProductData(BaseModel):
    """
    Unified format for product data from any source.
    Used by all adapters (FileUpload, REST API, Message).
    """
    id: str = Field(..., description="Unique product identifier")
    title: str = Field(..., description="Product title/name")
    desc: str = Field(..., description="Product description (used for embedding)")
    slug: str = Field(default="", description="URL slug for frontend")
    cover_image: Optional[str] = Field(default=None, description="Cover image URL")


class IngestionResult(BaseModel):
    """
    Result returned after ingestion process.
    """
    status: str = Field(..., description="'success' or 'error'")
    products_count: int = Field(..., description="Number of products processed")
    processing_time_ms: float = Field(..., description="Processing time in milliseconds")
    strategy: str = Field(..., description="'FULL_RESET' or 'INCREMENTAL'")
    errors: Optional[List[str]] = Field(default=None, description="List of validation errors if any")
