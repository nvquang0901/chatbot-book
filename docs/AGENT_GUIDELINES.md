# Agent Guidelines

## 🤖 Rule of Operations

As an AI Agent working on this codebase, you must adhere to the following workflow to ensure documentation stays in sync with code.

### 1. Update Project Status
**Trigger**: After completing ANY meaningful coding task (e.g., finishing a Step in the Implementation Plan).
**Action**:
- Edit `docs/PROJECT_STATUS.md`.
- Mark relevant checkboxes as `[x]`.
- Add a line to "Recent Change Log" with what you did.

### 2. Maintain Specifications
**Trigger**: If you change the logic of a core service (ConversationManager, OpenAIService, etc.).
**Action**:
- Check if a corresponding file exists in `docs/specs/`.
- If yes, update it to reflect the *actual* implementation.
- If no, consider creating one if the logic is complex.

### 3. Read Verification
**Trigger**: Before starting a task.
**Action**:
- Read `docs/ai_chatbot_backend_v1.md` to ensure you understand the "Source of Truth" requirements.
- Read `docs/PROJECT_STATUS.md` to see where we are.

---
**Key Principle**: The code is the implementation, but `docs/` is the map. Keep the map updated.
