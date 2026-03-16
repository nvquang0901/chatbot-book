# Phase 6.5 Implementation Plan: Tool-based Recommendations

## Goal Description
Implement OpenAI Function Calling (Tools) to handle product recommendations dynamically. This replaces the hardcoded product list in system prompts with a "Clean Context" approach, ensuring the prompt remains lightweight and the system scalable.

## User Review Required
> [!IMPORTANT]
> **Logic Shift**: The "Librarian" system prompt will no longer contain the list of 15 products. It will be "blind" until it calls the `search_products` tool.
> **Dependency**: This relies on OpenAI's `tools` parameter support in the `chat.completions` (or `responses`) API.

## Proposed Chang

### Tool Definition
#### [NEW] [app/services/tools.py](file:///Users/phamthidung/Laptrinh/python-llms-api/app/services/tools.py)
- Define `search_products(query: str, category: Optional[str])` function.
- Implement logic to search within `DataLoader.get_products()` (simple text match).
- Define `TOOLS_SCHEMA` for OpenAI API.

### Service Layer
#### [MODIFY] [app/services/openai_service.py](file:///Users/phamthidung/Laptrinh/python-llms-api/app/services/openai_service.py)
- Update `chat_stateful` to accept `tools` argument.
- Implement the **Tool Execution Loop**:
  1. API returns `tool_calls`.
  2. Backend executes `search_products`.
  3. Backend submits tool output back to OpenAI with `tool_output` message.
  4. OpenAI generates final response.

#### [MODIFY] [app/services/prompt_engine.py](file:///Users/phamthidung/Laptrinh/python-llms-api/app/services/prompt_engine.py)
- **`LIBRARIAN_TEMPLATE`**: Remove `{str_product_list}`. Update instruction to "Always use the `search_products` tool to find relevant courses."
- **`PRODUCT_EXPERT_TEMPLATE`**: Add instruction "If user asks about other topics, use `search_products` to check availability."

### API Layer
#### [MODIFY] [app/api/v1/endpoints/chat.py](file:///Users/phamthidung/Laptrinh/python-llms-api/app/api/v1/endpoints/chat.py)
- In `product_chat_endpoint`:
  - Pass `tools=TOOLS_SCHEMA` to `chat_stateful`.
  - Extract recommendations from the **Tool Output** (or final text) to populate `recommended_products`.

## Verification Plan

### Automated Tests
- Create `tests/verify_tools.py`:
  - **Scenario 1 (Librarian)**: "Suggest a Python course".
    - Expect: Tool Call `search_products("Python")` -> Response "We have Python Basics...".
  - **Scenario 2 (Expert)**: Context "Python Basics". Input "Do you have React?".
    - Expect: Tool Call `search_products("React")` -> Response "Yes, Web Fullstack...".
