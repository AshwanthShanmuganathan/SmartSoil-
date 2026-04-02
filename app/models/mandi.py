from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime, date


class MandiRateBase(BaseModel):
    commodity_name: str
    market_name: str
    district: str
    state: str
    min_price: float
    max_price: float
    modal_price: float  # Most common price
    unit: str = "Quintal"  # kg, Quintal, Ton
    date: date


class MandiRateCreate(MandiRateBase):
    pass


class MandiRateInDB(MandiRateBase):
    id: str = Field(alias="_id")
    created_at: datetime
    
    class Config:
        populate_by_name = True


class MandiRateResponse(MandiRateInDB):
    pass


class PriceTrend(BaseModel):
    date: str
    price: float


class TrendResponse(BaseModel):
    commodity: str
    market: str
    trends: list[PriceTrend]
    period: str  # "7_days" or "30_days"


class MarketInfo(BaseModel):
    market_name: str
    district: str
    state: str
