from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import List, Optional
from bson import ObjectId
from datetime import datetime
from app.models.transport import (
    TransportProviderCreate, TransportProviderUpdate, TransportProviderResponse,
    TransportRequestCreate, TransportRequestUpdate, TransportRequestResponse,
    RequestStatus
)
from app.models.user import UserInDB, UserRole
from app.middleware.auth import get_current_user, require_admin
from app.database import get_collection

router = APIRouter()


# ===== TRANSPORT PROVIDER ENDPOINTS =====

@router.post("/providers", response_model=TransportProviderResponse, status_code=status.HTTP_201_CREATED)
async def create_provider(
    provider_data: TransportProviderCreate,
    current_user: UserInDB = Depends(require_admin)
):
    """Create a transport provider (Admin only)"""
    providers_collection = get_collection("transport_providers")
    
    # Check if provider exists
    existing = await providers_collection.find_one({"email": provider_data.email})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provider with this email already exists"
        )
    
    provider_dict = provider_data.model_dump()
    provider_dict["verified_status"] = False
    provider_dict["rating"] = 0.0
    provider_dict["total_trips"] = 0
    provider_dict["created_at"] = datetime.utcnow()
    provider_dict["updated_at"] = datetime.utcnow()
    
    result = await providers_collection.insert_one(provider_dict)
    provider_dict["_id"] = str(result.inserted_id)
    
    return TransportProviderResponse(**provider_dict)


@router.get("/providers", response_model=List[TransportProviderResponse])
async def get_providers(
    service_area: Optional[str] = None,
    verified_only: bool = True,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100)
):
    """Get list of transport providers"""
    providers_collection = get_collection("transport_providers")
    
    query = {}
    if service_area:
        query["service_areas"] = {"$in": [service_area]}
    if verified_only:
        query["verified_status"] = True
    
    cursor = providers_collection.find(query).sort("rating", -1).skip(skip).limit(limit)
    providers = await cursor.to_list(length=limit)
    
    for provider in providers:
        provider["_id"] = str(provider["_id"])
    
    return providers


@router.get("/providers/{provider_id}", response_model=TransportProviderResponse)
async def get_provider(provider_id: str):
    """Get provider by ID"""
    providers_collection = get_collection("transport_providers")
    
    try:
        provider = await providers_collection.find_one({"_id": ObjectId(provider_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid provider ID"
        )
    
    if not provider:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider not found"
        )
    
    provider["_id"] = str(provider["_id"])
    return TransportProviderResponse(**provider)


@router.put("/providers/{provider_id}", response_model=TransportProviderResponse)
async def update_provider(
    provider_id: str,
    provider_update: TransportProviderUpdate,
    current_user: UserInDB = Depends(require_admin)
):
    """Update provider (Admin only)"""
    providers_collection = get_collection("transport_providers")
    
    try:
        existing = await providers_collection.find_one({"_id": ObjectId(provider_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid provider ID"
        )
    
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider not found"
        )
    
    update_data = provider_update.model_dump(exclude_unset=True)
    if not update_data:
        existing["_id"] = str(existing["_id"])
        return TransportProviderResponse(**existing)
    
    update_data["updated_at"] = datetime.utcnow()
    
    await providers_collection.update_one(
        {"_id": ObjectId(provider_id)},
        {"$set": update_data}
    )
    
    updated_provider = await providers_collection.find_one({"_id": ObjectId(provider_id)})
    updated_provider["_id"] = str(updated_provider["_id"])
    
    return TransportProviderResponse(**updated_provider)


@router.put("/providers/{provider_id}/verify")
async def verify_provider(
    provider_id: str,
    current_user: UserInDB = Depends(require_admin)
):
    """Verify a provider (Admin only)"""
    providers_collection = get_collection("transport_providers")
    
    try:
        result = await providers_collection.update_one(
            {"_id": ObjectId(provider_id)},
            {"$set": {"verified_status": True, "updated_at": datetime.utcnow()}}
        )
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid provider ID"
        )
    
    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider not found"
        )
    
    return {"message": "Provider verified successfully"}


@router.delete("/providers/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_provider(
    provider_id: str,
    current_user: UserInDB = Depends(require_admin)
):
    """Delete provider (Admin only)"""
    providers_collection = get_collection("transport_providers")
    
    try:
        result = await providers_collection.delete_one({"_id": ObjectId(provider_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid provider ID"
        )
    
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider not found"
        )


# ===== TRANSPORT REQUEST ENDPOINTS =====

@router.post("/requests", response_model=TransportRequestResponse, status_code=status.HTTP_201_CREATED)
async def create_transport_request(
    request_data: TransportRequestCreate,
    current_user: UserInDB = Depends(get_current_user)
):
    """Create a transport request"""
    requests_collection = get_collection("transport_requests")
    
    request_dict = request_data.model_dump()
    request_dict["farmer_id"] = current_user.id
    request_dict["farmer_name"] = current_user.username
    request_dict["status"] = RequestStatus.PENDING
    request_dict["provider_id"] = None
    request_dict["provider_name"] = None
    request_dict["created_at"] = datetime.utcnow()
    request_dict["updated_at"] = datetime.utcnow()
    
    result = await requests_collection.insert_one(request_dict)
    request_dict["_id"] = str(result.inserted_id)
    
    return TransportRequestResponse(**request_dict)


@router.get("/requests", response_model=List[TransportRequestResponse])
async def get_transport_requests(
    status: Optional[RequestStatus] = None,
    farmer_id: Optional[str] = None,
    provider_id: Optional[str] = None,
    district: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: UserInDB = Depends(get_current_user)
):
    """Get transport requests based on user role"""
    requests_collection = get_collection("transport_requests")
    
    query = {}
    
    # Role-based filtering
    if current_user.role == UserRole.FARMER:
        # Farmers see only their own requests
        query["farmer_id"] = current_user.id
    elif current_user.role == UserRole.TRANSPORT_PROVIDER:
        # Providers see pending or their assigned requests
        query["$or"] = [
            {"status": RequestStatus.PENDING},
            {"provider_id": current_user.id}
        ]
    # Admins see all
    
    # Additional filters
    if status:
        query["status"] = status
    if farmer_id:
        query["farmer_id"] = farmer_id
    if provider_id:
        query["provider_id"] = provider_id
    if district:
        query["pickup_location.district"] = {"$regex": district, "$options": "i"}
    
    cursor = requests_collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
    requests = await cursor.to_list(length=limit)
    
    for request in requests:
        request["_id"] = str(request["_id"])
    
    return requests


@router.get("/requests/{request_id}", response_model=TransportRequestResponse)
async def get_transport_request(
    request_id: str,
    current_user: UserInDB = Depends(get_current_user)
):
    """Get transport request by ID"""
    requests_collection = get_collection("transport_requests")
    
    try:
        request = await requests_collection.find_one({"_id": ObjectId(request_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid request ID"
        )
    
    if not request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Request not found"
        )
    
    # Authorization check
    if (current_user.role == UserRole.FARMER and request["farmer_id"] != current_user.id and
        current_user.role != UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this request"
        )
    
    request["_id"] = str(request["_id"])
    return TransportRequestResponse(**request)


@router.put("/requests/{request_id}", response_model=TransportRequestResponse)
async def update_transport_request(
    request_id: str,
    request_update: TransportRequestUpdate,
    current_user: UserInDB = Depends(get_current_user)
):
    """Update transport request"""
    requests_collection = get_collection("transport_requests")
    
    try:
        request = await requests_collection.find_one({"_id": ObjectId(request_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid request ID"
        )
    
    if not request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Request not found"
        )
    
    # Authorization: farmer can update their own, admin can update all
    if current_user.role == UserRole.FARMER and request["farmer_id"] != current_user.id:
        if current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to update this request"
            )
    
    update_data = request_update.model_dump(exclude_unset=True)
    if not update_data:
        request["_id"] = str(request["_id"])
        return TransportRequestResponse(**request)
    
    # If assigning provider, get provider name
    if "provider_id" in update_data and update_data["provider_id"]:
        providers_collection = get_collection("transport_providers")
        provider = await providers_collection.find_one({"_id": ObjectId(update_data["provider_id"])})
        if provider:
            update_data["provider_name"] = provider["name"]
    
    update_data["updated_at"] = datetime.utcnow()
    
    await requests_collection.update_one(
        {"_id": ObjectId(request_id)},
        {"$set": update_data}
    )
    
    updated_request = await requests_collection.find_one({"_id": ObjectId(request_id)})
    updated_request["_id"] = str(updated_request["_id"])
    
    return TransportRequestResponse(**updated_request)


@router.put("/requests/{request_id}/assign/{provider_id}")
async def assign_provider_to_request(
    request_id: str,
    provider_id: str,
    current_user: UserInDB = Depends(require_admin)
):
    """Assign a provider to a request (Admin only)"""
    requests_collection = get_collection("transport_requests")
    providers_collection = get_collection("transport_providers")
    
    # Verify provider exists
    try:
        provider = await providers_collection.find_one({"_id": ObjectId(provider_id)})
        if not provider:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Provider not found"
            )
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid provider ID"
        )
    
    # Update request
    try:
        result = await requests_collection.update_one(
            {"_id": ObjectId(request_id)},
            {
                "$set": {
                    "provider_id": provider_id,
                    "provider_name": provider["name"],
                    "status": RequestStatus.ASSIGNED,
                    "updated_at": datetime.utcnow()
                }
            }
        )
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid request ID"
        )
    
    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Request not found"
        )
    
    return {"message": "Provider assigned successfully"}


@router.delete("/requests/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transport_request(
    request_id: str,
    current_user: UserInDB = Depends(get_current_user)
):
    """Delete transport request"""
    requests_collection = get_collection("transport_requests")
    
    try:
        request = await requests_collection.find_one({"_id": ObjectId(request_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid request ID"
        )
    
    if not request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Request not found"
        )
    
    # Authorization
    if request["farmer_id"] != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this request"
        )
    
    await requests_collection.delete_one({"_id": ObjectId(request_id)})
