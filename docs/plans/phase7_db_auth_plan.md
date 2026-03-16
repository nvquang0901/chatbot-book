# Phase 7 Implementation Plan: Auth & Database Persistence

## 1. Overview
Object: Move from in-memory (ephemeral) storage to persistent storage for conversation mappings and implement user identification.

## 2. Technical Decisions (Proposal)

### A. Database Engine
**Decision: PostgreSQL (Async)**
- **Why**: Production-grade reliability, requested by user.
- **Library**: `SQLModel` + `asyncpg`.
- **Infrastructure**: Run via Docker Compose locally.

### B. Authentication
**Strategy: Stateless JWT Decoding**
- **Mechanism**: Frontend sends `Authorization: Bearer <token>` or `X-User-ID` header.
- **Backend**: 
  - Decodes token (if present) to extract `sub` (user_id).
  - If no token (Guest), uses `anonymous` ID.

## 3. Database Schema

### Table: `conversation_mappings`

| Column | Type | Key | Description |
|--------|------|-----|-------------|
| `our_conversation_id` | String | PK | `conv_{mode}_{context}_{user_id}` |
| `openai_conversation_id` | String | | The ID returned by OpenAI |
| `user_id` | String | Index | To list user's history |
| `mode` | String | | 'product' or 'expert' |
| `context_id` | String | | product_id or domain_id |
| `created_at` | DateTime | | Default UTC Now |
| `last_used_at` | DateTime | | Updated on access |

### Table: `conversation_messages` (Backup/Future Proofing)

| Column | Type | Key | Description |
|--------|------|-----|-------------|
| `id` | UUID | PK | Unique message ID |
| `our_conversation_id` | String | FK | Link to mapping table |
| `role` | String | | 'user', 'assistant', 'system' |
| `content` | Text | | The actual message content |
| `created_at` | DateTime | | Timestamp |

## 4. Implementation Steps

### Step 1: Infrastructure (Docker)
- Update `docker-compose.yml` to include `postgres` service (ver 15-alpine).
- Configure `.env` with `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`.

### Step 2: Dependencies
- Add `sqlmodel`, `asyncpg`, `pyjwt` to `requirements.txt`.

### Step 3: Database Setup
- Create `app/core/database.py`: Async engine setup (`postgresql+asyncpg://...`).
- Create `app/models/db_models.py`: SQLModel definitions for `ConversationMapping` and `ConversationMessage`.

### Step 4: Service Refactoring
- **Refactor ConversationMappingService** (Renaming to `ConversationService` recommended?):
  - Replace Dict with Database Query logic.
  - Implement `get_mapping` and `save_mapping`.
  - **New**: Implement `save_message(our_conv_id, role, content)` to log history asynchronously.

### Step 5: Auth Middleware
- Create `app/api/deps.py` for user identification.

### Step 6: Update Endpoints
- Inject `user_id`.
- Update logic to:
  1. Save User Message to DB.
  2. Call OpenAI.
  3. Save Assistant Reply to DB.

## 5. Discussion Points (Resolved)
1. **Migrations**: Use `SQLModel.metadata.create_all(engine)` on startup for simplicity. Alembic deferred to Phase 8.
2. **Connection Pooling**: Default `asyncpg` settings; adjust later based on traffic.
3. **JWT Source**: External backend; we only decode, no validation.
4. **Guest Mode**: No limits for now; future consideration for large conversations.
5. **Message Backup**: Only `user` + `assistant` roles; no `system` messages.
6. **Service Naming**: Rename `ConversationMappingService` → `ConversationService`.

## 6. Verification Plan

### 6.1 Infrastructure Check
**Command**: `docker-compose ps`
- **Expected**: `postgres` container running, healthy.

### 6.2 Database Connection Test
**Command**: `python3 -c "from app.core.database import engine; print('DB OK')"`
- **Expected**: No errors, prints "DB OK".

### 6.3 Integration Test Script
**File**: `tests/verify_phase7_persistence.py` (NEW)
**Command**: `python3 tests/verify_phase7_persistence.py`
**Test Steps**:
1. Send chat request to `/chat/product`.
2. Verify HTTP 200 OK.
3. Query `conversation_mappings` table directly.
4. Assert row exists with correct `user_id`, `mode`, `context_id`.
5. Query `conversation_messages` table.
6. Assert 2 rows exist (user + assistant).

### 6.4 Auth Test
**Test Steps**:
1. Request WITHOUT token → `user_id` = "anonymous".
2. Request WITH valid JWT header → `user_id` extracted from token `sub`.

### 6.5 Manual Verification
1. **Docker Check**: Run `docker ps` - see postgres running.
2. **DB GUI**: Connect to `localhost:5432` with credentials from `.env`.
3. **Query Data**: `SELECT * FROM conversation_mappings LIMIT 5;`
