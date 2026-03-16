"""
Tool Definitions for OpenAI Function Calling.
Phase 6.5: Tool-based Recommendations
Phase 8: Updated to use Vector Search (RAG)
"""
import json
import re
import unicodedata
from typing import List, Dict, Optional
from app.services.data_loader import data_loader


# --- TOOL SCHEMA FOR OPENAI RESPONSES API ---
# This schema tells OpenAI what tools are available
# Note: Responses API uses a flatter structure than Chat Completions

TOOLS_SCHEMA = [
    {
        "type": "function",
        "name": "search_products",
        "description": "Tìm kiếm sản phẩm giáo dục (sách, khóa học, tài liệu, podcast) trong hệ thống bằng semantic search. Dùng để tìm sản phẩm phù hợp với nhu cầu người dùng.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query (e.g., 'Python', 'web development', 'machine learning', 'AI')"
                },
                "category": {
                    "type": "string",
                    "description": "Optional category filter (e.g., 'programming', 'design')",
                    "enum": ["programming", "design", "business", "all"]
                }
            },
            "required": ["query"]
        }
    }
]


# --- TOOL IMPLEMENTATIONS ---

def _normalize_text(text: str) -> str:
    text = text.lower()
    text = ''.join(
        c for c in unicodedata.normalize('NFD', text)
        if unicodedata.category(c) != 'Mn'
    )
    return re.sub(r'\s+', ' ', text).strip()


def detect_query_type(query: str) -> str:
    """
    Detect product type from user query.
    Returns: book | ebook | document | course | all
    """
    text = _normalize_text(query)
    if not text:
        return 'all'

    ebook_keywords = ['ebook', 'e-book', 'sach dien tu', 'pdf']
    document_keywords = ['tai lieu', 'document', 'so tay', 'tai lieu mau', 'mau bieu']
    book_keywords = ['sach', 'cuon sach']
    course_keywords = ['khoa hoc', 'lop', 'bai giang', 'course']

    if any(k in text for k in ebook_keywords):
        return 'ebook'
    if any(k in text for k in document_keywords):
        return 'document'
    if any(k in text for k in book_keywords):
        return 'book'
    if any(k in text for k in course_keywords):
        return 'course'
    return 'all'


def _filter_results_by_type(results: List[Dict], query_type: str) -> List[Dict]:
    if query_type == 'all':
        return results

    filtered = []
    for r in results:
        product = data_loader.get_product_by_id(r.get("id", ""))
        if not product:
            continue
        product_type = data_loader.get_product_type(product)
        if product_type == query_type:
            filtered.append(r)
    return filtered


def _expand_type_on_empty(query_type: str) -> List[str]:
    if query_type == 'book':
        return ['ebook', 'document']
    if query_type == 'ebook':
        return ['book', 'document']
    if query_type == 'document':
        return ['ebook', 'book']
    return []


def _filter_results_by_types(results: List[Dict], query_types: List[str]) -> List[Dict]:
    filtered = []
    for r in results:
        product = data_loader.get_product_by_id(r.get("id", ""))
        if not product:
            continue
        product_type = data_loader.get_product_type(product)
        if product_type in query_types:
            filtered.append(r)
    return filtered


def search_products(query: str, category: Optional[str] = None) -> List[Dict]:
    """
    Search products using semantic vector search.
    Returns list of matching products with id, title, and description.
    
    Phase 8: Now uses Qdrant vector search instead of keyword matching.
    """
    try:
        from app.services.vector_store import vector_store
        
        base_results = vector_store.search(query, limit=5)
        query_type = detect_query_type(query)
        results = _filter_results_by_type(base_results, query_type)
        if not results and query_type != 'all':
            expanded_types = _expand_type_on_empty(query_type)
            if expanded_types:
                results = _filter_results_by_types(base_results, expanded_types)
        if not results:
            return search_products_keyword(query, category)
        
        # Remove score from results (not needed for LLM)
        # Return fields needed by frontend (no desc)
        formatted = []
        for r in results:
            product = data_loader.get_product_by_id(r.get("id", ""))
            if not product:
                continue
            product_type = data_loader.get_product_type(product)
            type_label = {
                'book': 'sách giấy',
                'ebook': 'ebook',
                'document': 'tài liệu',
                'course': 'khóa học'
            }.get(product_type, product_type)
            formatted.append({
                "id": product.get("product_id", r.get("id", "")),
                "title": product.get("title", r.get("title", "")),
                "desc": product.get("desc", r.get("desc", "")),  # Keep for LLM context
                "slug": product.get("slug", r.get("slug", "")),
                "cover_image": product.get("cover_image", r.get("cover_image")),
                "type": type_label
            })
        return formatted
    except ImportError:
        print("⚠️ Qdrant client not found, falling back to keyword search")
        return search_products_keyword(query, category)
    except Exception as e:
        print(f"⚠️ Vector search error: {e}, falling back to keyword search")
        return search_products_keyword(query, category)


def execute_tool(tool_name: str, arguments: Dict) -> str:
    """
    Execute a tool by name and return JSON result.
    This is called by OpenAI Service when processing tool_calls.
    """
    if tool_name == "search_products":
        results = search_products(
            query=arguments.get("query", ""),
            category=arguments.get("category")
        )
        return json.dumps(results, ensure_ascii=False)
    
    return json.dumps({"error": f"Unknown tool: {tool_name}"})


# --- PRE-FETCH SEARCH (for new architecture) ---

def smart_search_for_prefetch(
    user_message: str, 
    exclude_product_id: Optional[str] = None,
    max_results: int = 3,
    query_type: str = "all"
) -> List[Dict]:
    """
    Semantic search for pre-fetch architecture.
    
    Phase 8: Now uses Qdrant vector search for better relevance.
    
    Args:
        user_message: The raw user message
        exclude_product_id: Product ID to exclude from results (current product)
        max_results: Maximum number of products to return (default: 3)
    
    Returns:
        List of matching products with id, title, desc, slug, cover_image (sorted by relevance)
    """
    from app.services.vector_store import vector_store
    
    # Use vector search
    base_results = vector_store.search(user_message, limit=max_results + 1)
    
    # Exclude current product if specified
    if exclude_product_id:
        base_results = [r for r in base_results if r["id"] != exclude_product_id]

    # Filter by detected query type
    results = _filter_results_by_type(base_results, query_type)
    if not results and query_type != 'all':
        expanded_types = _expand_type_on_empty(query_type)
        if expanded_types:
            results = _filter_results_by_types(base_results, expanded_types)
    if not results:
        return search_products_keyword(user_message)[:max_results]
    
    # Trim to max_results
    results = results[:max_results]
    
    # Log for debugging
    if results:
        scores = [r.get("score", 0) for r in results]
        print(f"🔍 [PRE-FETCH] '{user_message[:30]}...' → Found {len(results)} products (scores: {scores})")
    else:
        print(f"🔍 [PRE-FETCH] '{user_message[:30]}...' → No matches above threshold")
    
    # Return full product info including new fields
    formatted = []
    for r in results:
        product = data_loader.get_product_by_id(r.get("id", ""))
        if not product:
            continue
        product_type = data_loader.get_product_type(product)
        type_label = {
            'book': 'sách giấy',
            'ebook': 'ebook',
            'document': 'tài liệu',
            'course': 'khóa học'
        }.get(product_type, product_type)
        formatted.append({
            "id": product.get("product_id", r.get("id", "")),
            "title": product.get("title", r.get("title", "")),
            "desc": product.get("desc", r.get("desc", "")),
            "slug": product.get("slug", r.get("slug", "")),
            "cover_image": product.get("cover_image", r.get("cover_image")),
            "type": type_label
        })
    return formatted


# --- FALLBACK: Keyword search (if Qdrant unavailable) ---

def search_products_keyword(query: str, category: Optional[str] = None) -> List[Dict]:
    """
    Fallback keyword search (original implementation).
    Used when Qdrant is unavailable.
    """
    products = data_loader.get_products()
    results = []
    
    query_norm = _normalize_text(query)
    query_type = detect_query_type(query)
    
    for product_id, product_data in products.items():
        product_type = data_loader.get_product_type(product_data)
        if query_type != 'all' and product_type != query_type:
            continue
        title = _normalize_text(product_data.get('title', ''))
        desc = _normalize_text(product_data.get('desc', ''))
        slug = _normalize_text(product_data.get('slug', ''))
        code = _normalize_text(product_data.get('code', ''))
        sku = _normalize_text(product_data.get('_raw', {}).get('sku', ''))
        
        # Simple keyword matching
        if (
            query_norm in title
            or query_norm in desc
            or (query_norm and query_norm in slug)
            or (query_norm and query_norm in code)
            or (query_norm and query_norm in sku)
        ):
            type_label = {
                'book': 'sách giấy',
                'ebook': 'ebook',
                'document': 'tài liệu',
                'course': 'khóa học'
            }.get(product_type, product_type)
            results.append({
                "id": product_id,
                "title": product_data.get('title', ''),
                "desc": product_data.get('desc', ''),
                "slug": product_data.get('slug', ''),
                "cover_image": product_data.get('cover_image'),
                "type": type_label
            })
    
    if results or query_type == 'all':
        return results

    # Expand to nearby types if none found
    expanded_types = _expand_type_on_empty(query_type)
    if not expanded_types:
        return results

    expanded_results = []
    for product_id, product_data in products.items():
        product_type = data_loader.get_product_type(product_data)
        if product_type not in expanded_types:
            continue
        title = _normalize_text(product_data.get('title', ''))
        desc = _normalize_text(product_data.get('desc', ''))
        slug = _normalize_text(product_data.get('slug', ''))
        code = _normalize_text(product_data.get('code', ''))
        sku = _normalize_text(product_data.get('_raw', {}).get('sku', ''))
        if (
            query_norm in title
            or query_norm in desc
            or (query_norm and query_norm in slug)
            or (query_norm and query_norm in code)
            or (query_norm and query_norm in sku)
        ):
            type_label = {
                'book': 'sách giấy',
                'ebook': 'ebook',
                'document': 'tài liệu',
                'course': 'khóa học'
            }.get(product_type, product_type)
            expanded_results.append({
                "id": product_id,
                "title": product_data.get('title', ''),
                "desc": product_data.get('desc', ''),
                "slug": product_data.get('slug', ''),
                "cover_image": product_data.get('cover_image'),
                "type": type_label
            })
    return expanded_results
