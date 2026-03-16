"""
Verification script for Phase 6.5: Tool-based Recommendations.
Tests Function Calling in Product Mode.
"""
import asyncio
import httpx

BASE_URL = "http://127.0.0.1:8000/api/v1"

async def test_librarian_mode():
    """
    Test Case 1: Librarian Mode (No product_id)
    User asks for Python course recommendations.
    Expected: AI uses search_products tool and returns recommendations.
    """
    print("\n" + "="*60)
    print("🧪 TEST 1: Librarian Mode (General)")
    print("="*60)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{BASE_URL}/chat/product",
            json={
                "message": "Tôi muốn học lập trình Python, có khóa học nào phù hợp không?"
            }
        )
        
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Answer: {data['answer'][:200]}...")
            print(f"Recommended Products: {data['recommended_products']}")
            
            if data['recommended_products']:
                print("✅ SUCCESS: Recommendations extracted!")
            else:
                print("⚠️ WARNING: No recommendations in response (check server logs for tool calls)")
        else:
            print(f"❌ ERROR: {response.text}")


async def test_expert_mode_off_topic():
    """
    Test Case 2: Expert Mode with off-topic question.
    User is viewing Python Basics but asks about React.
    Expected: AI uses search_products to find React courses.
    """
    print("\n" + "="*60)
    print("🧪 TEST 2: Expert Mode (Off-topic Query)")
    print("="*60)
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{BASE_URL}/chat/product",
            json={
                "message": "Có khóa học về React không?",
                "product_id": "python_basics"  # Viewing Python but asking about React
            }
        )
        
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Answer: {data['answer'][:200]}...")
            print(f"Recommended Products: {data['recommended_products']}")
            
            if data['recommended_products']:
                print("✅ SUCCESS: Cross-sell recommendations working!")
            else:
                print("⚠️ WARNING: No recommendations (AI might have handled without tool)")
        else:
            print(f"❌ ERROR: {response.text}")


async def main():
    print("\n🔬 PHASE 6.5 VERIFICATION: Tool-based Recommendations")
    print("="*60)
    print("⚠️ Make sure server is running: uvicorn app.main:app --reload")
    print("="*60)
    
    await test_librarian_mode()
    await test_expert_mode_off_topic()
    
    print("\n" + "="*60)
    print("📋 VERIFICATION COMPLETE")
    print("Check server logs for 🔧 [TOOL CALL] messages")
    print("="*60)


if __name__ == "__main__":
    asyncio.run(main())
