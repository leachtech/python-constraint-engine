import asyncio
import logging
import os
import time
from fastapi import FastAPI
import uvicorn
from src.db.client import DatabaseClient

logger = logging.getLogger(__name__)

app = FastAPI()
_start_time = time.time()
_db_client: DatabaseClient = None

@app.get("/health")
async def health():
    if not _db_client:
        return {"status": "unhealthy", "database": "not_initialized"}
    try:
        async with _db_client.pool.acquire() as conn:
            await conn.execute("SELECT 1")
        return {
            "status": "healthy",
            "database": "connected",
            "uptime": int(time.time() - _start_time),
            "language": "python"
        }
    except Exception as e:
        logger.error(f"Health check database error: {e}")
        return {
            "status": "unhealthy",
            "database": "disconnected",
            "error": str(e)
        }

def set_db_client(db: DatabaseClient):
    global _db_client
    _db_client = db

async def run_health_server(port: int):
    config = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="info")
    server = uvicorn.Server(config)
    await server.serve()
