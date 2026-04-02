from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import List, Optional, Dict, Any
from bson import ObjectId
from datetime import datetime
from app.models.crop import CropCreate, CropUpdate, CropResponse, Season
from app.models.user import UserInDB
from app.middleware.auth import get_current_user, require_admin
from app.database import get_collection

router = APIRouter()


@router.get("", response_model=List[Dict[str, Any]])
async def get_crops(
    season: Optional[Season] = None,
    soil_type: Optional[str] = None,
    region: Optional[str] = None,
    category: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100)
):
    """Get list of crops with optional filters"""
    crops_collection = get_collection("crops")
    
    # Build query
    query = {}
    if season:
        query["seasons"] = season.value
    if soil_type:
        query["soil_types"] = {"$in": [soil_type]}
    if region:
        query["suitable_regions"] = {"$regex": region, "$options": "i"}
    if category:
        query["category"] = {"$regex": category, "$options": "i"}
    
    # Execute query
    cursor = crops_collection.find(query).skip(skip).limit(limit)
    crops = await cursor.to_list(length=limit)
    
    # Convert ObjectId to string
    for crop in crops:
        crop["_id"] = str(crop["_id"])
    
    return crops


@router.get("/search", response_model=List[Dict[str, Any]])
async def search_crops(
    q: str = Query(..., min_length=1),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100)
):
    """Search crops by name (supports multiple languages)"""
    crops_collection = get_collection("crops")
    
    # Create text search query for all language fields
    query = {
        "$or": [
            {"name": {"$regex": q, "$options": "i"}},
            {"translations.en.name": {"$regex": q, "$options": "i"}},
            {"translations.ta.name": {"$regex": q, "$options": "i"}},
            {"translations.hi.name": {"$regex": q, "$options": "i"}},
            {"translations.te.name": {"$regex": q, "$options": "i"}},
            {"translations.pa.name": {"$regex": q, "$options": "i"}},
            {"category": {"$regex": q, "$options": "i"}}
        ]
    }
    
    cursor = crops_collection.find(query).skip(skip).limit(limit)
    crops = await cursor.to_list(length=limit)
    
    for crop in crops:
        crop["_id"] = str(crop["_id"])
    
    return crops


@router.get("/{crop_id}", response_model=Dict[str, Any])
async def get_crop(crop_id: str):
    """Get crop by ID"""
    crops_collection = get_collection("crops")
    
    try:
        crop = await crops_collection.find_one({"_id": ObjectId(crop_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid crop ID"
        )
    
    if not crop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crop not found"
        )
    
    crop["_id"] = str(crop["_id"])
    return crop


@router.post("", response_model=CropResponse, status_code=status.HTTP_201_CREATED)
async def create_crop(
    crop_data: CropCreate,
    current_user: UserInDB = Depends(require_admin)
):
    """Create a new crop (Admin only)"""
    crops_collection = get_collection("crops")
    
    # Check if crop already exists
    existing = await crops_collection.find_one({
        "name_translations.en": crop_data.name_translations.en
    })
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Crop with this name already exists"
        )
    
    # Create crop document
    crop_dict = crop_data.model_dump()
    crop_dict["created_at"] = datetime.utcnow()
    crop_dict["updated_at"] = datetime.utcnow()
    
    result = await crops_collection.insert_one(crop_dict)
    crop_dict["_id"] = str(result.inserted_id)
    
    return CropResponse(**crop_dict)


@router.put("/{crop_id}", response_model=CropResponse)
async def update_crop(
    crop_id: str,
    crop_update: CropUpdate,
    current_user: UserInDB = Depends(require_admin)
):
    """Update crop (Admin only)"""
    crops_collection = get_collection("crops")
    
    # Check if crop exists
    try:
        existing_crop = await crops_collection.find_one({"_id": ObjectId(crop_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid crop ID"
        )
    
    if not existing_crop:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crop not found"
        )
    
    # Prepare update data
    update_data = crop_update.model_dump(exclude_unset=True)
    if not update_data:
        existing_crop["_id"] = str(existing_crop["_id"])
        return CropResponse(**existing_crop)
    
    update_data["updated_at"] = datetime.utcnow()
    
    # Update crop
    await crops_collection.update_one(
        {"_id": ObjectId(crop_id)},
        {"$set": update_data}
    )
    
    # Get updated crop
    updated_crop = await crops_collection.find_one({"_id": ObjectId(crop_id)})
    updated_crop["_id"] = str(updated_crop["_id"])
    
    return CropResponse(**updated_crop)


@router.delete("/{crop_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_crop(
    crop_id: str,
    current_user: UserInDB = Depends(require_admin)
):
    """Delete crop (Admin only)"""
    crops_collection = get_collection("crops")
    
    try:
        result = await crops_collection.delete_one({"_id": ObjectId(crop_id)})
    except:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid crop ID"
        )
    
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crop not found"
        )
