import yaml
import json
import os
from typing import Dict, Optional, List
from pathlib import Path


class DataLoader:
    """
    Service to load data from JSON/YAML files.
    Singleton pattern to cache loaded data.
    
    Products are now loaded from JSON format with structure:
    [
        {
            "id": "uuid",           # Internal ID
            "product_id": "uuid",   # Primary ID for lookup (used by FE)
            "name": "title",        # Product title
            "description": "desc",  # Full description for AI
            "slug": "url-slug",     # URL slug for frontend
            "cover_image": "url",   # Cover image URL
            ...
        }
    ]
    """
    _instance = None
    _products_cache = None  # Dict[id] -> product_data
    _products_list_cache = None  # List of all products
    _products_by_internal_id = None  # Dict[internal_id] -> product_data
    _product_id_by_internal_id = None  # Dict[internal_id] -> product_id
    _expert_prompts_cache = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DataLoader, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        # Get base directory (project root)
        self.base_dir = Path(__file__).parent.parent
        self.data_dir = self.base_dir / "data"
    
    def _load_yaml(self, filename: str) -> Dict:
        """Load and parse YAML file."""
        file_path = self.data_dir / filename
        
        if not file_path.exists():
            print(f"⚠️ [WARNING] Data file not found: {file_path}. Returning empty dict.")
            return {}
        
        with open(file_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f) or {}
    
    def _load_json(self, filename: str) -> List[Dict]:
        """Load and parse JSON file."""
        file_path = self.data_dir / filename
        
        if not file_path.exists():
            print(f"⚠️ [WARNING] Data file not found: {file_path}. Returning empty list.")
            return []
        
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f) or []
    
    def _load_products_from_json(self) -> None:
        """
        Load products from JSON and build lookup dictionary.
        Maps: id -> {title, desc, slug, cover_image, ...}
        """
        products_list = self._load_json('products.json')
        
        # Build dictionary for quick lookup by id
        self._products_cache = {}
        self._products_list_cache = []
        self._products_by_internal_id = {}
        self._product_id_by_internal_id = {}
        
        for product in products_list:
            internal_id = product.get('id')
            product_id = product.get('product_id') or internal_id
            if product_id:
                # Map to internal format (compatible with existing code)
                entry = {
                    'title': product.get('name', ''),
                    'desc': product.get('description', ''),
                    'slug': product.get('slug', ''),
                    'cover_image': product.get('cover_image'),
                    'code': product.get('code', ''),
                    'product_id': product_id,
                    'internal_id': internal_id,
                    # Keep raw data for future use
                    '_raw': product
                }
                self._products_cache[product_id] = entry
                if internal_id:
                    self._products_by_internal_id[internal_id] = entry
                    self._product_id_by_internal_id[internal_id] = product_id
                self._products_list_cache.append({
                    'id': product_id,
                    'title': product.get('name', ''),
                    'desc': product.get('description', ''),
                    'slug': product.get('slug', ''),
                    'cover_image': product.get('cover_image'),
                    'code': product.get('code', '')
                })
    
    def get_products(self) -> Dict:
        """
        Load all products from products.json.
        Returns cached data if already loaded.
        
        Returns:
            Dict[product_id] -> {title, desc, slug, cover_image, _raw}
        """
        if self._products_cache is None:
            self._load_products_from_json()
        return self._products_cache
    
    def get_products_list(self) -> List[Dict]:
        """
        Get all products as a list (for vector store ingestion).
        
        Returns:
            List[{id, title, desc, slug, cover_image}]
        """
        if self._products_list_cache is None:
            self._load_products_from_json()
        return self._products_list_cache
    
    def get_product_by_id(self, product_id: str) -> Optional[Dict]:
        """Get specific product by ID."""
        products = self.get_products()
        product = products.get(product_id)
        if product:
            return product
        return self.get_product_by_internal_id(product_id)

    def get_product_by_internal_id(self, internal_id: str) -> Optional[Dict]:
        """Get product by internal ID (raw id field)."""
        if self._products_by_internal_id is None:
            self._load_products_from_json()
        return self._products_by_internal_id.get(internal_id)

    def get_product_id_from_internal_id(self, internal_id: str) -> Optional[str]:
        """Map internal ID to product_id."""
        if self._product_id_by_internal_id is None:
            self._load_products_from_json()
        return self._product_id_by_internal_id.get(internal_id)

    def get_product_type(self, product_data: Dict) -> str:
        """Infer product type from code prefix."""
        code = product_data.get('code') or product_data.get('_raw', {}).get('code', '')
        if code.startswith('BOK-'):
            return 'book'
        if code.startswith('EBK-'):
            return 'ebook'
        if code.startswith('DOC-'):
            return 'document'
        return 'course'
    
    def get_all_products_metadata(self) -> str:
        """
        Get formatted string of all products (for Librarian mode).
        Returns: "- ID: xxx | Tên: xxx | Mô tả: xxx"
        """
        products = self.get_products()
        lines = []
        for pid, data in products.items():
            title = data.get('title', 'N/A')
            desc = data.get('desc', 'N/A')
            lines.append(f"- ID: {pid} | Tên: {title} | Mô tả: {desc}")
        return "\n".join(lines)
    
    def get_catalog_summary(self) -> str:
        """
        Get concise catalog summary for prompt injection (Hybrid mode).
        Returns product names and short descriptions WITHOUT IDs.
        This helps LLM understand available products semantically
        without leaking IDs into text response.
        """
        products = self.get_products()
        lines = []
        for pid, data in products.items():
            title = data.get('title', 'N/A')
            desc = data.get('desc', 'N/A')
            # Format: "• Tên sản phẩm: Mô tả ngắn"
            lines.append(f"• {title}: {desc}")
        return "\n".join(lines)
    
    def get_expert_prompts(self) -> Dict:
        """
        Load all expert prompts from expert_prompts.yml.
        Returns cached data if already loaded.
        """
        if self._expert_prompts_cache is None:
            self._expert_prompts_cache = self._load_yaml('expert_prompts.yml')
        return self._expert_prompts_cache
    
    def get_expert_prompt(self, domain_id: str) -> str:
        """
        Get expert prompt by domain_id.
        Returns default prompt if domain not found.
        """
        prompts = self.get_expert_prompts()
        return prompts.get(domain_id, "Bạn là trợ lý ảo hữu ích.")
    
    def reload_data(self):
        """Force reload data from files (useful for development)."""
        self._products_cache = None
        self._products_list_cache = None
        self._products_by_internal_id = None
        self._product_id_by_internal_id = None
        self._expert_prompts_cache = None


# Singleton instance
data_loader = DataLoader()
