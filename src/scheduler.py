import asyncio
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from src.runners.runner import GitHubRunner
from src.db.client import DatabaseClient

logger = logging.getLogger(__name__)

class Scheduler:
    def __init__(self, db: DatabaseClient, token: str, min_stars: int, cron_schedule: str):
        self.db = db
        self.token = token
        self.min_stars = min_stars
        self.cron_schedule = cron_schedule
        self.scheduler = AsyncIOScheduler()

    async def run_extraction_job(self):
        """Job that runs extraction."""
        logger.info("Starting scheduled extraction")
        async with GitHubRunner(self.token, self.db, self.min_stars) as runner:
            await runner.run_extraction()

    def start(self):
        """Start the scheduler with cron trigger."""
        self.scheduler.add_job(
            self.run_extraction_job,
            trigger=CronTrigger.from_crontab(self.cron_schedule),
            id='extraction_job',
            replace_existing=True
        )
        self.scheduler.start()
        logger.info(f"Scheduler started with cron: {self.cron_schedule}")

    async def stop(self):
        self.scheduler.shutdown()
