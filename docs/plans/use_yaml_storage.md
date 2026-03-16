# Implementation Plan: Data Migration to YAML

**Goal**: Separate data from logic by moving prompts and product data to YAML files.

## 📦 Step 1: Install Dependencies
- Add `PyYAML` to `requirements.txt`.
- Install dependency.

## 🗂️ Step 2: Create YAML Data Files
- **Create Directory**: `app/data/`
- **File 1**: `app/data/products.yml` (Migrate content from `product_data.py`)
- **File 2**: `app/data/expert_prompts.yml` (Migrate content from `expert_prompts.py`)

## 🛠️ Step 3: Create Data Loaders
**File**: `app/services/data_loader.py` (New Service)
- Implement `load_yaml(file_path)` helper.
- Implement `ProductDataLoader`:
    - Method `get_all_products()`
    - Method `get_product_by_id(id)`
- Implement `ExpertPromptLoader`:
    - Method `get_prompt(domain_id)`

## 🔄 Step 4: Refactor Services
- **Update `PromptEngine`**:
    - Inject/Import `ProductDataLoader` and `ExpertPromptLoader`.
    - Replace usage of `ProductDataService` and `expert_prompts` dictionary.

## 🗑️ Step 5: Cleanup
- Delete `app/core/product_data.py`.
- Delete `app/core/expert_prompts.py`.

## ✅ Verification
- Run existing verification scripts. They should pass without modification (checking logic preservation).
