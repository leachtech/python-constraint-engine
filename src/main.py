import asyncio
import logging
import os
import signal
from dotenv import load_dotenv

from src.db.client import DatabaseClient
from src.runners.runner import GitHubRunner   # <-- FIXED: added import
from src.scheduler import Scheduler
from src.health import run_health_server, set_db_client

load_dotenv()

logging.basicConfig(
    level=logging.DEBUG if os.getenv('DEBUG', '').lower() == 'true' else logging.INFO,
    format='{"time": "%(asctime)s", "level": "%(levelname)s", "message": "%(message)s"}',
    datefmt='%Y-%m-%dT%H:%M:%S%z'
)
logger = logging.getLogger(__name__)

async def main():
    DATABASE_URL = os.getenv('DATABASE_URL')
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL not set")
    GITHUB_TOKEN = os.getenv('GITHUB_TOKEN')
    if not GITHUB_TOKEN:
        raise ValueError("GITHUB_TOKEN not set")
    PORT = int(os.getenv('PORT', '10000'))
    MIN_STARS = int(os.getenv('MIN_STARS', '50'))
    RUN_ON_STARTUP = os.getenv('RUN_ON_STARTUP', 'true').lower() == 'true'
    CRON_SCHEDULE = os.getenv('CRON_SCHEDULE', '0 2 * * *')

    db = DatabaseClient(DATABASE_URL)
    await db.connect()
    set_db_client(db)

    health_task = asyncio.create_task(run_health_server(PORT))

    scheduler = Scheduler(db, GITHUB_TOKEN, MIN_STARS, CRON_SCHEDULE)
    scheduler.start()

    if RUN_ON_STARTUP:
        logger.info("Running initial extraction (RUN_ON_STARTUP=true)")
        async with GitHubRunner(GITHUB_TOKEN, db, MIN_STARS) as runner:
            await runner.run_extraction()

    try:
        await asyncio.Event().wait()
    except asyncio.CancelledError:
        logger.info("Shutting down...")
    finally:
        await scheduler.stop()
        await db.close()
        health_task.cancel()
        try:
            await health_task
        except asyncio.CancelledError:
            pass

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    try:
        loop.run_until_complete(main())
    except KeyboardInterrupt:
        logger.info("Received SIGINT, exiting")
    finally:
        loop.close()
