from motor.motor_asyncio import AsyncIOMotorClient
from typing import Optional
from app.config import settings

# Global MongoDB client
mongodb_client: Optional[AsyncIOMotorClient] = None


async def connect_to_mongo():
    """Connect to MongoDB Atlas"""
    global mongodb_client
    mongodb_client = AsyncIOMotorClient(
        settings.MONGODB_URI,
        tls=True,
        tlsAllowInvalidCertificates=True,
        serverSelectionTimeoutMS=5000
    )
    print(f"Connected to MongoDB: {settings.DATABASE_NAME}")


async def close_mongo_connection():
    """Close MongoDB connection"""
    global mongodb_client
    if mongodb_client:
        mongodb_client.close()
        print("MongoDB connection closed")


def get_database():
    """Get database instance"""
    return mongodb_client[settings.DATABASE_NAME]


def get_collection(collection_name: str):
    """Get collection from database"""
    db = get_database()
    return db[collection_name]
