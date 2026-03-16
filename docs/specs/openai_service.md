# OpenAI Service Spec

**Responsibility**: Pure Wrapper for OpenAI API interactions.

## Core Methods

### `chat_completion`
- **Input**:
    - `messages`: List of dicts `[{role, content}]`
    - `max_output_tokens`: int (default 500)
- **Logic**:
    - Calls `client.responses.create` (V1 Requirement).
    - Checks `max_output_tokens` param.
- **Output**: `LLMResult` (Mapped from OpenAI response).

## Dependencies
- `openai` python library.
- Environment Variable `OPENAI_API_KEY`.
