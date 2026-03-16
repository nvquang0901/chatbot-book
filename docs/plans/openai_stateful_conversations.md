# Phase 6 Implementation Plan: OpenAI Stateful Conversations

**Goal**: Replace manual history management with OpenAI's built-in conversation state management.

## 🎯 Architecture Overview

### Key Design Decisions
1. **Dual Conversation ID Mapping**
   - Our ID: `conv_{mode}_{context}_{user_id}` (readable, deterministic)
   - OpenAI ID: `oai_conv_xxx` (OpenAI's internal ID)
   - Mapping: In-memory dict (Phase 6), Database (Phase 7)

2. **System Prompt Strategy**
   - Sent ONLY when creating new OpenAI conversation
   - Subsequent turns: Only user messages
   - OpenAI maintains full context automatically

3. **Removed Components**
   - ❌ Delete `ConversationManager` completely
   - ❌ No manual history tracking
   - ❌ No message list construction

## 📋 Implementation Steps

### Step 1: Create Conversation Mapping Service
**File**: `app/services/conversation_mapping.py` (NEW)

```python
class ConversationMappingService:
    """
    Maps our conversation_id → OpenAI conversation_id
    Phase 6: In-memory dict
    Phase 7: Database table
    """
    def __init__(self):
        self._mapping: Dict[str, str] = {}
    
    def get_openai_id(self, our_id: str) -> Optional[str]:
        return self._mapping.get(our_id)
    
    def save_mapping(self, our_id: str, openai_id: str):
        self._mapping[our_id] = openai_id
    
    def exists(self, our_id: str) -> bool:
        return our_id in self._mapping
```

---

### Step 2: Update OpenAI Service
**File**: `app/services/openai_service.py`

**Add methods:**

```python
def create_conversation_with_prompt(self, system_prompt: str) -> str:
    """
    Create new OpenAI conversation WITH initial system prompt.
    Returns OpenAI conversation_id.
    """
    # Create conversation object
    conversation = self.client.conversations.create()
    
    # Send initial system message to set context
    self.client.responses.create(
        model=self.model,
        conversation_id=conversation.id,
        input=[{"role": "system", "content": system_prompt}]
    )
    
    return conversation.id

def chat_stateful(self, conversation_id: str, message: str) -> LLMResult:
    """
    Continue existing conversation.
    OpenAI auto-loads history from conversation_id.
    """
    response = self.client.responses.create(
        model=self.model,
        conversation_id=conversation_id,
        input=[{"role": "user", "content": message}]
    )
    
    return LLMResult(
        id=response.id,
        model=response.model,
        content=response.output_text,
        usage=TokenUsage(...)
    )
```

---

### Step 3: Update Endpoint Handlers
**File**: `app/api/v1/endpoints/chat.py`

**Refactor both endpoints:**

```python
mapping_service = ConversationMappingService()
openai_service = OpenAIService()
prompt_engine = PromptEngine()

@router.post("/chat/product")
async def product_chat(request: ProductChatRequest):
    # 1. Generate our conversation_id
    user_id = "anonymous"  # Phase 7: from JWT
    context = request.product_id or "general"
    our_conv_id = f"conv_product_{context}_{user_id}"
    
    # 2. Check if conversation exists
    openai_conv_id = mapping_service.get_openai_id(our_conv_id)
    
    if not openai_conv_id:
        # First message: Create conversation with system prompt
        system_prompt = prompt_engine.build_product_prompt(request.product_id)
        openai_conv_id = openai_service.create_conversation_with_prompt(system_prompt)
        mapping_service.save_mapping(our_conv_id, openai_conv_id)
    
    # 3. Send user message (OpenAI loads history automatically)
    llm_result = openai_service.chat_stateful(
        conversation_id=openai_conv_id,
        message=request.message
    )
    
    # 4. Return
    return ChatResponse(
        id=llm_result.id,
        model=llm_result.model,
        answer=llm_result.content,
        recommended_products=[],
        usage=llm_result.usage
    )

@router.post("/chat/expert")
async def expert_chat(request: ExpertChatRequest):
    # Similar logic
    user_id = "anonymous"
    our_conv_id = f"conv_expert_{request.domain_id}_{user_id}"
    
    openai_conv_id = mapping_service.get_openai_id(our_conv_id)
    
    if not openai_conv_id:
        system_prompt = prompt_engine.build_expert_prompt(request.domain_id)
        openai_conv_id = openai_service.create_conversation_with_prompt(system_prompt)
        mapping_service.save_mapping(our_conv_id, openai_conv_id)
    
    llm_result = openai_service.chat_stateful(
        conversation_id=openai_conv_id,
        message=request.message
    )
    
    return ChatResponse(...)
```

---

### Step 4: Update Prompt Engine
**File**: `app/services/prompt_engine.py`

**Refactor methods:**

```python
class PromptEngine:
    def build_product_prompt(self, product_id: Optional[str] = None) -> str:
        """Build system prompt for Product mode (called once at creation)"""
        all_products_str = data_loader.get_all_products_metadata()
        
        if product_id:
            product_data = data_loader.get_product_by_id(product_id)
            if product_data:
                return PRODUCT_EXPERT_TEMPLATE.format(
                    product_title=product_data.get('title', product_id),
                    product_content=product_data.get('content', ''),
                    str_product_list=all_products_str
                )
        
        return LIBRARIAN_TEMPLATE.format(str_product_list=all_products_str)
    
    def build_expert_prompt(self, domain_id: str) -> str:
        """Build system prompt for Expert mode (called once at creation)"""
        return data_loader.get_expert_prompt(domain_id)
    
    # ❌ DELETE: build_messages() - No longer needed
```

---

### Step 5: Update Schemas
**File**: `app/models/schemas.py`

**No changes needed** - Already correct:
```python
class ProductChatRequest(BaseModel):
    message: str
    product_id: Optional[str] = None

class ExpertChatRequest(BaseModel):
    message: str
    domain_id: str
```

---

### Step 6: Delete Old Files

**Remove completely:**
- ❌ `app/services/conversation_manager.py`

---

### Step 7: Update Tests
**File**: `verify_v1_mock.py`

**Update test cases:**
```python
def test_product_conversation_continuity():
    """Test that conversation context is maintained"""
    # Turn 1
    response1 = client.post("/api/v1/chat/product", json={
        "message": "Giới thiệu khóa học Python",
        "product_id": "python_basics"
    })
    assert response1.status_code == 200
    
    # Turn 2 (should have context from turn 1)
    response2 = client.post("/api/v1/chat/product", json={
        "message": "Chương 1 học gì?",  # Requires context
        "product_id": "python_basics"
    })
    assert response2.status_code == 200
    # Should reference previous context
```

---

## ✅ Verification Plan

### 1. Unit Tests
```bash
./venv/bin/python verify_v1_mock.py
```
**Expected**: All tests pass

### 2. Manual API Test - New Conversation
```bash
# Turn 1: Create conversation
curl -X POST http://localhost:8000/api/v1/chat/product \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Khóa học Python có những gì?",
    "product_id": "python_basics"
  }'
```
**Expected**: Response with product info

### 3. Manual API Test - Continue Conversation
```bash
# Turn 2: Continue (same product_id)
curl -X POST http://localhost:8000/api/v1/chat/product \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Chương 2 thì sao?",
    "product_id": "python_basics"
  }'
```
**Expected**: Response referencing previous context

### 4. Conversation Isolation Test
```bash
# Different product → Different conversation
curl -X POST http://localhost:8000/api/v1/chat/product \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Khóa học Web có gì?",
    "product_id": "web_development_fullstack"
  }'
```
**Expected**: Fresh conversation, no context from Python course

---

## 📊 Benefits Achieved

1. ✅ **Simplified Backend**: No manual history management
2. ✅ **Stateless Code**: Backend doesn't store messages
3. ✅ **OpenAI Optimized**: Let OpenAI handle context window
4. ✅ **Scalable**: No memory/storage overhead for history
5. ✅ **Future-proof**: Mapping table ready for multi-LLM (Phase 7)

## 🔮 Phase 7 Migration Path

**Database Schema:**
```sql
CREATE TABLE conversation_mappings (
    our_conversation_id VARCHAR PRIMARY KEY,
    user_id VARCHAR,
    mode VARCHAR,
    context VARCHAR,
    openai_conversation_id VARCHAR,
    created_at TIMESTAMP,
    last_message_at TIMESTAMP
);
```

**Migration:**
- Replace in-memory dict with DB queries
- Add JWT authentication to get real user_id
- Add conversation history export (for multi-LLM support)

---

## 🔄 Multi-LLM Support & Manual Conversation Management

> [!NOTE]
> **For Future Reference**: When adding Gemini, Claude, or other LLMs that don't have built-in conversation state management like OpenAI's Conversations API.

### Scenario: LLM without Stateful API

**Problem**: Not all LLM providers offer conversation state management  
**Solution**: Fallback to manual history management

### Architecture for Multi-LLM

```
Backend generates our_conv_id
      ↓
Lookup in mapping table
      ↓
Check provider type
   ├─ OpenAI → Use Conversations API (stateful)
   └─ Gemini/Claude → Manual history management
```

### Manual History Management (Fallback Pattern)

**When to use:**
- LLM provider doesn't have Conversations API
- Need full control over context window
- Custom summarization/compression required

**Implementation:**

#### 1. ConversationManager (Reintroduce if needed)
```python
class ConversationManager:
    """
    Manual conversation history management.
    Use for LLMs without built-in state management.
    """
    def __init__(self):
        self._histories: Dict[str, List[Message]] = {}
        self._max_messages = 10  # Sliding window
    
    def add_message(self, conv_id: str, role: str, content: str):
        if conv_id not in self._histories:
            self._histories[conv_id] = []
        
        self._histories[conv_id].append(Message(role=role, content=content))
        
        # Apply sliding window
        if len(self._histories[conv_id]) > self._max_messages:
            self._histories[conv_id] = self._histories[conv_id][-self._max_messages:]
    
    def get_history(self, conv_id: str) -> List[Message]:
        return self._histories.get(conv_id, [])
    
    def clear_history(self, conv_id: str):
        if conv_id in self._histories:
            del self._histories[conv_id]
```

#### 2. PromptEngine - build_messages() method
```python
class PromptEngine:
    # ... existing methods ...
    
    def build_messages(
        self, 
        system_prompt: str, 
        history: List[Message], 
        user_msg: str
    ) -> List[Dict]:
        """
        Build message list for LLM without stateful API.
        Format: [system, msg1, msg2, ..., new_user_msg]
        """
        messages = [{"role": "system", "content": system_prompt}]
        
        # Add history
        for m in history:
            messages.append({"role": m.role, "content": m.content})
        
        # Add new message
        messages.append({"role": "user", "content": user_msg})
        
        return messages
```

#### 3. Multi-Provider Service Layer
```python
class LLMProvider(Enum):
    OPENAI = "openai"
    GEMINI = "gemini"
    CLAUDE = "claude"

class ChatService:
    """Unified interface for multiple LLM providers"""
    
    def __init__(self):
        self.openai_service = OpenAIService()
        self.gemini_service = GeminiService()  # Future
        self.claude_service = ClaudeService()  # Future
        self.conversation_manager = ConversationManager()  # For non-stateful LLMs
    
    def chat(
        self, 
        provider: LLMProvider,
        conversation_id: str,
        system_prompt: str,
        user_message: str
    ) -> LLMResult:
        if provider == LLMProvider.OPENAI:
            # Use OpenAI's stateful API
            return self._chat_openai_stateful(conversation_id, user_message, system_prompt)
        else:
            # Use manual history management
            return self._chat_manual(provider, conversation_id, system_prompt, user_message)
    
    def _chat_openai_stateful(self, conv_id, message, system_prompt):
        # Phase 6 implementation (current)
        openai_conv_id = mapping_service.get_openai_id(conv_id)
        
        if not openai_conv_id:
            openai_conv_id = self.openai_service.create_conversation_with_prompt(system_prompt)
            mapping_service.save_mapping(conv_id, openai_conv_id)
        
        return self.openai_service.chat_stateful(openai_conv_id, message)
    
    def _chat_manual(self, provider, conv_id, system_prompt, user_message):
        # Get history
        history = self.conversation_manager.get_history(conv_id)
        
        # Build full message list
        messages = prompt_engine.build_messages(system_prompt, history, user_message)
        
        # Call appropriate LLM
        if provider == LLMProvider.GEMINI:
            result = self.gemini_service.chat(messages)
        elif provider == LLMProvider.CLAUDE:
            result = self.claude_service.chat(messages)
        
        # Save to history
        self.conversation_manager.add_message(conv_id, "user", user_message)
        self.conversation_manager.add_message(conv_id, "assistant", result.content)
        
        return result
```

### Database Schema for Multi-LLM

```sql
CREATE TABLE conversation_mappings (
    our_conversation_id VARCHAR PRIMARY KEY,
    user_id VARCHAR,
    mode VARCHAR,
    context VARCHAR,
    
    -- LLM-specific IDs
    provider VARCHAR NOT NULL,  -- 'openai', 'gemini', 'claude'
    openai_conversation_id VARCHAR,
    gemini_session_id VARCHAR,
    claude_conversation_id VARCHAR,
    
    -- Metadata
    created_at TIMESTAMP,
    last_message_at TIMESTAMP
);

-- For manual history management (non-stateful LLMs)
CREATE TABLE conversation_messages (
    id UUID PRIMARY KEY,
    our_conversation_id VARCHAR REFERENCES conversation_mappings(our_conversation_id),
    role VARCHAR NOT NULL,  -- 'user', 'assistant', 'system'
    content TEXT NOT NULL,
    timestamp TIMESTAMP,
    INDEX idx_conv_time (our_conversation_id, timestamp)
);
```

### Migration Strategy

**Phase 7A: Single LLM (OpenAI only)**
- Use OpenAI Conversations API (current Phase 6 plan)
- No manual history needed

**Phase 7B: Multi-LLM Support**
- Add provider selection logic
- Implement manual history for non-OpenAI providers
- Database persistence for all conversations

**Phase 7C: Advanced**
- Conversation export/import between providers
- Unified history format
- Provider-agnostic conversation migration

### Example: Adding Gemini Support

```python
@router.post("/chat/product")
async def product_chat(
    request: ProductChatRequest,
    provider: LLMProvider = LLMProvider.OPENAI  # Default to OpenAI
):
    user_id = get_user_from_jwt()  # Phase 7
    context = request.product_id or "general"
    our_conv_id = f"conv_product_{context}_{user_id}"
    
    # Build system prompt
    system_prompt = prompt_engine.build_product_prompt(request.product_id)
    
    # Use unified chat service
    result = chat_service.chat(
        provider=provider,
        conversation_id=our_conv_id,
        system_prompt=system_prompt,
        user_message=request.message
    )
    
    return ChatResponse(...)
```

---

## 📝 Summary

**Phase 6 (Current)**: OpenAI only, stateful API, no manual history  
**Phase 7 (Future)**: Multi-LLM support with fallback to manual history management

**Key Takeaway**: The mapping table design allows us to easily add manual conversation management when needed for other LLM providers.
