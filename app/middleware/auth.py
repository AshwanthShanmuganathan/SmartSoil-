from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional
from bson import ObjectId
from app.services.auth_service import decode_token
from app.database import get_collection
from app.models.user import UserInDB, UserRole

security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> UserInDB:
    """Get current authenticated user"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    token = credentials.credentials
    payload = decode_token(token)
    
    if payload is None or payload.get("type") != "access":
        raise credentials_exception
    
    user_id: str = payload.get("sub")
    if user_id is None:
        raise credentials_exception
    
    # Get user from database
    users_collection = get_collection("users")
    user_data = await users_collection.find_one({"_id": ObjectId(user_id)})
    
    if user_data is None:
        raise credentials_exception
    
    user_data["_id"] = str(user_data["_id"])
    return UserInDB(**user_data)


async def get_current_active_user(
    current_user: UserInDB = Depends(get_current_user)
) -> UserInDB:
    """Get current active user"""
    return current_user


def require_role(*allowed_roles: UserRole):
    """Dependency to check if user has required role"""
    async def role_checker(current_user: UserInDB = Depends(get_current_user)) -> UserInDB:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions"
            )
        return current_user
    return role_checker


# Commonly used role dependencies
require_admin = require_role(UserRole.ADMIN)
require_expert = require_role(UserRole.EXPERT, UserRole.ADMIN)
require_farmer = require_role(UserRole.FARMER, UserRole.EXPERT, UserRole.ADMIN)
