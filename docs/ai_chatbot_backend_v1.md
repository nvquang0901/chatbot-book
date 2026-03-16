# AI Chatbot Backend – Responses API v1.3

## Hệ thống Chatbot 2 Chế độ (Updated)

> Tài liệu này mô tả thiết kế backend chatbot phiên bản v1.3, được cập nhật theo yêu cầu nghiệp vụ:
>
> 1.  **Product Mode (Hybrid):** Kết hợp khả năng tư vấn chung (Librarian) và giải thích chi tiết sản phẩm.
> 2.  **Expert Mode (Domain Expert):** Chuyên gia lĩnh vực với System Prompt tĩnh (lưu trong YAML).
> 3.  **Function Calling (Tools):** AI tự động gọi `search_products` để tìm kiếm và gợi ý động.
> 4.  **Clean Context:** System prompts không chứa hardcoded data, dùng tools để tra cứu.
> 5.  **PostgreSQL Persistence:** Lưu conversation mappings và message backup.
> 6.  **JWT Authentication:** Xác thực user qua token hoặc fallback về anonymous.
---

## 1. Mục tiêu & Nguyên tắc

- **Backend kiểm soát nội dung:** Chatbot chỉ nói những gì được phép.
- **Frontend định đoạt hiển thị:** Backend chỉ trả text + metadata (list product_id), Frontend render thẻ sách/khóa học.
- **Không ảo giác (Hallucination):** Kiểm soát nguồn dữ liệu chặt chẽ.

---

## 2. API Endpoints & Data Models

### 2.1 Endpoints

#### **POST /api/v1/chat/product** - Product Mode
Dành cho tư vấn sản phẩm (Librarian hoặc Product Expert)

**Request Body:**
```json
{
  "message": "Nội dung câu hỏi",
  "product_id": "python_basics"      // [Optional] Nếu có: Expert mode, không có: Librarian mode
}
```

> [!NOTE]
> **Conversation ID**: Backend tự động tạo theo pattern `conv_product_{product_id|general}_{user_id}`  
> (`user_id` lấy từ JWT token hoặc fallback về `"anonymous"`)

#### **POST /api/v1/chat/expert** - Expert Mode
Dành cho tư vấn chuyên gia theo lĩnh vực

**Request Body:**
```json
{
  "message": "Nội dung câu hỏi",
  "domain_id": "finance"             // [Required] finance|tech|law|education|health|marketing
}
```

> [!NOTE]
> **Conversation ID**: Backend tự động tạo theo pattern `conv_expert_{domain_id}_{user_id}`

> [!IMPORTANT]
> **Conversation Isolation**: Mỗi mode có conversation riêng biệt để tránh context mixing.
> - Product conversations (về sách Python) ≠ Expert conversations (về tài chính)
> - Backend quản lý conversation_id hoàn toàn, Frontend không cần quan tâm

### 2.2 Chat Response (Output)

**Cả 2 endpoint đều trả về cùng format:**

```json
{
  "id": "resp_abc123",
  "model": "gpt-4o-mini",
  "answer": "Nội dung trả lời từ chatbot...",
  "recommended_products": ["python_basics", "web_development_fullstack"], // Nếu có
  "usage": {
    "input_tokens": 150,
    "output_tokens": 80,
    "total_tokens": 230
  }
}
```

**Giải thích các trường:**
- `id`: Unique identifier của response (OpenAI conversation_id)
- `model`: Model đã sử dụng (từ OpenAI)
- `answer`: Nội dung text trả lời
- `recommended_products`: List các `product_id` được gợi ý (trích xuất từ Tool call results)
- `usage`: Thông tin token usage (input, output, total)
- `usage`: Thông tin token usage (input, output, total)


---

## 3. Chi tiết 2 Chế độ hoạt động

**LƯU Ý QUAN TRỌNG:** Toàn bộ dữ liệu sản phẩm (ID, Tóm tắt, Nội dung chi tiết) được lưu trữ **nội bộ trong Source Code** (File cấu hình), Frontend không cần gửi lên.

### 3.1 Chế độ 1: Product Mode (Chế độ Sản Phẩm & Tư Vấn)

Đây là chế độ mặc định, đóng vai trò "Thủ thư kiêm Trợ lý sản phẩm". Hành vi thay đổi dựa trên input `product_id`.

#### Trường hợp A: Không có `product_id` (Tư vấn chung / Librarian)
- **Vai trò:** Thủ thư (Librarian).
- **Nhiệm vụ:** Sử dụng **Function Calling** (`search_products` tool) để tìm kiếm sản phẩm phù hợp.
- **Prompt Logic:** "Bạn là thủ thư. Sử dụng công cụ `search_products` để tìm kiếm khóa học phù hợp."
- **Clean Context:** System prompt KHÔNG chứa danh sách sản phẩm hardcoded.

#### Trường hợp B: Có `product_id` (Chi tiết sản phẩm)
- **Nhiệm vụ:** Lookup thông tin chi tiết (`content`) của `product_id` từ **Internal Source** (`app/data/products.yml`) để trả lời.
- **Xử lý ngoại lệ:** Nếu hỏi lạc đề → sử dụng `search_products` tool để gợi ý sách khác.
    - **Ví dụ:** Đang xem sách "Python" mà hỏi về "React" → Chatbot gọi `search_products("React")` → trả về "Khóa này không dạy React, nhưng bạn có thể tham khảo khóa Web Fullstack..." (kèm `recommended_products`).

### 3.2 Chế độ 2: Expert Mode (Chuyên gia Lĩnh vực)

**Vai trò**: Chuyên gia trong 1 lĩnh vực cụ thể (Tài chính, Tech, Pháp luật, Giáo dục, Sức khỏe, Marketing)

**Cách hoạt động:**
- Frontend gửi `domain_id` (VD: `finance`, `tech`, `law`)
- Backend load **System Prompt tĩnh** từ `app/data/expert_prompts.yml`
- LLM đóng vai chuyên gia trong lĩnh vực đó

**Đặc điểm:**
- ❌ KHÔNG liên quan đến product data
- ✅ Chỉ tư vấn chuyên môn thuần túy
- ✅ Có disclaimer riêng theo từng domain (VD: "Tôi không phải cố vấn tài chính...")

**Ví dụ:**
```json
Request: {
  "message": "Nên đầu tư vào cổ phiếu nào?",
  "domain_id": "finance"
}

System Prompt (from expert_prompts.yml):
"Bạn là chuyên gia tài chính...
DISCLAIMER: Đây chỉ là thông tin tham khảo, không phải lời khuyên đầu tư..."
```



## 4. Cấu trúc Dữ liệu (YAML Storage)

Dữ liệu tĩnh được tách biệt khỏi mã nguồn, lưu trữ tại thư mục `app/data/`.

### 4.1 Expert Prompts (`app/data/expert_prompts.yml`)
```yaml
finance: |
  Bạn là chuyên gia tài chính...
  Phong cách: Chuyên nghiệp.

tech: |
  Bạn là kỹ sư phần mềm...
```

### 4.2 Product Data (`app/data/products.yml`)
```yaml
book_python_101:
  title: "Sách Python Cơ Bản"
  desc: "Sách nhập môn..."
  content: |
    CHƯƠNG 1...
    NỘI DUNG CHI TIẾT...

course_ai_advanced:
  title: "Khóa học AI"
  desc: "Deep Learning..."
  content: |
    SYLLABUS...
```



(Chi tiết xem phần 3.2 và 4.1)

---

## 4.5 Function Calling Tools (`app/services/tools.py`)

> [!IMPORTANT]
> **Phase 6.5**: Sử dụng OpenAI Function Calling để AI tự động tra cứu sản phẩm.

### Tool Schema
```python
TOOLS_SCHEMA = [
    {
        "type": "function",
        "name": "search_products",
        "description": "Search for courses/products in our catalog",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search keyword"}
            },
            "required": ["query"]
        }
    }
]
```

### Tool Execution Loop
```
User Message → OpenAI API (with tools)
      ↓
AI decides to call tool? 
├─ Yes → Backend executes search_products(query)
│        → Submit tool output back to OpenAI
│        → AI generates final response (loop if needed)
└─ No  → Return text response directly
```

### Recommendation Extraction
- Tool results contain `[{"id": "python_basics", "title": "..."}]`
- Backend extracts `product_id` list from tool results
- Populates `recommended_products` field in response

---

## 5. Quản lý Cuộc hội thoại (Conversation Management)

### 5.1 OpenAI Conversations API (Stateful)

**V1.2 sử dụng OpenAI's built-in conversation state management thay vì tự quản lý history.**

#### Kiến trúc Dual ID Mapping

```
Frontend Request
      ↓
Backend tạo our_conversation_id  
(Pattern: conv_{mode}_{context}_{user_id})
      ↓
Mapping Service: our_id → openai_id
      ↓
   Exists?
   ├─ Yes → Use existing OpenAI conversation_id
   └─ No  → Create new OpenAI conversation (with system_prompt)
      ↓
OpenAI Responses API
(Stateful - tự động load history)
```

#### Dual Conversation ID
1. **Our ID** (Readable, Deterministic):
   - Pattern: `conv_product_{product_id}_{user_id}`
   - Pattern: `conv_expert_{domain_id}_{user_id}`
   - Example: `conv_product_python_basics_anonymous`

2. **OpenAI ID** (Internal):
   - OpenAI's conversation object ID
   - Example: `oai_conv_abc123xyz`
   - Persistent indefinitely

3. **Mapping Table** (In-Memory Phase 6, Database Phase 7):
   ```
   {
     "conv_product_python_basics_anonymous": "oai_conv_abc123",
     "conv_expert_finance_anonymous": "oai_conv_xyz789"
   }
   ```

### 5.2 System Prompt Strategy

> [!IMPORTANT]
> **System prompt chỉ được gửi MỘT LẦN khi tạo conversation mới.**

**Lý do:**
- OpenAI Conversations API tự lưu system prompt trong conversation context
- Subsequent turns chỉ cần gửi user message
- Tối ưu token usage

**Flow:**
```python
# Turn 1: Create conversation
openai.conversations.create()
openai.responses.create(
    conversation_id=conv_id,
    input=[{"role": "system", "content": system_prompt}]
)

# Turn 2+: Chỉ gửi user message
openai.responses.create(
    conversation_id=conv_id,  # OpenAI tự load history + system prompt
    input=[{"role": "user", "content": "New message"}]
)
```

### 5.3 Conversation Isolation

Mỗi combination (mode + context + user) có conversation riêng:

| Mode    | Context         | User_ID   | Conversation ID                           |
|---------|-----------------|-----------|-------------------------------------------|
| Product | python_basics   | user123   | `conv_product_python_basics_user123`     |
| Product | general         | user123   | `conv_product_general_user123`           |
| Expert  | finance         | user123   | `conv_expert_finance_user123`            |

**Lợi ích:**
- ✅ Tránh context mixing (Python course ≠ Finance advice)
- ✅ Mỗi topic có history riêng, coherent
- ✅ User có thể chat song song nhiều topics

### 5.4 Stateless Backend

> [!NOTE]
> Backend **KHÔNG** lưu conversation history. OpenAI quản lý 100%.

**Removed Components:**
- ❌ `ConversationManager` - Không còn cần
- ❌ Manual history tracking
- ❌ `build_messages()` method

**New Components:**
- ✅ `ConversationMappingService` - Chỉ lưu mapping (lightweight)

---

## 6. Quy trình Xử lý (Flow)

1. **Frontend** gửi Request:
   - Product Mode: `POST /api/v1/chat/product`
   - Expert Mode: `POST /api/v1/chat/expert`

2. **Backend - Generate Our Conversation ID**:
   - Pattern: `conv_{mode}_{context}_{user_id}`
   - Example Product: `conv_product_python_basics_anonymous`
   - Example Expert: `conv_expert_finance_anonymous`

3. **Conversation Mapping Service**:
   - Lookup: `our_id` → `openai_id`
   - If NOT exists:
     - Build system prompt via PromptEngine
     - Create OpenAI conversation với system prompt
     - Save mapping

4. **OpenAI Stateful API Call (with Tools)**:
   - Gọi `chat_stateful_with_tools(conversation_id, message, tools)`
   - **Tool Execution Loop:**
     - Nếu AI gọi `search_products` → Backend execute → Submit output
     - Repeat cho đến khi AI trả về text response
   - OpenAI tự động include:
     - System prompt (đã lưu từ lần tạo conversation)
     - Toàn bộ messages trước đó

5. **Backend**:
   - Extract `recommended_products` từ tool call results
   - Return final response

6. **Frontend**: 
   - Nhận phản hồi
   - Hiển thị text và render UI sản phẩm dựa trên `recommended_products`

**Key Differences từ V1.1:**
- ❌ Không còn manual history management
- ❌ Không còn hardcoded product list trong System Prompt
- ✅ OpenAI Conversations API handle history
- ✅ Function Calling (Tools) cho dynamic recommendations
- ✅ Clean Context Architecture

---

## 7. Xác thực & Lưu trữ (Phase 7 - IMPLEMENTED)

Phần này đã được triển khai trong V1.3 để hỗ trợ quản lý người dùng và lưu lịch sử chat.

### 6.1 Xác thực Header (Authentication)
*   **Cơ chế:**
    *   Frontend gửi `user_id` thông qua Header (thay vì Body) để tăng bảo mật và tách biệt tầng transport.
    *   Header Key: `X-User-ID` (hoặc Authorization Bearer Token nếu tích hợp OAuth).
    *   Backend Middleware sẽ decode/validate header này trước khi vào controller.

### 6.2 Cấu trúc Database (Storage)

> [!NOTE]
> **Phase 7**: Schema này hỗ trợ dual ID mapping cho OpenAI Conversations API.

*   **Mục tiêu:** Lưu trữ conversation mappings và metadata phân theo User.
*   **Schema Dự kiến:**

    **Table `conversation_mappings`** (NEW - Phase 7):
    ```sql
    CREATE TABLE conversation_mappings (
        our_conversation_id VARCHAR(255) PRIMARY KEY,  -- conv_product_{context}_{user_id}
        user_id VARCHAR(100) NOT NULL,
        mode VARCHAR(50) NOT NULL,                     -- 'product' or 'expert'
        context VARCHAR(100),                          -- product_id or domain_id
        
        -- OpenAI Conversations API mapping
        openai_conversation_id VARCHAR(255),           -- OpenAI's conversation object ID
        
        -- Metadata
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        last_message_at TIMESTAMP,
        
        INDEX idx_user_mode (user_id, mode),
        INDEX idx_openai_conv (openai_conversation_id)
    );
    ```
    
    **Table `conversation_messages`** (Optional - for manual LLM providers):
    ```sql
    CREATE TABLE conversation_messages (
        id UUID PRIMARY KEY,
        our_conversation_id VARCHAR(255) REFERENCES conversation_mappings(our_conversation_id),
        role VARCHAR(20) NOT NULL,                     -- 'user', 'assistant', 'system'
        content TEXT NOT NULL,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        
        INDEX idx_conv_time (our_conversation_id, timestamp)
    );
    ```

*   **Luồng xử lý (Phase 7):**
    1. User gửi request với JWT token
    2. Backend decode JWT → extract `user_id`
    3. Generate `our_conversation_id = conv_{mode}_{context}_{user_id}`
    4. Query `conversation_mappings` table:
       - **If exists**: Use `openai_conversation_id` to continue conversation
       - **If not exists**: Create new OpenAI conversation, save mapping to DB
    5. Call OpenAI Conversations API với `openai_conversation_id`
    6. Update `last_message_at` timestamp

*   **Migration từ Phase 6:**
    - Phase 6: In-memory dict `{our_id: openai_id}`
    - Phase 7: Move to `conversation_mappings` table
    - Export existing mappings to database on deployment