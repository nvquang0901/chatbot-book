"""
API Dependencies - Phase 7.
User identification via JWT token decoding.
"""
from typing import Optional
from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt

from app.config import settings

# Security scheme for Swagger UI Authorize button
security = HTTPBearer(auto_error=False)


async def get_current_user_id(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> str:
    """
    Extract user_id from JWT token or fallback to anonymous.
    
    Priority:
    1. Bearer token from Authorize button -> decode JWT, extract 'sub'/'userId'
    2. Fallback -> "anonymous"
    
    Note: This is STATELESS decoding only. 
    Validation (signature, expiry) should be done by the auth provider.
    """
    
    # Debug: Log received credentials
    token = credentials.credentials if credentials else None
    print(f"🔍 [DEBUG] Bearer token: {token[:50] + '...' if token else None}")
    
    # Priority 1: Check Bearer token from security scheme
    if credentials and credentials.credentials:
        try:
            # Decode without verification (stateless - trust auth provider)
            # For production with signature verification, add: 
            # algorithms=["HS256"], key=settings.JWT_SECRET
            payload = jwt.decode(credentials.credentials, options={"verify_signature": False})
            user_id = payload.get("sub") or payload.get("user_id") or payload.get("userId")
            if user_id:
                print(f"🔐 [AUTH] Authenticated user: {user_id}")
                return str(user_id)
        except jwt.DecodeError as e:
            print(f"⚠️ [AUTH] Invalid JWT token: {e}")
            # Fall through to fallback
        except Exception as e:
            print(f"⚠️ [AUTH] Token decode error: {e}")
            # Fall through to fallback
    
    # Priority 2: Fallback to anonymous
    print("🔐 [AUTH] No auth token, using anonymous")
    return "anonymous"

