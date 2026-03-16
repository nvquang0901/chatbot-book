"""
Phase 7 Verification: Test JWT Authentication.
Creates self-signed JWT tokens and tests auth middleware.
"""
import jwt
import httpx
import asyncio
from datetime import datetime, timedelta

BASE_URL = "http://127.0.0.1:8000/api/v1"

# Test secret (for self-signed tokens - NOT for production)
TEST_SECRET = "test_secret_key"


def create_test_jwt(user_id: str, expires_minutes: int = 30) -> str:
    """
    Create a self-signed JWT token for testing.
    """
    payload = {
        "sub": user_id,  # Standard claim for user ID
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(minutes=expires_minutes)
    }
    token = jwt.encode(payload, TEST_SECRET, algorithm="HS256")
    return token


async def test_anonymous():
    """Test 1: No auth header -> should use 'anonymous'"""
    print("\n" + "="*60)
    print("🧪 TEST 1: Anonymous (No Auth Header)")
    print("="*60)
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{BASE_URL}/chat/product",
            json={"message": "Test anonymous user"}
        )
        
        print(f"Status: {resp.status_code}")
        if resp.status_code == 200:
            data = resp.json()
            print(f"✅ Response OK")
            print(f"   Conv ID hint: ...{data['conversation_id'][-20:]}")
        else:
            print(f"❌ Error: {resp.text}")


async def test_x_user_id_header():
    """Test 2: X-User-ID header -> should use that ID"""
    print("\n" + "="*60)
    print("🧪 TEST 2: X-User-ID Header")
    print("="*60)
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{BASE_URL}/chat/product",
            headers={"X-User-ID": "header_user_456"},
            json={"message": "Test X-User-ID header"}
        )
        
        print(f"Status: {resp.status_code}")
        if resp.status_code == 200:
            print(f"✅ Response OK")
            # Should see 'header_user_456' in DB
        else:
            print(f"❌ Error: {resp.text}")


async def test_jwt_bearer_token():
    """Test 3: Authorization: Bearer <JWT> -> should decode and use 'sub'"""
    print("\n" + "="*60)
    print("🧪 TEST 3: JWT Bearer Token")
    print("="*60)
    
    # Create JWT with specific user_id
    user_id = "jwt_user_789"
    token = create_test_jwt(user_id)
    print(f"   Generated JWT for user: {user_id}")
    print(f"   Token (first 50 chars): {token[:50]}...")
    
    # Decode to show payload (for demo)
    payload = jwt.decode(token, options={"verify_signature": False})
    print(f"   Decoded payload: {payload}")
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            f"{BASE_URL}/chat/product",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": "Test JWT Bearer token"}
        )
        
        print(f"Status: {resp.status_code}")
        if resp.status_code == 200:
            print(f"✅ Response OK - JWT auth working!")
        else:
            print(f"❌ Error: {resp.text}")


async def verify_db_records():
    """Check DB for all test user records"""
    print("\n" + "="*60)
    print("📊 VERIFY: Check DB Records")
    print("="*60)
    print("Run this command to check:")
    print('docker exec chatbot_db psql -U chatbot -d chatbot_db -c "SELECT our_conversation_id, user_id FROM conversation_mappings ORDER BY created_at DESC LIMIT 5;"')


async def main():
    print("\n🔐 PHASE 7 VERIFICATION: JWT Authentication")
    print("="*60)
    print("⚠️  Make sure server is running: uvicorn app.main:app --reload")
    print("="*60)
    
    await test_anonymous()
    await test_x_user_id_header()
    await test_jwt_bearer_token()
    await verify_db_records()
    
    print("\n" + "="*60)
    print("✅ VERIFICATION COMPLETE")
    print("="*60)


if __name__ == "__main__":
    asyncio.run(main())
