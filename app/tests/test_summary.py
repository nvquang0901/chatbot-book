# app/tests/test_summary.py

from app.services.openai_service import OpenAIService

fake_messages = [
    {"role": "user", "content": "Chào bạn"},
    {"role": "assistant", "content": "Xin chào, tôi có thể giúp gì?"},
    {"role": "user", "content": "Tôi muốn xây dựng backend chatbot bằng FastAPI"},
    {"role": "assistant", "content": "Bạn đang dùng OpenAI API đúng không?"},
    {"role": "user", "content": "Đúng rồi, tôi đang dùng Responses API"},
    {"role": "assistant", "content": "Bạn muốn hỗ trợ phần nào?"},
    {"role": "user", "content": "Tôi tên là Sinh - 35 tuổi, thích bóng rỏ và bóng đá duòng phố muốn quản lý hội thoại và tóm tắt khi quá dài"},
]

def main():
    service = OpenAIService()
    summary = service.summarize(fake_messages)

    print("=== SUMMARY RESULT ===")
    print(summary)

if __name__ == "__main__":
    main()
#test