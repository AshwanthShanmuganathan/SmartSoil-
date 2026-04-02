from fastapi import APIRouter, Query, HTTPException, status, Depends
from typing import List, Optional
from datetime import datetime, timedelta, date
from app.models.mandi import MandiRateResponse, TrendResponse, PriceTrend, MarketInfo, MandiRateCreate
from app.models.user import UserInDB
from app.middleware.auth import get_current_user, require_admin
from app.database import get_collection
from app.services.mandi_service import mandi_service
from bson import ObjectId

router = APIRouter()


@router.get("/rates", response_model=List[MandiRateResponse])
async def get_mandi_rates(
    state: Optional[str] = None,
    district: Optional[str] = None,
    market: Optional[str] = None,
    commodity: Optional[str] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100)
):
    """Get mandi rates with filters"""
    mandi_collection = get_collection("mandi_rates")
    
    # Auto-sync if needed
    if await mandi_service.should_sync():
        await mandi_service.sync_rates_to_db()
    
    # Build query
    query = {}
    if state:
        query["state"] = {"$regex": state, "$options": "i"}
    if district:
        query["district"] = {"$regex": district, "$options": "i"}
    if market:
        query["market_name"] = {"$regex": market, "$options": "i"}
    if commodity:
        query["commodity_name"] = {"$regex": commodity, "$options": "i"}
    
    # Date range filter
    if from_date or to_date:
        date_query = {}
        if from_date:
            date_query["$gte"] = from_date
        if to_date:
            date_query["$lte"] = to_date
        query["date"] = date_query
    
    # Execute query
    cursor = mandi_collection.find(query).sort("date", -1).skip(skip).limit(limit)
    rates = await cursor.to_list(length=limit)
    
    for rate in rates:
        rate["_id"] = str(rate["_id"])
    
    return rates


@router.get("/rates/trends/{commodity}")
async def get_price_trends(
    commodity: str,
    market: Optional[str] = None,
    period: str = Query("7_days", regex="^(7_days|30_days)$")
):
    """Get price trends for a commodity"""
    mandi_collection = get_collection("mandi_rates")

    days = 7 if period == "7_days" else 30
    end_dt = datetime.now()
    start_dt = end_dt - timedelta(days=days)

    match_query = {"commodity_name": {"$regex": commodity, "$options": "i"}}
    if market:
        match_query["market_name"] = {"$regex": market, "$options": "i"}

    # Aggregate per day within the date range
    pipeline = [
        {"$match": {**match_query, "date": {"$gte": start_dt, "$lte": end_dt}}},
        {"$group": {
            "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$date"}},
            "min_price": {"$min": "$min_price"},
            "max_price": {"$max": "$max_price"},
            "modal_price": {"$avg": "$modal_price"}
        }},
        {"$sort": {"_id": 1}}
    ]

    results = await mandi_collection.aggregate(pipeline).to_list(length=None)

    # Fallback: if no data in date range, use the most recent N days from DB
    if not results:
        fallback_pipeline = [
            {"$match": match_query},
            {"$group": {
                "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$date"}},
                "min_price": {"$min": "$min_price"},
                "max_price": {"$max": "$max_price"},
                "modal_price": {"$avg": "$modal_price"}
            }},
            {"$sort": {"_id": -1}},
            {"$limit": days}
        ]
        results = await mandi_collection.aggregate(fallback_pipeline).to_list(length=None)
        results = sorted(results, key=lambda x: x["_id"])

    if not results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No data found for this commodity"
        )

    return {
        "commodity": commodity,
        "market": market or "All markets",
        "dates": [r["_id"] for r in results],
        "min_prices": [round(r["min_price"], 2) for r in results],
        "modal_prices": [round(r["modal_price"], 2) for r in results],
        "max_prices": [round(r["max_price"], 2) for r in results],
        "period": period
    }


@router.get("/markets", response_model=List[MarketInfo])
async def get_markets(
    state: Optional[str] = None,
    district: Optional[str] = None
):
    """Get list of markets"""
    mandi_collection = get_collection("mandi_rates")
    
    # Build match stage
    match_stage = {}
    if state:
        match_stage["state"] = {"$regex": state, "$options": "i"}
    if district:
        match_stage["district"] = {"$regex": district, "$options": "i"}
    
    # Aggregate to get unique markets
    pipeline = []
    if match_stage:
        pipeline.append({"$match": match_stage})
    
    pipeline.extend([
        {
            "$group": {
                "_id": {
                    "market_name": "$market_name",
                    "district": "$district",
                    "state": "$state"
                }
            }
        },
        {
            "$project": {
                "_id": 0,
                "market_name": "$_id.market_name",
                "district": "$_id.district",
                "state": "$_id.state"
            }
        },
        {"$sort": {"state": 1, "district": 1, "market_name": 1}}
    ])
    
    markets = await mandi_collection.aggregate(pipeline).to_list(length=None)
    return markets


@router.get("/states", response_model=List[str])
async def get_states():
    """Get list of states with mandi data"""
    mandi_collection = get_collection("mandi_rates")
    
    states = await mandi_collection.distinct("state")
    return sorted(states)


@router.get("/districts", response_model=List[str])
async def get_districts(state: Optional[str] = None):
    """Get list of districts, optionally filtered by state"""
    mandi_collection = get_collection("mandi_rates")
    
    query = {}
    if state:
        query["state"] = {"$regex": state, "$options": "i"}
    
    districts = await mandi_collection.distinct("district", query)
    return sorted(districts)


@router.get("/commodities", response_model=List[str])
async def get_commodities():
    """Get list of commodities with mandi data"""
    mandi_collection = get_collection("mandi_rates")
    
    commodities = await mandi_collection.distinct("commodity_name")
    return sorted(commodities)


@router.post("/sync", status_code=status.HTTP_202_ACCEPTED)
async def trigger_sync(current_user: UserInDB = Depends(require_admin)):
    """Manually trigger mandi rates sync (Admin only)"""
    await mandi_service.sync_rates_to_db()
    return {"message": "Mandi rates sync initiated"}


@router.post("/rates", response_model=MandiRateResponse, status_code=status.HTTP_201_CREATED)
async def create_mandi_rate(
    rate_data: MandiRateCreate,
    current_user: UserInDB = Depends(require_admin)
):
    """Manually add a mandi rate (Admin only)"""
    mandi_collection = get_collection("mandi_rates")
    
    rate_dict = rate_data.model_dump()
    rate_dict["created_at"] = datetime.utcnow()
    
    result = await mandi_collection.insert_one(rate_dict)
    rate_dict["_id"] = str(result.inserted_id)
    
    return MandiRateResponse(**rate_dict)
