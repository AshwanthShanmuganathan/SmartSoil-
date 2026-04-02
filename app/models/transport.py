from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from datetime import datetime, date
from enum import Enum


class RequestStatus(str, Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


# Transport Provider Models
class TransportProviderBase(BaseModel):
    name: str
    email: EmailStr
    phone: str
    service_areas: List[str]  # Districts/regions served
    vehicle_types: List[str]  # e.g., ["Truck", "Mini Truck", "Tempo"]
    capacity_tons: float
    description: Optional[str] = None


class TransportProviderCreate(TransportProviderBase):
    pass


class TransportProviderUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    service_areas: Optional[List[str]] = None
    vehicle_types: Optional[List[str]] = None
    capacity_tons: Optional[float] = None
    description: Optional[str] = None


class TransportProviderInDB(TransportProviderBase):
    id: str = Field(alias="_id")
    verified_status: bool = False
    rating: float = 0.0
    total_trips: int = 0
    created_at: datetime
    updated_at: datetime
    
    class Config:
        populate_by_name = True


class TransportProviderResponse(TransportProviderInDB):
    pass


# Transport Request Models
class LocationInfo(BaseModel):
    address: str
    district: str
    state: str
    pincode: Optional[str] = None
    coordinates: Optional[dict] = None  # {"lat": float, "lng": float}


class TransportRequestBase(BaseModel):
    pickup_location: LocationInfo
    delivery_location: LocationInfo
    commodity: str
    quantity_kg: float
    preferred_pickup_date: date
    contact_phone: str
    notes: Optional[str] = None


class TransportRequestCreate(TransportRequestBase):
    pass


class TransportRequestUpdate(BaseModel):
    status: Optional[RequestStatus] = None
    provider_id: Optional[str] = None
    notes: Optional[str] = None


class TransportRequestInDB(TransportRequestBase):
    id: str = Field(alias="_id")
    farmer_id: str
    farmer_name: str  # Denormalized
    status: RequestStatus = RequestStatus.PENDING
    provider_id: Optional[str] = None
    provider_name: Optional[str] = None  # Denormalized
    created_at: datetime
    updated_at: datetime
    
    class Config:
        populate_by_name = True


class TransportRequestResponse(TransportRequestInDB):
    pass
