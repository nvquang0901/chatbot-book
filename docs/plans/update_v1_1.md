# Implementation Plan: V1.1 Upgrade

**Goal**: Upgrade the chatbot to support Hybrid Product Mode (Librarian/Expert) and Static Expert Mode (Domain specific).

## 📦 Step 1: Update Schemas
**File**: `app/models/schemas.py`

- **Update `ChatRequest`**:
    - Remove `product_content` and `product_list`.
    - Keep `product_id` (Optional).
    - `mode`: Literal["product", "expert"]

## 🗂️ Step 2: Create Data Registries
**Files**: 
1. `app/core/expert_prompts.py`: Registry for domain prompts.
2. `app/core/product_data.py` (New): Registry for product data.
    - Structure: `PRODUCTS = { "id": {"title": "...", "desc": "...", "content": "..."} }`
    - Helper function: `get_product(id)`, `get_all_products_metadata()`.

## 🧠 Step 3: Upgrade Prompt Engine
**File**: `app/services/prompt_engine.py`

- **Refactor `build_system_prompt`**:
    - **Case `mode=expert`**: Lookup prompt from `expert_prompts.py`.
    - **Case `mode=product`**:
        - Retrieve internal data using `product_data.get_all_products_metadata()`.
        - **Sub-case A (No product_id)**: Use Librarian Template + `all_products_metadata`.
        - **Sub-case B (Has product_id)**: 
            - Lookup specific content `product_data.get_product(id)`.
            - Use Hybrid Template (Expert + Librarian Fallback).

## 🚀 Step 4: Endpoint Logic Update
**File**: `app/api/v1/endpoints/chat.py`

- Update `chat` endpoint to handle optional `product_id`.
- Remove manual passing of metadata/content (Prompt Engine handles lookup).

## ✅ Verification
- **Test 1 (Product Mode - Specific)**: Ask about specific book content. verify answer depends on `product_content`.
- **Test 2 (Product Mode - Off-topic)**: Ask off-topic question. Verify it recommends from `product_list`.
- **Test 3 (Product Mode - General)**: Request without `product_id`. Verify "Librarian" behavior.
- **Test 4 (Expert Mode)**: Ask domain question (Finance). Verify "Finance Expert" persona.
