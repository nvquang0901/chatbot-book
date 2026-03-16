# Data Ingestion Service - Documentation

> Tài liệu về tính năng xử lý dữ liệu với Vector Database (Qdrant).
> Cập nhật: 2026-01-07

---

## 1. Tổng quan

### Mục đích
Cho phép cập nhật dữ liệu sản phẩm từ nguồn bên ngoài và đồng bộ vào Vector Database để search ngữ nghĩa.

### Kiến trúc

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        DATA INGESTION SERVICE                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │  PHẦN 1: DATA INPUT LAYER (Adapters)                                │   │
│   │                                                                     │   │
│   │   ┌──────────────┐ ┌──────────────┐ ┌──────────────┐               │   │
│   │   │ FileUpload   │ │  REST API    │ │   Message    │               │   │
│   │   │  Adapter     │ │   Adapter    │ │   Adapter    │               │   │
│   │   │  (YAML) ✅   │ │  (JSON) ⏳   │ │  (Future) ⏳ │               │   │
│   │   └──────┬───────┘ └──────┬───────┘ └──────┬───────┘               │   │
│   │          └────────────────┼────────────────┘                        │   │
│   │                           ▼                                         │   │
│   │              ┌────────────────────────┐                             │   │
│   │              │  List[ProductData]     │                             │   │
│   │              └───────────┬────────────┘                             │   │
│   └──────────────────────────┼──────────────────────────────────────────┘   │
│                              │                                              │
│                              ▼                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │  PHẦN 2: DATA PROCESSING LAYER (Core Service)                       │   │
│   │                                                                     │   │
│   │   ┌────────────────────────────────────────────────────────────┐    │   │
│   │   │              ProductIngestionService                        │    │   │
│   │   │  • validate(products) ✅                                   │    │   │
│   │   │  • ingest(products, strategy) ✅                           │    │   │
│   │   │  • _full_reset() ✅                                        │    │   │
│   │   │  • _incremental() ⏳                                       │    │   │
│   │   └───────────────────────┬────────────────────────────────────┘    │   │
│   │                           │                                         │   │
│   │                           ▼                                         │   │
│   │                    ┌───────────┐                                    │   │
│   │                    │VectorStore│ ✅                                 │   │
│   │                    │ (Qdrant)  │                                    │   │
│   │                    └───────────┘                                    │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘

✅ = Đã triển khai    ⏳ = Chưa triển khai (Future)
```

---

## 2. Đã triển khai ✅

### 2.1 Core Components

| File | Mô tả | Status |
|------|-------|--------|
| `app/models/ingestion_schemas.py` | ProductData, IngestionResult schemas | ✅ |
| `app/services/ingestion_service.py` | ProductIngestionService với validate, ingest, full_reset | ✅ |
| `app/api/v1/endpoints/admin.py` | Upload endpoint | ✅ |
| `app/api/v1/api.py` | Router registration | ✅ |

### 2.2 API Endpoint

**Upload Products via YAML File**
```bash
POST /api/v1/chatbot-ai/admin/upload-products
Content-Type: multipart/form-data

file: products.yml
```

**Response:**
```json
{
  "status": "success",
  "products_count": 25,
  "processing_time_ms": 3500.5,
  "strategy": "FULL_RESET"
}
```

### 2.3 Features

| Feature | Mô tả | Status |
|---------|-------|--------|
| File Upload (YAML) | Upload file YAML để sync products | ✅ |
| FULL_RESET Strategy | Xóa toàn bộ → Re-ingest | ✅ |
| Data Validation | Kiểm tra id, title không trống, không duplicate | ✅ |
| Auto Reload Cache | Tự động reload data_loader sau upload | ✅ |
| Error Handling | Trả về lỗi chi tiết khi validation fail | ✅ |

---

## 3. Chưa triển khai ⏳ (Future Roadmap)

### 3.1 Input Adapters

| Feature | Mô tả | Priority |
|---------|-------|----------|
| **REST API Adapter** | Backend gửi JSON body trực tiếp thay vì upload file | 🔴 High |
| **Message Adapter** | Nhận event từ RabbitMQ/Kafka | 🟡 Medium |
| **Webhook Adapter** | Backend trigger webhook khi data thay đổi | 🟢 Low |

**REST API Adapter Example:**
```bash
POST /api/v1/chatbot-ai/admin/sync-products
Content-Type: application/json

{
  "products": [
    {"id": "...", "title": "...", "desc": "..."}
  ],
  "strategy": "FULL_RESET"
}
```

### 3.2 Processing Strategies

| Feature | Mô tả | Priority |
|---------|-------|----------|
| **INCREMENTAL Strategy** | Chỉ add/update/delete thay đổi (không xóa hết) | 🔴 High |
| **UPSERT Strategy** | Update existing, add new (không delete) | 🟡 Medium |

**INCREMENTAL Flow:**
```
1. Lấy danh sách product_ids từ Qdrant
2. So sánh với products mới
3. Xác định: to_add, to_update, to_delete
4. Thực hiện từng operation
```

### 3.3 Performance & Monitoring

| Feature | Mô tả | Priority |
|---------|-------|----------|
| **Batch Embedding** | Embed nhiều products cùng lúc để giảm API calls | 🔴 High |
| **Progress Tracking** | Trả về progress khi ingest lớn (via SSE/WebSocket) | 🟡 Medium |
| **Ingestion Logs** | Lưu log mỗi lần ingest (timestamp, count, errors) | 🟡 Medium |
| **Rollback** | Khôi phục về version trước nếu ingest fail | 🟢 Low |

### 3.4 Security

| Feature | Mô tả | Priority |
|---------|-------|----------|
| **API Key Auth** | Yêu cầu API key cho admin endpoints | 🔴 High |
| **Rate Limiting** | Giới hạn số lần upload/phút | 🟡 Medium |
| **Audit Log** | Ghi lại ai, khi nào upload | 🟢 Low |

---

## 4. Files liên quan

### Đã tạo mới
- `app/models/ingestion_schemas.py` - Data models
- `app/services/ingestion_service.py` - Core service
- `app/api/v1/endpoints/admin.py` - Admin API

### Đã sửa
- `app/api/v1/api.py` - Thêm admin router

### Liên quan (đã có sẵn)
- `app/services/vector_store.py` - VectorStore wrapper
- `app/services/embedding_service.py` - OpenAI Embeddings
- `app/services/data_loader.py` - YAML data loader
- `app/data/products.yml` - Product data file

---

## 5. Decisions Log

| Quyết định | Lý do |
|------------|-------|
| YAML format | Dễ đọc, dễ edit thủ công |
| FULL_RESET mặc định | Data nhỏ (<500), cập nhật ít |
| Không auth (hiện tại) | Kong API Gateway xử lý |
| Save file trước khi ingest | Backup data, data_loader có thể reload |

---

## 6. Usage Guide

### Upload Products
```bash
# Từ thư mục project
curl -X POST 'http://localhost:8000/api/v1/chatbot-ai/admin/upload-products' \
  -F 'file=@app/data/products.yml'
```

### Kiểm tra Qdrant Collection
```python
from app.services.vector_store import vector_store
stats = vector_store.get_collection_info()
print(f"Total products: {stats['points_count']}")
```

### Test Search sau khi Upload
```python
from app.services.vector_store import vector_store
results = vector_store.search("python", limit=5)
for r in results:
    print(f"{r['id']}: {r['score']}")
```
