import requests
from typing import List, Dict, Optional
from datetime import datetime, timedelta, date
from app.config import settings
from app.database import get_collection


class MandiService:
    """Service for fetching mandi rates from government API"""
    
    def __init__(self):
        self.api_url = settings.MANDI_API_URL
        self.api_key = settings.MANDI_API_KEY
        self.cache_duration = timedelta(hours=24)  # Cache for 24 hours
    
    async def fetch_rates_from_api(self, limit: int = 1000, offset: int = 0, 
                                     state: Optional[str] = None, 
                                     commodity: Optional[str] = None) -> List[Dict]:
        """
        Fetch mandi rates from government data.gov.in API
        API Docs: https://data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070
        """
        if not self.api_key:
            return []
        
        try:
            # API endpoint for Current Daily Price of Various Commodities
            endpoint = f"{self.api_url}/9ef84268-d588-465a-a308-a864a43d0070"
            
            params = {
                "api-key": self.api_key,
                "format": "json",
                "limit": limit,
                "offset": offset
            }
            
            # Add optional filters
            if state:
                params["filters[state.keyword]"] = state
            if commodity:
                params["filters[commodity]"] = commodity
            
            response = requests.get(endpoint, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            records = data.get("records", [])
            
            print(f"Fetched {len(records)} rates from data.gov.in API")
            return records
            
        except Exception as e:
            print(f"Error fetching mandi rates: {e}")
            return []
    
    async def sync_rates_to_db(self):
        """Sync mandi rates from API to database"""
        rates = await self.fetch_rates_from_api()
        
        if not rates:
            print("No rates fetched from API")
            return
        
        mandi_collection = get_collection("mandi_rates")
        
        # Transform and insert rates
        for rate in rates:
            # Transform API data to our schema
            try:
                # Parse arrival_date (format: "dd/mm/yyyy")
                arrival_date_str = rate.get("arrival_date", "")
                if arrival_date_str:
                    arrival_date = datetime.strptime(arrival_date_str, "%d/%m/%Y")
                else:
                    arrival_date = datetime.now()
                
                # Parse prices (remove commas if present)
                min_price = rate.get("min_price", "0").replace(",", "")
                max_price = rate.get("max_price", "0").replace(",", "")
                modal_price = rate.get("modal_price", "0").replace(",", "")
                
                rate_doc = {
                    "commodity_name": rate.get("commodity", ""),
                    "variety": rate.get("variety", ""),
                    "market_name": rate.get("market", ""),
                    "district": rate.get("district", ""),
                    "state": rate.get("state", ""),
                    "min_price": float(min_price) if min_price else 0.0,
                    "max_price": float(max_price) if max_price else 0.0,
                    "modal_price": float(modal_price) if modal_price else 0.0,
                    "unit": "Quintal",
                    "date": arrival_date,
                    "created_at": datetime.now()
                }
                
                # Upsert: update if exists for same commodity, market, and date
                await mandi_collection.update_one(
                    {
                        "commodity_name": rate_doc["commodity_name"],
                        "market_name": rate_doc["market_name"],
                        "date": rate_doc["date"]
                    },
                    {"$set": rate_doc},
                    upsert=True
                )
            except Exception as e:
                print(f"Error processing rate: {e}")
                continue
        
        print(f"Synced {len(rates)} mandi rates")
    
    async def should_sync(self) -> bool:
        """Check if we should sync data (based on last sync time)"""
        mandi_collection = get_collection("mandi_rates")
        
        # Check latest record
        latest = await mandi_collection.find_one(
            {},
            sort=[("created_at", -1)]
        )
        
        if not latest:
            return True
        
        last_sync = latest.get("created_at")
        if not last_sync:
            return True
        
        # Sync if last update was more than cache_duration ago
        return datetime.utcnow() - last_sync > self.cache_duration


# Singleton instance
mandi_service = MandiService()
