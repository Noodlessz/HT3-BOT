from __future__ import annotations

import asyncio
import logging

import discord

from api.pvp_hq import PvPHQClient
from database.promotions import PromotionRepository
from services.promotion_announcer import PromotionAnnouncerService
from services.promotion_detector import PromotionDetectorService
from tasks.recovery import recover_unannounced_promotions
from utils.exceptions import DiscordPublicationError, PvPHQAPIError

logger = logging.getLogger(__name__)


class LeaderboardPollingRunner:
    def __init__(
        self,
        bot: discord.Client,
        api_client: PvPHQClient,
        detector: PromotionDetectorService,
        announcer: PromotionAnnouncerService,
        promotion_repo: PromotionRepository,
        poll_interval_seconds: int,
    ) -> None:
        self.bot = bot
        self.api_client = api_client
        self.detector = detector
        self.announcer = announcer
        self.promotion_repo = promotion_repo
        self.poll_interval_seconds = poll_interval_seconds
        self._cycle_lock = asyncio.Lock()
        self._task: asyncio.Task[None] | None = None
        self._stopped = asyncio.Event()

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._stopped.clear()
            self._task = asyncio.create_task(self._run_loop(), name="sword-leaderboard-poller")

    async def stop(self) -> None:
        self._stopped.set()
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def run_single_cycle(self) -> int:
        if self._cycle_lock.locked():
            logger.warning("Skipping polling cycle because previous cycle is still running.")
            return 0

        async with self._cycle_lock:
            await recover_unannounced_promotions(self.bot, self.promotion_repo, self.announcer)

            snapshots = await self.api_client.fetch_sword_snapshots()
            if not snapshots:
                logger.warning("PvPHQ Sword leaderboard returned 0 valid snapshots.")
                return 0

            new_promotions = await self.detector.process_snapshots(snapshots)
            announced_count = 0

            for promo in new_promotions:
                try:
                    await self.announcer.publish_promotion(self.bot, promo)
                    announced_count += 1
                except DiscordPublicationError as exc:
                    logger.error(
                        "Promotion detected and saved, but Discord publication failed (will retry next cycle)",
                        extra={"context": {"event_id": promo["event_id"], "error": str(exc)}},
                    )

            return announced_count

    async def _run_loop(self) -> None:
        await self.bot.wait_until_ready()
        logger.info(
            "Starting Sword leaderboard polling loop",
            extra={"context": {"interval_seconds": self.poll_interval_seconds}},
        )

        while not self._stopped.is_set():
            try:
                await self.run_single_cycle()
            except PvPHQAPIError as exc:
                logger.error("PvPHQ API error during polling cycle", extra={"context": {"error": str(exc)}})
            except Exception:
                logger.exception("Unexpected error during Sword leaderboard polling cycle")

            try:
                await asyncio.wait_for(self._stopped.wait(), timeout=self.poll_interval_seconds)
            except asyncio.TimeoutError:
                continue
