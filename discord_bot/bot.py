from __future__ import annotations

import logging

import discord

from api.pvp_hq import PvPHQClient
from config import BotConfig
from database.mongodb import MongoDBManager
from database.players import PlayerRepository
from database.promotions import PromotionRepository
from services.promotion_announcer import PromotionAnnouncerService
from services.promotion_detector import PromotionDetectorService
from tasks.leaderboard_polling import LeaderboardPollingRunner

logger = logging.getLogger(__name__)


class HT3SwordBot(discord.Client):
    def __init__(self, config: BotConfig) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        super().__init__(intents=intents)

        self.config = config
        self.db_manager = MongoDBManager(
            uri=config.mongodb_uri,
            database_name=config.mongodb_database,
        )
        self.player_repo = PlayerRepository(self.db_manager.db)
        self.promotion_repo = PromotionRepository(self.db_manager.db)

        self.api_client = PvPHQClient(
            base_url=config.pvphq_api_base_url,
            user_agent=config.pvphq_user_agent,
            max_leaderboard_pages=config.pvphq_max_leaderboard_pages,
            max_concurrent_profiles=config.pvphq_max_concurrent_profile_requests,
        )
        self.detector = PromotionDetectorService(
            db_manager=self.db_manager,
            player_repo=self.player_repo,
            promotion_repo=self.promotion_repo,
        )
        self.announcer = PromotionAnnouncerService(
            promotion_repo=self.promotion_repo,
            player_repo=self.player_repo,
            channel_id=config.promotion_channel_id,
        )
        self.poller = LeaderboardPollingRunner(
            bot=self,
            api_client=self.api_client,
            detector=self.detector,
            announcer=self.announcer,
            promotion_repo=self.promotion_repo,
            poll_interval_seconds=config.poll_interval_seconds,
        )

    async def setup_hook(self) -> None:
        await self.db_manager.connect_and_verify()
        await self.api_client.start()
        self.poller.start()

    async def on_ready(self) -> None:
        assert self.user is not None
        guild = self.get_guild(self.config.discord_guild_id)
        if guild is None:
            logger.error(
                "Configured DISCORD_GUILD_ID not found in connected guilds",
                extra={"context": {"guild_id": self.config.discord_guild_id}},
            )
            return

        channel = guild.get_channel(self.config.promotion_channel_id)
        if channel is None or not isinstance(channel, discord.TextChannel):
            logger.error(
                "Configured PROMOTION_CHANNEL_ID not found or is not a text channel",
                extra={"context": {"channel_id": self.config.promotion_channel_id}},
            )
            return

        perms = channel.permissions_for(guild.me)
        missing = [
            perm_name
            for perm_name, allowed in {
                "view_channel": perms.view_channel,
                "send_messages": perms.send_messages,
                "embed_links": perms.embed_links,
                "read_message_history": perms.read_message_history,
            }.items()
            if not allowed
        ]
        if missing:
            logger.error(
                "Bot is missing required permissions in #ht3-promotions",
                extra={"context": {"channel_id": channel.id, "missing_permissions": missing}},
            )
        else:
            logger.info(
                "HT3SwordBot ready and promotion channel validated",
                extra={
                    "context": {
                        "bot_user": str(self.user),
                        "guild_id": guild.id,
                        "channel_id": channel.id,
                    }
                },
            )

    async def close(self) -> None:
        await self.poller.stop()
        await self.api_client.close()
        await self.db_manager.close()
        await super().close()
