from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

from api.leaderboard_parser import (
    RawLeaderboardRow,
    SwordPlayerSnapshot,
    parse_leaderboard_page,
    parse_sword_ranked_profile,
)
from utils.exceptions import PvPHQAPIError

logger = logging.getLogger(__name__)


class PvPHQClient:
    def __init__(
        self,
        base_url: str,
        user_agent: str,
        max_leaderboard_pages: int = 10,
        max_concurrent_profiles: int = 5,
        timeout_seconds: float = 15.0,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.user_agent = user_agent
        self.max_leaderboard_pages = max_leaderboard_pages
        self.max_concurrent_profiles = max_concurrent_profiles
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self._session: aiohttp.ClientSession | None = None

    async def start(self) -> None:
        if self._session is None or self._session.closed:
            headers = {
                "Accept": "application/json",
                "User-Agent": self.user_agent,
            }
            timeout = aiohttp.ClientTimeout(total=self.timeout_seconds)
            self._session = aiohttp.ClientSession(headers=headers, timeout=timeout)

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def __aenter__(self) -> "PvPHQClient":
        await self.start()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.close()

    async def _get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        if self._session is None or self._session.closed:
            await self.start()
        assert self._session is not None

        url = f"{self.base_url}/{path.lstrip('/')}"
        for attempt in range(1, self.max_retries + 1):
            try:
                async with self._session.get(url, params=params) as resp:
                    if resp.status == 429:
                        retry_after = float(resp.headers.get("Retry-After", "60"))
                        logger.warning(
                            "PvPHQ rate limit hit (HTTP 429); sleeping before retry",
                            extra={"context": {"url": url, "retry_after": retry_after, "attempt": attempt}},
                        )
                        await asyncio.sleep(retry_after)
                        continue

                    if resp.status == 403:
                        raise PvPHQAPIError(
                            "PvPHQ returned HTTP 403 Forbidden. Verify PVPHQ_USER_AGENT includes app name, version, and contact info."
                        )

                    if resp.status >= 500:
                        logger.warning(
                            "PvPHQ server error; retrying",
                            extra={"context": {"url": url, "status": resp.status, "attempt": attempt}},
                        )
                        await asyncio.sleep(2 ** (attempt - 1))
                        continue

                    if resp.status >= 400:
                        text = await resp.text()
                        raise PvPHQAPIError(f"PvPHQ HTTP {resp.status} for {url}: {text[:200]}")

                    return await resp.json(content_type=None)

            except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                if attempt == self.max_retries:
                    raise PvPHQAPIError(f"Network/timeout error calling {url}") from exc
                await asyncio.sleep(2 ** (attempt - 1))

        raise PvPHQAPIError(f"Exhausted retries calling {url}")

    async def fetch_sword_leaderboard_rows(self) -> list[RawLeaderboardRow]:
        all_rows: list[RawLeaderboardRow] = []
        seen_uuids: set[str] = set()

        for page in range(1, self.max_leaderboard_pages + 1):
            if page > 10:
                await asyncio.sleep(12.5)

            payload = await self._get_json("/leaderboard/SWORD", params={"page": page})
            rows = parse_leaderboard_page(payload)
            if not rows:
                break

            for row in rows:
                if row.uuid not in seen_uuids:
                    seen_uuids.add(row.uuid)
                    all_rows.append(row)

        return all_rows

    async def fetch_player_ranked_profile(self, player_uuid: str) -> Any:
        return await self._get_json(f"/ranked/{player_uuid}")

    async def fetch_sword_snapshots(self) -> list[SwordPlayerSnapshot]:
        rows = await self.fetch_sword_leaderboard_rows()
        if not rows:
            return []

        semaphore = asyncio.Semaphore(self.max_concurrent_profiles)
        snapshots: list[SwordPlayerSnapshot] = []

        async def resolve_one(row: RawLeaderboardRow) -> SwordPlayerSnapshot | None:
            async with semaphore:
                try:
                    profile = await self.fetch_player_ranked_profile(row.uuid)
                    return parse_sword_ranked_profile(row, profile)
                except PvPHQAPIError as exc:
                    logger.warning(
                        "Failed to fetch ranked profile for leaderboard player",
                        extra={"context": {"uuid": row.uuid, "ign": row.ign, "error": str(exc)}},
                    )
                    return None

        results = await asyncio.gather(*(resolve_one(r) for r in rows))
        for item in results:
            if item is not None:
                snapshots.append(item)

        snapshots.sort(key=lambda s: s.leaderboard_position)
        return snapshots
