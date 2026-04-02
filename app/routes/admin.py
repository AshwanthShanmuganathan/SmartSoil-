from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict
from bson import ObjectId
from datetime import datetime
from app.models.user import UserInDB, UserRole
from app.middleware.auth import require_admin
from app.database import get_collection

router = APIRouter()


@router.get("/stats")
async def get_dashboard_stats(current_user: UserInDB = Depends(require_admin)) -> Dict:
    """Get dashboard statistics (Admin only)"""
    users_collection = get_collection("users")
    crops_collection = get_collection("crops")
    questions_collection = get_collection("questions")
    transport_requests_collection = get_collection("transport_requests")
    transport_providers_collection = get_collection("transport_providers")
    
    # Count users by role
    total_users = await users_collection.count_documents({})
    farmers = await users_collection.count_documents({"role": UserRole.FARMER})
    experts = await users_collection.count_documents({"role": UserRole.EXPERT})
    verified_experts = await users_collection.count_documents({
        "role": UserRole.EXPERT,
        "verified_status": True
    })
    
    # Count crops
    total_crops = await crops_collection.count_documents({})
    
    # Count questions
    total_questions = await questions_collection.count_documents({})
    resolved_questions = await questions_collection.count_documents({"is_resolved": True})
    pending_questions = total_questions - resolved_questions
    
    # Count transport requests
    total_transport_requests = await transport_requests_collection.count_documents({})
    pending_requests = await transport_requests_collection.count_documents({"status": "pending"})
    completed_requests = await transport_requests_collection.count_documents({"status": "completed"})
    
    # Count transport providers
    total_providers = await transport_providers_collection.count_documents({})
    verified_providers = await transport_providers_collection.count_documents({"verified_status": True})
    
    return {
        "users": {
            "total": total_users,
            "farmers": farmers,
            "experts": experts,
            "verified_experts": verified_experts,
            "pending_expert_verification": experts - verified_experts
        },
        "crops": {
            "total": total_crops
        },
        "community": {
            "total_questions": total_questions,
            "resolved_questions": resolved_questions,
            "pending_questions": pending_questions
        },
        "transport": {
            "total_requests": total_transport_requests,
            "pending_requests": pending_requests,
            "completed_requests": completed_requests,
            "total_providers": total_providers,
            "verified_providers": verified_providers,
            "pending_provider_verification": total_providers - verified_providers
        }
    }


@router.put("/users/{user_id}/verify")
async def verify_user(
    user_id: str,
    current_user: UserInDB = Depends(require_admin)
):
    """Verify a user (e.g., expert verification)"""
    users_collection = get_collection("users")
    
    try:
        result = await users_collection.update_one(
            {"_id": ObjectId(user_id)},
            {
                "$set": {
                    "verified_status": True,
                    "updated_at": datetime.utcnow()
                }
            }
        )
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user ID"
        )
    
    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    return {"message": "User verified successfully"}


@router.put("/users/{user_id}/unverify")
async def unverify_user(
    user_id: str,
    current_user: UserInDB = Depends(require_admin)
):
    """Unverify a user"""
    users_collection = get_collection("users")
    
    try:
        result = await users_collection.update_one(
            {"_id": ObjectId(user_id)},
            {
                "$set": {
                    "verified_status": False,
                    "updated_at": datetime.utcnow()
                }
            }
        )
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user ID"
        )
    
    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    return {"message": "User unverified successfully"}


@router.get("/users/pending-verification")
async def get_pending_verifications(current_user: UserInDB = Depends(require_admin)):
    """Get users pending verification"""
    users_collection = get_collection("users")
    
    cursor = users_collection.find({
        "role": {"$in": [UserRole.EXPERT, UserRole.TRANSPORT_PROVIDER]},
        "verified_status": False
    }).sort("created_at", -1)
    
    users = await cursor.to_list(length=100)
    
    for user in users:
        user["_id"] = str(user["_id"])
        # Remove password hash from response
        user.pop("password_hash", None)
    
    return users


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: str,
    current_user: UserInDB = Depends(require_admin)
):
    """Delete a user (Admin only)"""
    users_collection = get_collection("users")
    
    # Prevent admin from deleting themselves
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account"
        )
    
    try:
        result = await users_collection.delete_one({"_id": ObjectId(user_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user ID"
        )
    
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    return {"message": "User deleted successfully"}


@router.get("/reports/flagged-content")
async def get_flagged_content(current_user: UserInDB = Depends(require_admin)):
    """Get flagged content for moderation"""
    # This is a placeholder for future implementation
    # You would need to implement a flagging system where users can report content
    return {
        "questions": [],
        "answers": [],
        "comments": []
    }


@router.put("/questions/{question_id}/moderate")
async def moderate_question(
    question_id: str,
    action: str,  # "approve" or "remove"
    current_user: UserInDB = Depends(require_admin)
):
    """Moderate a question"""
    questions_collection = get_collection("questions")
    
    if action == "remove":
        try:
            result = await questions_collection.delete_one({"_id": ObjectId(question_id)})
        except:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid question ID"
            )
        
        if result.deleted_count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Question not found"
            )
        
        return {"message": "Question removed"}
    
    return {"message": "Question approved"}


@router.get("/users")
async def get_all_users(current_user: UserInDB = Depends(require_admin)):
    """Get all users (Admin only)"""
    users_collection = get_collection("users")
    cursor = users_collection.find({}).sort("created_at", -1)
    users = await cursor.to_list(length=500)
    for user in users:
        user["_id"] = str(user["_id"])
        user.pop("password_hash", None)
    return users


@router.put("/users/{user_id}/role")
async def change_user_role(
    user_id: str,
    body: dict,
    current_user: UserInDB = Depends(require_admin)
):
    """Change a user's role (Admin only)"""
    new_role = body.get("role")
    valid_roles = [r.value for r in UserRole]
    if new_role not in valid_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role. Must be one of: {valid_roles}"
        )
    users_collection = get_collection("users")
    try:
        result = await users_collection.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"role": new_role, "updated_at": datetime.utcnow()}}
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user ID"
        )
    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return {"message": f"User role updated to {new_role}"}
