"""
Admin Endpoints - Data ingestion operations.
Part of Data Ingestion Service.
"""
import yaml
import json
from fastapi import APIRouter, UploadFile, File, HTTPException
from app.models.ingestion_schemas import ProductData, IngestionResult
from app.services.ingestion_service import ingestion_service
from app.services.data_loader import data_loader

router = APIRouter()


@router.post("/upload-products", response_model=IngestionResult)
async def upload_products(
    file: UploadFile = File(..., description="JSON or YAML file with product data")
):
    """
    Upload JSON or YAML file to update products and re-ingest to Qdrant.
    
    Strategy: FULL_RESET (delete all → re-ingest)
    
    Expected JSON format (preferred):
    ```json
    [
      {
        "id": "uuid",
        "name": "Product Title",
        "description": "Product description...",
        "slug": "product-slug",
        "cover_image": "https://..."
      }
    ]
    ```
    
    Expected YAML format (legacy):
    ```yaml
    product_id:
      title: "Product Title"
      desc: "Product description..."
    ```
    """
    filename = file.filename.lower()
    is_json = filename.endswith('.json')
    is_yaml = filename.endswith(('.yml', '.yaml'))
    
    # 1. Validate file type
    if not (is_json or is_yaml):
        raise HTTPException(
            status_code=400, 
            detail="File must be a JSON (.json) or YAML file (.yml, .yaml)"
        )
    
    try:
        # 2. Read file content
        content = await file.read()
        content_str = content.decode('utf-8')
        
        products = []
        
        if is_json:
            # Parse JSON format (new structure)
            raw_data = json.loads(content_str)
            
            if not raw_data or not isinstance(raw_data, list):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid JSON structure. Expected array format."
                )
            
            for item in raw_data:
                products.append(ProductData(
                    id=str(item.get('id') or ''),
                    title=item.get('name') or '',
                    desc=item.get('description') or '',
                    slug=item.get('slug') or '',
                    cover_image=item.get('cover_image')
                ))
            
            # Save to products.json
            file_path = data_loader.data_dir / "products.json"
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content_str)
                
        else:
            # Parse YAML format (legacy)
            raw_data = yaml.safe_load(content_str)
            
            if not raw_data or not isinstance(raw_data, dict):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid YAML structure. Expected dictionary format."
                )
            
            for product_id, data in raw_data.items():
                # Skip comments (keys starting with #)
                if str(product_id).startswith('#'):
                    continue
                    
                products.append(ProductData(
                    id=str(product_id),
                    title=data.get('title', ''),
                    desc=data.get('desc', ''),
                    slug=f"product-{product_id}",
                    cover_image=None
                ))
            
            # Save file to disk (backup current data)
            file_path = data_loader.data_dir / "products.yml"
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content_str)
        
        if not products:
            raise HTTPException(
                status_code=400,
                detail="No valid products found in file."
            )
        
        # Reload data_loader cache
        data_loader.reload_data()
        
        # Ingest to Qdrant
        result = ingestion_service.ingest(products, strategy="FULL_RESET")
        
        return result
        
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=400,
            detail=f"JSON parsing error: {str(e)}"
        )
    except yaml.YAMLError as e:
        raise HTTPException(
            status_code=400,
            detail=f"YAML parsing error: {str(e)}"
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Ingestion failed: {str(e)}"
        )


@router.get("/reload-data")
async def reload_data_endpoint():
    """
    Force reload of product data from JSON/YAML files.
    Useful when files are updated manually on disk.
    """
    try:
        data_loader.reload_data()
        count = len(data_loader.get_products())
        return {"status": "success", "message": f"Data reloaded successfully. Loaded {count} products."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
