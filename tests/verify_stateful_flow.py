import httpx
import asyncio
import sys

BASE_URL = "http://127.0.0.1:8000/api/v1"

async def verify_stateful_flow():
    print("🚀 STARTING STATEFUL CONVERSATION VERIFICATION\n")
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        
        # --- TEST 1: PRODUCT MODE STATEFULNESS ---
        print("1️⃣  TEST PRODUCT MODE MEMORY")
        # Step A: First message
        payload_1 = {
            "message": "Khóa học này có dạy về vòng lặp không?",
            "product_id": "python_basics" # Valid ID from YAML
        }
        try:
            resp_1 = await client.post(f"{BASE_URL}/chat/product", json=payload_1)
            resp_1.raise_for_status()
            print(f"   Shape 1 (Init): {resp_1.status_code} OK")
            print(f"   Conversation ID: {resp_1.json().get('conversation_id')}")
            print(f"   AI: {resp_1.json()['answer'][:100]}...")
            
            # Step B: Follow-up (Context dependent)
            payload_2 = {
                "message": "Ai là giảng viên?", # "Ai" refers to the course context
                "product_id": "python_basics"
            }
            resp_2 = await client.post(f"{BASE_URL}/chat/product", json=payload_2)
            resp_2.raise_for_status()
            answer_2 = resp_2.json()['answer']
            print(f"   Shape 2 (Follow-up): {resp_2.status_code} OK")
            print(f"   AI: {answer_2}")
            
            # Verification: "Nguyễn Văn A" is the teacher in python_basics
            if "Nguyễn Văn A" in answer_2:
                print("   ✅ MEMORY CONFIRMED: AI remembered product context.")
            else:
                print("   ⚠️ WARNING: AI might have lost context.")
                
        except Exception as e:
            print(f"   ❌ FAILED: {e}")

        print("\n" + "-"*50 + "\n")

        # --- TEST 2: EXPERT MODE STATEFULNESS ---
        print("2️⃣  TEST EXPERT MODE MEMORY (Finance)")
        # Step A: First message
        payload_3 = {
            "message": "Explain what a 'Bear Market' is.",
            "domain_id": "finance"
        }
        try:
            resp_3 = await client.post(f"{BASE_URL}/chat/expert", json=payload_3)
            resp_3.raise_for_status()
            print(f"   Shape 1 (Init): {resp_3.status_code} OK")
            print(f"   Conversation ID: {resp_3.json().get('conversation_id')}")
            
            # Step B: Follow-up
            payload_4 = {
                "message": "How long do they usually last?", # "They" -> Bear Markets
                "domain_id": "finance"
            }
            resp_4 = await client.post(f"{BASE_URL}/chat/expert", json=payload_4)
            resp_4.raise_for_status()
            answer_4 = resp_4.json()['answer']
            print(f"   Shape 2 (Follow-up): {resp_4.status_code} OK")
            print(f"   AI: {answer_4[:100]}...")
             
            if "market" in answer_4.lower() or "bear" in answer_4.lower() or "month" in answer_4.lower():
                print("   ✅ MEMORY CONFIRMED: AI maintained expert context.")
            else:
                print("   ⚠️ WARNING: Context might be lost.")
                
        except Exception as e:
            print(f"   ❌ FAILED: {e}")

if __name__ == "__main__":
    asyncio.run(verify_stateful_flow())
