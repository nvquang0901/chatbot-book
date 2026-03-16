# Implementation Plan: V1 Refactor

**Goal**: Transform the generic chatbot backend into the strict 2-mode system defined in `ai_chatbot_backend_v1.md`.

## 📦 Step 1: Data Models (Schemas)
**File**: `app/models/schemas.py`

Refactor `ChatRequest` to be a Polymorphic model or a Union, containing:
1.  **Common**: `conversation_id`, `message` (user query), `mode`.
2.  **Product Mode Specifics**:
    - `product_id`: str
    - `product_content`: str (The knowledge base for this session)
3.  **Librarian Mode Specifics**:
    - `domain_id`: str
    - `product_metadata_list`: List[ProductMetadata]
    - `system_prompt`: str (Optional - allow overriding default librarian prompt)

Defining strict Pydantic models ensures we validate inputs *before* they reach logic.

## 🧠 Step 2: Conversation Manager Logic
**File**: `app/services/conversation_manager.py`

**Major Changes**:
- **Remove** storing `system` prompt in the message history list inside DB/Dict.
- **Store only**: User messages and Assistant messages.
- **Why**: System prompt in V1 is *dynamic* (depends on `product_content` passed in Request), so it shouldn't be persisted permanently in the conversation history which might outlive the request payload.
- **Sliding Window**: Implement `_trim_history` to keep only last N messages (e.g., 6).

## ⚙️ Step 3: Context & Prompt Engine
**File**: `app/services/prompt_engine.py` (New File)

Create a service capable of:
1.  `build_system_prompt(mode, context_data)`
    - If Mode == Product: Use Template A + `product_content`.
    - If Mode == Librarian: Use Template B + `product_metadata_list`.
2.  `build_messages_for_openai(system_prompt, history, user_msg)`
    - Combine: `[System] + [History] + [User Message]` -> API input.

## 🚀 Step 4: OpenAI Service (Responses API)
**File**: `app/services/openai_service.py`

- Implement `_call_openai_responses`.
- Use strict interface: `client.responses.create`.
- Parameters to support:
  - `model`
  - `input` (list of messages)
  - `max_output_tokens` (Note: strict naming from V1 doc)
  - `metadata` (passing context info)
- **Constraint**: Ensure the installed `openai` SDK supports this. If experimental, ensure correct method signatures are used.

## 🚀 Step 5: API Endpoint Routing
**File**: `app/api/v1/endpoints/chat.py`

- Update `/chat` signature.
- Logic:
    1. Parse Request.
    2. `convo_manager.get_history(id)`
    3. `prompt_engine.build_system_prompt(req)`
    4. `openai_service.chat(...)`
    5. `convo_manager.add_message(user)`
    6. `convo_manager.add_message(assistant)`
    7. Return result.

## ✅ Verification
- Create test scripts (curl/python) for Mode 1.
- Create test scripts for Mode 2.
- Verify "Hallucination" check (ask something outside product content).
