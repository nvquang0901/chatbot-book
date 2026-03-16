#!/usr/bin/env python3
"""
Product Ingestion Script
Phase 8: RAG Integration

Loads products from products.yml and ingests them into Qdrant vector store.

Usage:
    python scripts/ingest_products.py
    python scripts/ingest_products.py --reset  # Delete and recreate collection
"""
import sys
import argparse

# Add project root to path
sys.path.insert(0, '.')

from app.services.data_loader import data_loader
from app.services.vector_store import vector_store


def main():
    parser = argparse.ArgumentParser(description='Ingest products into Qdrant')
    parser.add_argument('--reset', action='store_true', 
                       help='Delete existing collection and recreate')
    args = parser.parse_args()
    
    print("🚀 Starting product ingestion...")
    print("=" * 50)
    
    # Reset if requested
    if args.reset:
        print("\n🗑️ Resetting collection...")
        vector_store.delete_all()
    
    # Ensure collection exists
    print("\n📦 Ensuring collection exists...")
    vector_store.ensure_collection()
    
    # Load products from YAML
    print("\n📖 Loading products from YAML...")
    products = data_loader.get_products()
    print(f"   Found {len(products)} products")
    
    # Prepare documents for ingestion
    documents = []
    for product_id, data in products.items():
        documents.append({
            "id": product_id,
            "title": data.get("title", ""),
            "desc": data.get("desc", "")
        })
    
    # Show preview
    print("\n📋 Products to ingest:")
    for doc in documents[:5]:
        print(f"   • {doc['id']}: {doc['title'][:50]}...")
    if len(documents) > 5:
        print(f"   ... and {len(documents) - 5} more")
    
    # Ingest into Qdrant
    print("\n⬆️ Ingesting into Qdrant...")
    count = vector_store.upsert_documents(documents)
    
    # Show stats
    print("\n📊 Final stats:")
    stats = vector_store.get_stats()
    print(f"   {stats}")
    
    print("\n" + "=" * 50)
    print(f"✅ Successfully ingested {count} products!")
    print("=" * 50)


if __name__ == "__main__":
    main()
