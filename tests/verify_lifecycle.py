import httpx
import asyncio
import sys

BASE_URL = "http://127.0.0.1:8000/api/v1"

async def verify_lifecycle():
    print("🔬 STARTING LIFECYCLE VERIFICATION\n")
    print("--- Disclaimer: We act as 'anonymous' user without JWT ---")
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        
        # Scenario: User talks about 'Docker' for the first time
        product_id = "docker_kubernetes"
        print(f"\n1️⃣  Request 1: New Context (Product: {product_id})")
        print("   Expectation: Server should log '🆕 NEW Conversation' + 'Injecting System Prompt'")
        
        payload_1 = {
            "message": "What is Docker?",
            "product_id": product_id
        }
        try:
            resp_1 = await client.post(f"{BASE_URL}/chat/product", json=payload_1)
            resp_1.raise_for_status()
            print(f"   Status: {resp_1.status_code}")
            print(f"   Conv ID: {resp_1.json().get('conversation_id')}")
        except Exception as e:
            print(f"   ❌ Error: {e}")

        # Scenario: User continues talking about 'Docker'
        print(f"\n2️⃣  Request 2: Same Context (Product: {product_id})")
        print("   Expectation: Server should log '🔄 EXISTING Conversation' + 'Skipping System Prompt'")
        
        payload_2 = {
            "message": "How do I install it?",
            "product_id": product_id
        }
        try:
            resp_2 = await client.post(f"{BASE_URL}/chat/product", json=payload_2)
            resp_2.raise_for_status()
            print(f"   Status: {resp_2.status_code}")
            print(f"   Conv ID: {resp_2.json().get('conversation_id')}")
            
            # Check ID match
            if resp_1.json().get('conversation_id') == resp_2.json().get('conversation_id'):
                 print("   ✅ CLIENT CHECK: Conversation IDs MATCH. (Server reused the session)")
            else:
                 print("   ❌ CLIENT CHECK: IDs Do NOT Match. (Something is wrong)")
                 
        except Exception as e:
            print(f"   ❌ Error: {e}")
            
        print("\n🔎 PLEASE CHECK SERVER LOGS TO CONFIRM 'System Prompt' MESSAGES.")

if __name__ == "__main__":
    asyncio.run(verify_lifecycle())
