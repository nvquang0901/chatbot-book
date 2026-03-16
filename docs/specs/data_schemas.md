# Data Schemas Spec (V1.3 - Session Management)

**Purpose**: Define strict typing for Input/Output of the Chatbot API.  
**Source of Truth**: `app/models/schemas.py`  
**Last Updated**: 2026-01-07 (Phase 7.5 - Session Management)

## API Endpoints

### Product Chat Endpoint
**Route**: `POST /api/v1/chat/product`  
**Purpose**: Product/Librarian mode chat

### Expert Chat Endpoint
**Route**: `POST /api/v1/chat/expert`  
**Purpose**: Domain expert mode chat

---

## Input Models

### ProductChatRequest
**Used by**: `/api/v1/chat/product`

```python
class ProductChatRequest(BaseModel):
    message: str
    product_id: Optional[str] = None
    new_conversation: bool  # Required
    device_id: str          # Required
```

**Fields**:
- `message`: User's question/message (Required)
- `product_id`: Optional. 
  - If **present**: Product Expert mode (uses product content)
  - If **absent**: Librarian mode (recommends from product list)
- `new_conversation`: **Required**. 
  - `true`: Archive old conversation, create new
  - `false`: Continue existing conversation (or create if none)
- `device_id`: **Required**. Unique device identifier from frontend

**Backend Behavior**:
- Logged-in users: Uses `user_id` from JWT (ignores device_id)
- Anonymous users: Uses `device_id` prefixed with `dev_`
- Conversation ID pattern: `conv_product_{context}_{effective_user_id}_{timestamp}`

---

### ExpertChatRequest
**Used by**: `/api/v1/chat/expert`

```python
class ExpertChatRequest(BaseModel):
    message: str
    domain_id: str          # Required
    new_conversation: bool  # Required
    device_id: str          # Required
```

**Fields**:
- `message`: User's question (Required)
- `domain_id`: **Required**. Must be one of: `finance`, `tech`, `law`, `education`, `health`, `marketing`
- `new_conversation`: **Required**. Same behavior as ProductChatRequest
- `device_id`: **Required**. Same behavior as ProductChatRequest

**Backend Behavior**:
- Conversation ID pattern: `conv_expert_{domain_id}_{effective_user_id}_{timestamp}`

---

## Output Model (Shared)

### ChatResponse
**Returned by**: Both `/chat/product` and `/chat/expert`

```python
class ChatResponse(BaseModel):
    id: str
    model: str
    answer: str
    recommended_products: List[str] = Field(default_factory=list)
    usage: Optional[TokenUsage] = None
```

**Fields**:
- `id`: Unique response identifier
- `model`: OpenAI model used (e.g., "gpt-4o-mini")
- `answer`: Text response (cleaned, no internal tags)
- `recommended_products`: List of product IDs (extracted from LLM response)
  - Populated in Product mode
  - Usually empty in Expert mode
- `usage`: Token usage statistics

---

## Design Notes

### Session Management (Phase 7.5)

> [!IMPORTANT]
> **Frontend must send `new_conversation` and `device_id`** in every request.

**How it works:**
1. `new_conversation=true`: Archive old conversation(s) → Create new OpenAI conversation
2. `new_conversation=false`: Continue active conversation (or create if none exists)
3. Only **1 active** conversation per (user + mode + context) at any time
4. Old conversations are **archived** (`is_active=false`), not deleted

**User Identification:**
- Logged-in users: `user_id` from JWT token
- Anonymous users: `dev_{device_id}` (prefixed)

**Conversation ID Pattern:**
```
conv_{mode}_{context}_{effective_user_id}_{timestamp}
```
Example: `conv_product_python_basics_user123_1736240000`

**Conversation Isolation:**
- Each (mode + context + user) combination = separate OpenAI conversation
- Product conversations ≠ Expert conversations
- No context mixing

### Why Separate Endpoints?
1. **Type Safety**: Each endpoint has specific validation rules
2. **Clear Intent**: API consumers know exactly what each endpoint does
3. **Better Monitoring**: Track Product vs Expert usage separately
4. **Easier Extension**: Adding new modes doesn't affect existing endpoints

### Migration from V1.1
**Old**: Single `ChatRequest` with `mode` field  
**New**: Two separate request models

**Breaking Change**: Yes, frontend must update API calls
- Old: `POST /chat` with `{mode: "product", ...}`
- New: `POST /chat/product` with `{...}` (no mode field)
