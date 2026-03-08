import asyncio
import logging
import os
from typing import List, Dict, Any, Optional
import aiohttp
from aiohttp import ClientTimeout, ClientError

from src.db.client import DatabaseClient
from src.detectors.python_detector import detect_signals

logger = logging.getLogger(__name__)

GITHUB_API_URL = "https://api.github.com"
MAX_REPOS_PER_PAGE = 100
MAX_PAGES = 10  # safety limit
TIMEOUT = ClientTimeout(total=30)

class GitHubRunner:
    def __init__(self, token: str, db: DatabaseClient, min_stars: int = 50):
        self.token = token
        self.db = db
        self.min_stars = min_stars
        self.session: Optional[aiohttp.ClientSession] = None
        self._rate_limit_remaining = 5000
        self._rate_limit_reset = 0

    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            headers={
                "Authorization": f"token {self.token}",
                "Accept": "application/vnd.github.v3+json"
            },
            timeout=TIMEOUT
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def _handle_rate_limit(self, headers):
        """Update rate limit info and sleep if necessary."""
        remaining = headers.get('X-RateLimit-Remaining')
        if remaining is not None:
            self._rate_limit_remaining = int(remaining)
        reset = headers.get('X-RateLimit-Reset')
        if reset:
            self._rate_limit_reset = int(reset)

        if self._rate_limit_remaining < 10:
            now = asyncio.get_event_loop().time()
            sleep_time = max(0, self._rate_limit_reset - now) + 5
            logger.warning(f"Rate limit low, sleeping {sleep_time:.0f}s")
            await asyncio.sleep(sleep_time)

    async def search_repositories(self, query: str, page: int = 1) -> List[Dict]:
        """Search GitHub for Python repositories."""
        url = f"{GITHUB_API_URL}/search/repositories"
        params = {
            'q': query,
            'sort': 'updated',
            'order': 'desc',
            'per_page': MAX_REPOS_PER_PAGE,
            'page': page
        }
        try:
            async with self.session.get(url, params=params) as resp:
                await self._handle_rate_limit(resp.headers)
                if resp.status == 200:
                    data = await resp.json()
                    return data.get('items', [])
                elif resp.status == 403 and 'rate limit' in (await resp.text()):
                    logger.warning("Rate limit hit, waiting for reset")
                    await asyncio.sleep(60)
                    return []
                else:
                    logger.error(f"GitHub search error {resp.status}: {await resp.text()}")
                    return []
        except Exception as e:
            logger.error(f"Exception in search_repositories: {e}")
            return []

    async def fetch_file_content(self, repo_full_name: str, path: str) -> Optional[str]:
        """Fetch raw content of a file from GitHub."""
        url = f"{GITHUB_API_URL}/repos/{repo_full_name}/contents/{path}"
        try:
            async with self.session.get(url) as resp:
                await self._handle_rate_limit(resp.headers)
                if resp.status == 200:
                    data = await resp.json()
                    if data.get('encoding') == 'base64' and data.get('content'):
                        import base64
                        return base64.b64decode(data['content']).decode('utf-8', errors='ignore')
                elif resp.status == 404:
                    return None
                else:
                    logger.debug(f"Failed to fetch {path}: {resp.status}")
                    return None
        except Exception as e:
            logger.debug(f"Exception fetching {path}: {e}")
            return None

    async def get_repo_tree(self, repo_full_name: str, branch: str = "main") -> List[str]:
        """Get list of .py file paths in repository."""
        url = f"{GITHUB_API_URL}/repos/{repo_full_name}/git/trees/{branch}?recursive=1"
        try:
            async with self.session.get(url) as resp:
                await self._handle_rate_limit(resp.headers)
                if resp.status == 200:
                    data = await resp.json()
                    tree = data.get('tree', [])
                    return [item['path'] for item in tree if item['type'] == 'blob' and item['path'].endswith('.py')]
                else:
                    logger.debug(f"Failed to get tree for {repo_full_name}: {resp.status}")
                    return []
        except Exception as e:
            logger.debug(f"Exception getting tree: {e}")
            return []

    async def analyze_repo(self, repo_info: Dict) -> int:
        """Analyze a single repository: fetch files, detect signals, store results."""
        repo_name = repo_info['full_name']
        repo_url = repo_info['html_url']
        stars = repo_info['stargazers_count']
        repo_id = await self.db.insert_repository(repo_name, repo_url, stars)

        default_branch = repo_info.get('default_branch', 'main')
        py_files = await self.get_repo_tree(repo_name, default_branch)
        if not py_files:
            py_files = await self.get_repo_tree(repo_name, 'master')

        all_signals = []
        for file_path in py_files[:50]:
            content = await self.fetch_file_content(repo_name, file_path)
            if content:
                signals = detect_signals(content, file_path)
                all_signals.extend(signals)

        if all_signals:
            await self.db.insert_signal_instances(repo_id, all_signals)

        logger.info(f"Repo {repo_name}: found {len(all_signals)} signals")
        return len(all_signals)

    async def run_extraction(self):
        """Main extraction cycle: search repos, analyze them."""
        query = f"language:python stars:>{self.min_stars}"
        total_repos = 0
        total_signals = 0
        run_id = await self.db.start_run()

        for page in range(1, MAX_PAGES + 1):
            repos = await self.search_repositories(query, page)
            if not repos:
                break
            total_repos += len(repos)

            for repo in repos:
                signals_found = await self.analyze_repo(repo)
                total_signals += signals_found

        await self.db.finish_run(run_id, total_repos, total_signals)
        logger.info(f"Extraction complete: {total_repos} repos, {total_signals} signals")
