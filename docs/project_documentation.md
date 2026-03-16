# Project Developer Documentation: python-llms-api

## 1. Project Overview
**Name**: python-llms-api  
**Description**: A FastAPI-based backend for an AI Chatbot with two distinct modes: Product Mode (Hybrid Librarian/Expert) and Expert Mode (Domain Specialists). Uses OpenAI's API with strict control over responses.  
**Current Status**: V1.3 Complete. PostgreSQL persistence and JWT authentication implemented.

## 2. Technology Stack
- **Framework**: FastAPI
- **Language**: Python 3.13
- **LLM Provider**: OpenAI (Responses API)
- **Database**: PostgreSQL (async via asyncpg)
- **Key Libraries**:
  - `fastapi`, `uvicorn`: Web server
  - `openai>=2.12.0`: LLM Client
  - `sqlmodel`, `asyncpg`: Database ORM & driver (Phase 7)
  - `pyjwt`: JWT token decoding (Phase 7)
  - `pydantic`: Data validation
  - `python-dotenv`: Environment configuration
  - `pyyaml`: YAML data loading

## 3. Project Structure
```text
python-llms-api/
├── app/
│   ├── api/v1/
│   │   ├── endpoints/
│   │   │   ├── chat.py          # Main chat endpoint
│   │   │   └── health.py        # Health check
│   │   └── api.py               # Router aggregation
│   ├── models/
│   │   └── schemas.py           # Pydantic models (V1.1)
│   ├── services/
│   │   ├── conversation_mapping.py    # Dual ID mapping (Phase 6)
│   │   ├── openai_service.py          # OpenAI Conversations API wrapper
│   │   ├── prompt_engine.py           # System prompt builder (Clean Context)
│   │   ├── tools.py                   # Function Calling tools (Phase 6.5)
│   │   └── data_loader.py             # YAML data loader (Phase 5)
│   ├── data/                    # YAML data files
│   │   ├── products.yml         # 15 sample courses
│   │   └── expert_prompts.yml   # 6 domain experts
│   ├── config.py
│   └── main.py
├── docs/                        # Documentation
│   ├── ai_chatbot_backend_v1.md # Source of Truth
│   ├── PROJECT_STATUS.md
│   └── ...
└── requirements.txt
```

## 4. Key Components & Logic

### 4.1. Data Models (`app/models/schemas.py`)

**Request Models** (V1.2 - Separate endpoints):
- **`ProductChatRequest`**: For `/chat/product` endpoint
  - `message`: str (required)
  - `product_id`: Optional[str] - If present: Expert mode, if None: Librarian mode
- **`ExpertChatRequest`**: For `/chat/expert` endpoint
  - `message`: str (required)
  - `domain_id`: str (required) - One of: finance, tech, law, education, health, marketing

**Response Models**:
- **`ChatResponse`**: Shared response format for both endpoints
  - `id`, `model`, `answer`, `recommended_products`, `usage`
- **`LLMResult`**: Internal wrapper for LLM responses

### 4.2. Services

#### **`DataLoader` (`app/services/data_loader.py`)** (New in Phase 5)
- **Role**: Load and cache YAML data files
- **Pattern**: Singleton with lazy loading
- **Methods**:
  - `get_products()` - All products  
  - `get_product_by_id(id)` - Specific product
  - `get_expert_prompt(domain_id)` - Expert system prompt

#### **`ConversationService` (`app/services/conversation_service.py`)** (Phase 7)
- **Role**: Manage conversation mappings and message backup in PostgreSQL
- **Storage**: PostgreSQL (async via SQLModel)
- **Methods**:
  - `get_openai_id(our_id)` - Get OpenAI conversation_id (async)
  - `save_mapping(our_id, openai_id, user_id, mode, context_id)` - Save with metadata
  - `save_message(our_conv_id, role, content)` - Backup user/assistant messages
  - `exists(our_id)` - Check if mapping exists

#### **`Tools` (`app/services/tools.py`)** (New in Phase 6.5)
- **Role**: Define and execute OpenAI Function Calling tools
- **Components**:
  - `TOOLS_SCHEMA`: OpenAI-compatible tool definitions
  - `search_products(query, category)`: Search products in catalog
  - `execute_tool(name, args)`: Universal tool executor

#### **`PromptEngine` (`app/services/prompt_engine.py`)**
- **Role**: Build system prompts for different modes (Clean Context)
- **Logic**:
  - **Product Mode**: `build_product_prompt(product_id?)` - No hardcoded list (uses tools)
  - **Expert Mode**: `build_expert_prompt(domain_id)` - Static prompts from YAML

#### **`OpenAIService` (`app/services/openai_service.py`)**
- **Role**: Wrapper for OpenAI Conversations API (stateful) with Function Calling
- **Key Methods**: 
  - `create_conversation_with_prompt(system_prompt)` - Create new OpenAI conversation
  - `chat_stateful(conversation_id, message)` - Continue conversation (no tools)
  - `chat_stateful_with_tools(conversation_id, message)` - Continue with Function Calling loop
  - Uses `client.responses.create` with `conversation` and `tools` parameters

### 4.3. API Layer (`app/api/v1/endpoints/chat.py`)
**Endpoints**:
- `POST /chat/product` - Product/Librarian mode
- `POST /chat/expert` - Expert mode

**Orchestration** (with Function Calling):
1. Generate our_conversation_id (deterministic pattern)
2. Check ConversationMappingService for OpenAI conversation_id
3. If new: Create OpenAI conversation with system prompt
4. Call `chat_stateful_with_tools()` with tools enabled
5. Tool Execution Loop: Detect tool_calls → Execute → Submit output
6. Extract `recommended_products` from tool results
7. Return response with AI answer and recommendations

## 5. Important Implementation Details

> [!NOTE]
> **Data Storage**: V1.2 uses YAML files (`app/data/`) for products and expert prompts.

> [!NOTE]
> **Conversation Management**: Uses OpenAI Conversations API (stateful). Backend stores mappings in PostgreSQL.

> [!NOTE]
> **Authentication**: JWT tokens decoded from `Authorization: Bearer` header. Fallback to `X-User-ID` header or `"anonymous"`.

## 6. Current Capabilities (V1.1)

### Product Mode (with Function Calling)
- **With product_id**: Acts as Product Expert for that specific course
- **Without product_id**: Acts as Librarian using `search_products` tool
- **Off-topic handling**: Uses tool to find relevant courses dynamically

### Expert Mode
- 6 Domain Experts: Finance, Tech, Law, Education, Health, Marketing
- Static system prompts defined in YAML
- Domain-specific expertise with appropriate disclaimers

## 7. Next Steps (Phase 8 - Future)
1. **LLM Abstraction Layer**: Adapters for OpenAI, Gemini, Claude
2. **Alembic Migrations**: Database schema versioning
3. **Multi-Chatbot Support**: Multiple bot configurations from database
