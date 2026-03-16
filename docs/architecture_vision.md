# Strategic Architecture Vision: Multi-LLM Chat Platform

 [!CAUTION]
> **FUTURE VISION NOTICE**: This document represents the long-term architectural goal (V2+). 
> For the current **V1.3 Implementation**, please refer to `docs/ai_chatbot_backend_v1.md`.
> Current constraints: OpenAI only, PostgreSQL for mappings, YAML for static data.

> **Source**: Consolidated requirements from project planning phase.
> **Core Philosophy**: "Chat Platform with Multi-LLM Support", NOT an "AI Agent System".

## 1. Ultimate Goal (The "What")
Build a robust **Backend Chatbot Platform** with the following characteristics:

### ✅ In Scope (Must Have)
- **User Management**: Authentication and user profiles.
- **Conversation Management**: Persistent storage (Database) for history.
- **Chatbot / Persona Management**: Configurable instructions and settings per bot.
- **Context Management**: Smart context handling via Sliding Window and Summarization.
- **Token Tracking**: Detailed token usage and cost monitoring.
- **Multi-LLM Provider Support**: Seamless switching between OpenAI, Google Gemini, Anthropic Claude.

### ❌ Out of Scope (Explicitly Excluded)
- **Agents**: No autonomous loops or planning systems.
- ~~**Tool Calling**~~: ✅ **IMPLEMENTED in V1.2** - `search_products` function calling for recommendations.
- **Complex Planners/Workflows**: No ReAct or intricate chain-of-thought planning loops.

## 2. Architectural Decisions
The shift to "Multi-LLM" requires LLMs to be treated as interchangeable engines, not the system core.

### 2.1. Abstraction Layer (The "How")
Upper layers must **NEVER** know about specific provider SDKs (OpenAI, Gemini, Claude).
- **Forbidden**: Accessing `response.output_text`, `candidates`, `content[0]`.
- **Required**: All interactions must go through an internal interface.

### 2.2. Neutral Language
The internal system speaks only in standardized formats:
- **Input**: Standardized `messages`, `instruction`.
- **Output**: Standardized `LLMResult` containing `content` and `TokenUsage`.

### 2.3. Data-Driven Configuration
Chatbots determine the LLM, not the code.
- **Bad**: Hardcoding `model="gpt-4o-mini"`.
- **Good**: `Chatbot` entity in DB has `provider="openai"` and `model="gpt-4.1"`. `ChatService` simply reads this config.

## 3. Target Architecture

```mermaid
graph TD
    API[FastAPI Route] --> CS[ChatService]
    CS --> CM[ConversationManager]
    CS --> Router[LLMRouter / LLMService]
    
    subgraph "Orchestration Layer"
    CS
    end
    
    subgraph "State Layer"
    CM
    end
    
    subgraph "Abstraction Layer"
    Router
    end
    
    Router --> OA[OpenAI Adapter]
    Router --> GA[Gemini Adapter]
    Router --> CA[Claude Adapter]
```

### Component Roles

#### **ChatService (Business Orchestrator)**
- **Knows**: User, Chatbot, Conversation ID.
- **Decides**: Which Chatbot config to use, which Instruction to load.
- **Ignorant of**: Specific SDKs (No OpenAI/Gemini import).

#### **ConversationManager (State Engine)**
- **Responsibilities**: Storage, Summarization, Sliding Window.
- **Ignorant of**: Providers, Models, Costs.

#### **LLMService / LLMRouter (The Heart)**
- **Responsibilities**:
  - Accept standardized input.
  - Select the correct Adapter based on string config.
  - Return standardized `LLMResult`.

## 4. Data Standardization

### Standard Input
The Router and Adapters utilize a common input format:
- `instruction`: `str`
- `messages`: `List[{ role: str, content: str }]`

### Standard Output (`LLMResult`)
- `id`: `str`
- `model`: `str` (The actual model used)
- `content`: `str` (The text reply)
- `usage`: `TokenUsage` (Standardized token counts)

## 5. Database Concepts
The database schema will support the abstraction:

- **Chatbot Table**: `id`, `name`, `provider` (enum), `model` (string), `instruction`, `config` (JSON).
- **Conversation Table**: `id`, `user_id`, `chatbot_id`, `summary`, `total_token_usage`.

## 6. Development Roadmap

### ✅ Completed (V1.3)
- **OpenAI Stateful Conversations**: Using OpenAI's built-in conversation memory.
- **Function Calling (Tools)**: `search_products` tool for dynamic recommendations.
- **Clean Context Architecture**: System prompts without hardcoded data.
- **PostgreSQL Database**: Persist conversation mappings and message history.
- **JWT Authentication**: Decode tokens for user identification.

### 🔮 Phase 8+ (Future)
1.  **Abstraction**: Refactor `OpenAIService` into generic `LLMService` with adapters.
2.  **Multi-LLM**: Add Gemini, Claude adapters with manual history fallback.
3.  **Multi-Chatbot**: Support multiple bot definitions from database.
4.  **Alembic Migrations**: Database schema versioning.
