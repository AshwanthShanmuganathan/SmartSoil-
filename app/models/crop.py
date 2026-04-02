from pydantic import BaseModel, Field
from typing import List, Dict, Optional
from datetime import datetime
from enum import Enum


class Season(str, Enum):
    KHARIF = "kharif"  # Monsoon season (June-October)
    RABI = "rabi"      # Winter season (October-March)
    ZAID = "zaid"      # Summer season (March-June)
    PERENNIAL = "perennial"  # Year-round


class CropTranslations(BaseModel):
    en: str
    ta: Optional[str] = None  # Tamil
    hi: Optional[str] = None  # Hindi
    te: Optional[str] = None  # Telugu
    pa: Optional[str] = None  # Punjabi


class FertilizerScheduleItem(BaseModel):
    stage: str  # e.g., "Sowing", "Vegetative", "Flowering", "Fruiting"
    days_after_sowing: int
    fertilizer_type: str
    quantity_per_acre: str
    application_method: str


class PestInfo(BaseModel):
    name: CropTranslations
    symptoms: str
    control_measures: str


class DiseaseInfo(BaseModel):
    name: CropTranslations
    symptoms: str
    prevention: str
    treatment: str


class CropBase(BaseModel):
    name_translations: CropTranslations
    category: str  # e.g., "Cereal", "Pulse", "Vegetable", "Fruit", "Cash Crop"
    season: List[Season]
    soil_types: List[str]  # e.g., ["Loamy", "Clay", "Sandy"]
    climate_requirements: str
    water_needs: str  # e.g., "High", "Medium", "Low"
    growth_duration_days: int
    region_suitability: List[str]  # e.g., ["North India", "South India", "Coastal"]


class CropCreate(CropBase):
    common_pests: List[PestInfo] = []
    diseases: List[DiseaseInfo] = []
    fertilizer_schedule: List[FertilizerScheduleItem] = []
    best_practices: List[str] = []
    images: List[str] = []  # URLs to images


class CropUpdate(BaseModel):
    name_translations: Optional[CropTranslations] = None
    category: Optional[str] = None
    season: Optional[List[Season]] = None
    soil_types: Optional[List[str]] = None
    climate_requirements: Optional[str] = None
    water_needs: Optional[str] = None
    growth_duration_days: Optional[int] = None
    region_suitability: Optional[List[str]] = None
    common_pests: Optional[List[PestInfo]] = None
    diseases: Optional[List[DiseaseInfo]] = None
    fertilizer_schedule: Optional[List[FertilizerScheduleItem]] = None
    best_practices: Optional[List[str]] = None
    images: Optional[List[str]] = None


class CropInDB(CropBase):
    id: str = Field(alias="_id")
    common_pests: List[PestInfo]
    diseases: List[DiseaseInfo]
    fertilizer_schedule: List[FertilizerScheduleItem]
    best_practices: List[str]
    images: List[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        populate_by_name = True


class CropResponse(CropInDB):
    pass
