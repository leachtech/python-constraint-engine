import os
import logging
from typing import List, Dict, Any, Optional
import asyncpg
from asyncpg.pool import Pool

logger = logging.getLogger(__name__)

class DatabaseClient:
    """Async PostgreSQL client with connection pooling."""

    def __init__(self, dsn: str):
        self.dsn = dsn
        self.pool: Optional[Pool] = None

    async def connect(self):
        """Create connection pool and ensure schema exists."""
        try:
            self.pool = await asyncpg.create_pool(
                dsn=self.dsn,
                min_size=1,
                max_size=10,
                command_timeout=60,
                ssl='require' if 'render.com' in self.dsn else 'prefer'
            )
            logger.info("Database connection pool created")
            await self._init_schema()
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            raise

    async def _init_schema(self):
        """Run schema.sql to create tables if not exist."""
        schema_path = os.path.join(os.path.dirname(__file__), 'schema.sql')
        with open(schema_path, 'r') as f:
            sql = f.read()
        async with self.pool.acquire() as conn:
            await conn.execute(sql)
        logger.info("Database schema verified")

    async def close(self):
        if self.pool:
            await self.pool.close()
            logger.info("Database pool closed")

    async def insert_repository(self, name: str, url: str, stars: int) -> int:
        """Insert a repository and return its id."""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "INSERT INTO repositories (name, url, stars) VALUES ($1, $2, $3) "
                "ON CONFLICT (url) DO UPDATE SET stars = EXCLUDED.stars "
                "RETURNING id",
                name, url, stars
            )
            return row['id']

    async def insert_signal_instances(self, repo_id: int, signals: List[Dict[str, Any]]):
        """Bulk insert signal instances."""
        if not signals:
            return
        async with self.pool.acquire() as conn:
            await conn.executemany(
                "INSERT INTO signal_instances "
                "(repository_id, signal_type, file_path, line_number, context, language) "
                "VALUES ($1, $2, $3, $4, $5, $6)",
                [(repo_id, s['signal_type'], s['file_path'], s['line_number'],
                  s['context'], 'python') for s in signals]
            )

    async def start_run(self) -> int:
        """Create a run ledger entry and return its id."""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "INSERT INTO run_ledger (repos_analyzed, signals_found) VALUES (0, 0) RETURNING id"
            )
            return row['id']

    async def finish_run(self, run_id: int, repos: int, signals: int):
        """Update run ledger with final counts."""
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE run_ledger SET repos_analyzed = $1, signals_found = $2 WHERE id = $3",
                repos, signals, run_id
            )
