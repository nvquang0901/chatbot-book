# Session-Based Conversation Management Spec

**File**: `docs/specs/session_management.md`  
**Version**: 1.0  
**Date**: 2025-01-07  
**Status**: Pending Implementation

---

## Overview

Thay đổi cơ chế quản lý conversation để:
1. Phân biệt anonymous users bằng `device_id`
2. Cho phép tạo cuộc hội thoại mới qua `new_conversation` flag
3. Archive conversations cũ, chỉ giữ 1 active per user+context

---

## Breaking Changes

> [!WARNING]
> **API Breaking Changes - Frontend cần update:**
> - `device_id`: **Required** field trong tất cả requests
> - `new_conversation`: **Required** field trong tất cả requests

---

## API Contract

### Request Fields (New)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `device_id` | `string` | ✅ Yes | Unique device identifier từ frontend |
| `new_conversation` | `bool` | ✅ Yes | `true` = tạo mới, `false` = tiếp tục |

### Behavior Matrix

| User Type | `new_conversation` | Behavior |
|-----------|-------------------|----------|
| Anonymous | `true` | Archive all → Create new with `device_id` |
| Anonymous | `false` | Get active by `device_id` → Create if none |
| Logged-in | `true` | Archive all → Create new with `user_id` |
| Logged-in | `false` | Get active by `user_id` → Create if none |

---

## Conversation ID Pattern

### Current Pattern (Before)
```
conv_{mode}_{context}_{user_id}
```
**Problem**: Only 1 conversation per user+context, cannot create new.

### New Pattern (After)
```
conv_{mode}_{context}_{effective_user_id}_{timestamp}
```

**Components**:
- `mode`: `product` | `expert`
- `context`: `product_id` | `general` | `domain_id`
- `effective_user_id`: `user_id` (JWT) hoặc `device_id` (anonymous)
- `timestamp`: Unix timestamp (seconds) khi tạo conversation

**Examples**:
```
conv_product_python_basics_device123abc_1736240000
conv_product_general_user456_1736241000
conv_expert_finance_device789xyz_1736242000
```

---

## Database Schema Changes

### Table: `conversation_mappings`

**New Column:**

| Column | Type | Default | Index | Description |
|--------|------|---------|-------|-------------|
| `is_active` | `BOOLEAN` | `TRUE` | ✅ Composite | Only 1 active per user+mode+context |

**Composite Index:**
```sql
CREATE INDEX idx_active_lookup 
ON conversation_mappings(user_id, mode, context_id, is_active);
```

### Constraints

> [!IMPORTANT]
> **Business Rule**: Tại một thời điểm, mỗi combo `(user_id, mode, context_id)` chỉ có **1 conversation** với `is_active=TRUE`.

---

## Component Dependencies

```mermaid
flowchart TD
    subgraph API["API Layer"]
        EP[chat.py endpoints]
    end
    
    subgraph Schemas["Schema Layer"]
        REQ[Request Models]
        DB[DB Models]
    end
    
    subgraph Services["Service Layer"]
        CS[ConversationService]
        OAI[OpenAIService]
    end
    
    subgraph Database["Database"]
        PG[(PostgreSQL)]
    end
    
    EP --> REQ
    EP --> CS
    CS --> DB
    CS --> PG
    EP --> OAI
```

### File Dependencies

| File | Depends On | Changes Required |
|------|-----------|------------------|
| `schemas.py` | - | Add `device_id`, `new_conversation` |
| `db_models.py` | - | Add `is_active` field |
| `conversation_service.py` | `db_models.py` | Add archive/activate methods |
| `chat.py` | `schemas.py`, `conversation_service.py` | Update flow logic |
| `data_schemas.md` | - | Update documentation |

### Implementation Order

```
1. schemas.py        ← First (no dependencies)
2. db_models.py      ← Second (no dependencies)
3. conversation_service.py  ← Third (depends on db_models)
4. chat.py           ← Fourth (depends on schemas + service)
5. data_schemas.md   ← Last (documentation)
```

---

## Service Layer Changes

### ConversationService - New Methods

```python
async def get_active_conversation(
    self, 
    user_id: str, 
    mode: str, 
    context_id: str
) -> Optional[str]:
    """
    Get the active OpenAI conversation ID.
    
    Query: WHERE user_id=? AND mode=? AND context_id=? AND is_active=TRUE
    Returns: openai_conversation_id or None
    """

async def archive_conversations(
    self, 
    user_id: str, 
    mode: str, 
    context_id: str
) -> int:
    """
    Set is_active=FALSE for all matching conversations.
    
    UPDATE conversation_mappings 
    SET is_active=FALSE 
    WHERE user_id=? AND mode=? AND context_id=? AND is_active=TRUE
    
    Returns: number of rows archived
    """
```

### Modified save_mapping

```python
async def save_mapping(
    self, 
    our_id: str,      # New pattern with timestamp
    openai_id: str,
    user_id: str,
    mode: str,
    context_id: str,
    is_active: bool = True  # New parameter
) -> ConversationMapping:
```

---

## Endpoint Flow (Updated)

### Product Chat Flow

```python
# 1. Determine effective user
if user_id == "anonymous":
    effective_user_id = request.device_id
else:
    effective_user_id = user_id

# 2. Handle new_conversation flag
if request.new_conversation:
    # Archive existing active conversations
    await conv_service.archive_conversations(
        user_id=effective_user_id,
        mode="product",
        context_id=context
    )
    # Create new OpenAI conversation
    openai_conv_id = openai_service.create_conversation()
    # Generate new our_id with timestamp
    our_conv_id = f"conv_product_{context}_{effective_user_id}_{int(time.time())}"
    # Save new mapping
    await conv_service.save_mapping(...)
else:
    # Try to get existing active conversation
    openai_conv_id = await conv_service.get_active_conversation(
        user_id=effective_user_id,
        mode="product",
        context_id=context
    )
    if not openai_conv_id:
        # No active conversation, create new one
        openai_conv_id = openai_service.create_conversation()
        our_conv_id = f"conv_product_{context}_{effective_user_id}_{int(time.time())}"
        await conv_service.save_mapping(...)
```

---

## Validation Rules

| Rule | Location | Error |
|------|----------|-------|
| `device_id` required | `schemas.py` | 422 Validation Error |
| `new_conversation` required | `schemas.py` | 422 Validation Error |
| `device_id` format | `schemas.py` | Optional: regex validation |

---

## Test Scenarios

| # | Scenario | Expected |
|---|----------|----------|
| 1 | Anonymous, `new_conversation=true`, first time | Create new conversation |
| 2 | Anonymous, `new_conversation=false`, no active | Create new conversation |
| 3 | Anonymous, `new_conversation=false`, has active | Continue active |
| 4 | Anonymous, `new_conversation=true`, has active | Archive old, create new |
| 5 | Logged-in, same scenarios as above | Same behavior with `user_id` |
| 6 | Missing `device_id` | 422 error |
| 7 | Missing `new_conversation` | 422 error |

---

## Related Documents

- [conversation_mapping.md](file:///Users/phamthidung/Laptrinh/python-llms-api/docs/specs/conversation_mapping.md) - Original mapping service spec
- [data_schemas.md](file:///Users/phamthidung/Laptrinh/python-llms-api/docs/specs/data_schemas.md) - API schema documentation
