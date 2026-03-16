from fastapi.testclient import TestClient
from unittest.mock import MagicMock
import sys
import os

# Add local directory to sys.path
sys.path.append(os.getcwd())

from app.main import app
from app.api.v1.endpoints import chat
from app.models.schemas import LLMResult, TokenUsage

# Mock OpenAI Service
mock_openai = MagicMock()
mock_llm_result = LLMResult(
    id="mock_id",
    model="mock_model",
    content="This is a mocked response",
    usage=TokenUsage(input_tokens=100, output_tokens=100, total_tokens=200)
)
mock_openai.chat_completion.return_value = mock_llm_result

# Override dependency
chat.openai_service = mock_openai

client = TestClient(app)

def test_expert_mode_finance():
    print("\n--- Testing Expert Mode (Finance) ---")
    payload = {
        "message": "Should I buy Apple stock?",
        "mode": "expert",
        "domain_id": "finance"
    }
    response = client.post("/api/v1/chat", json=payload)
    print(f"Status: {response.status_code}")
    
    # Debug response if not 200
    if response.status_code != 200:
        print(response.json())
    
    assert response.status_code == 200
    
    args, kwargs = mock_openai.chat_completion.call_args
    system_prompt = kwargs.get('messages')[0]["content"]
    print(f"System Prompt Snippet: {system_prompt[:50]}...")
    assert "chuyên gia tài chính phố Wall" in system_prompt

def test_product_mode_librarian_fallback():
    print("\n--- Testing Product Mode (No ID - Librarian) ---")
    # Case A: No product_id -> Acts as Librarian using internal list
    payload = {
        "message": "Suggest a python book",
        "mode": "product"
    }
    response = client.post("/api/v1/chat", json=payload)
    print(f"Status: {response.status_code}")
    assert response.status_code == 200
    
    args, kwargs = mock_openai.chat_completion.call_args
    system_prompt = kwargs.get('messages')[0]["content"]
    print(f"System Prompt Snippet: {system_prompt[:50]}...")
    assert "Thủ thư thông thái" in system_prompt
    assert "Sách Python Cơ Bản" in system_prompt # Internally loaded

def test_product_mode_hybrid():
    print("\n--- Testing Product Mode (With ID - Hybrid) ---")
    # Case B: Has product_id -> Loads content from internal source
    payload = {
        "message": "What is chapter 1?",
        "mode": "product",
        "product_id": "book_python_101"
    }
    response = client.post("/api/v1/chat", json=payload)
    print(f"Status: {response.status_code}")
    assert response.status_code == 200
    
    args, kwargs = mock_openai.chat_completion.call_args
    system_prompt = kwargs.get('messages')[0]["content"]
    print(f"System Prompt Snippet: {system_prompt[:50]}...")
    assert "trợ lý AI chuyên sâu về sản phẩm: book_python_101" in system_prompt or "Trợ lý AI chuyên sâu về sản phẩm" in system_prompt
    assert "TÁC GIẢ: NGUYỄN VĂN A" in system_prompt # Content loaded

if __name__ == "__main__":
    try:
        test_expert_mode_finance()
        test_product_mode_librarian_fallback()
        test_product_mode_hybrid()
        print("\n✅ Verification V1.1 Successful!")
    except Exception as e:
        print(f"\n❌ Verification Failed: {e}")
        import traceback
        traceback.print_exc()
