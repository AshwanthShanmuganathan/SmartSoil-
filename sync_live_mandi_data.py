import asyncio
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from app.services.mandi_service import MandiService
from app.database import connect_to_mongo, close_mongo_connection

async def sync_live_data():
    """Sync live mandi data from data.gov.in API"""
    
    print("Starting mandi data sync from data.gov.in...")
    print("=" * 60)
    
    # Connect to database
    await connect_to_mongo()
    
    try:
        service = MandiService()
        
        # Sync rates from API to database
        await service.sync_rates_to_db()
        
        print("=" * 60)
        print("✅ Sync complete!")
        print("\nNote: The sample API key limits to 10 records per request.")
        print("To get full data access, register at https://data.gov.in")
        print("and replace the API key in backend/.env file.")
    finally:
        await close_mongo_connection()

if __name__ == "__main__":
    asyncio.run(sync_live_data())
