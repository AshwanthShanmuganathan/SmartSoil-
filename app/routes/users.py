from fastapi import APIRouter, Depends, HTTPException, status
from bson import ObjectId
from datetime import datetime
from app.models.user import UserResponse, UserUpdate, UserInDB
from app.middleware.auth import get_current_user
from app.database import get_collection

router = APIRouter()


@router.get("/profile", response_model=UserResponse)
async def get_profile(current_user: UserInDB = Depends(get_current_user)):
    """Get current user's profile"""
    return UserResponse(**current_user.model_dump())


@router.put("/profile", response_model=UserResponse)
async def update_profile(
    user_update: UserUpdate,
    current_user: UserInDB = Depends(get_current_user)
):
    """Update current user's profile"""
    users_collection = get_collection("users")
    
    # Prepare update data
    update_data = user_update.model_dump(exclude_unset=True)
    if not update_data:
        return UserResponse(**current_user.model_dump())
    
    # Check if username is being changed and if it's available
    if "username" in update_data:
        existing = await users_collection.find_one({
            "username": update_data["username"],
            "_id": {"$ne": ObjectId(current_user.id)}
        })
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already taken"
            )
    
    update_data["updated_at"] = datetime.utcnow()
    
    # Update user
    await users_collection.update_one(
        {"_id": ObjectId(current_user.id)},
        {"$set": update_data}
    )
    
    # Get updated user
    updated_user = await users_collection.find_one({"_id": ObjectId(current_user.id)})
    updated_user["_id"] = str(updated_user["_id"])
    
    return UserResponse(**updated_user)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user_by_id(user_id: str):
    """Get user by ID (public profile)"""
    users_collection = get_collection("users")
    
    try:
        user = await users_collection.find_one({"_id": ObjectId(user_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user ID"
        )
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    user["_id"] = str(user["_id"])
    return UserResponse(**user)
