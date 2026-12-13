from __future__ import annotations

import logging
from typing import Any

import discord

from database.players import PlayerRepository
from database.promotions import PromotionRepository
from discord_bot.embeds import build_promotion_embed
from utils.exceptions import DiscordPublicationError

logger = logging.getLogger(__name__)


class PromotionAnnouncerService:
    def __init__(
        self,
        promotion_repo: PromotionRepository,
        player_repo: PlayerRepository,
        channel_id: int,
    ) -> None:
        self.promotion_repo = promotion_repo
        self.player_repo = player_repo
        self.channel_id = channel_id

    async def publish_promotion(
        self,
        bot: discord.Client,
        promotion: dict[str, Any],
    ) -> int:
        event_id: str = promotion["event_id"]

        if promotion.get("announcement_status") == "ANNOUNCED" and promotion.get("discord_message_id"):
            return int(promotion["discord_message_id"])

        channel = bot.get_channel(self.channel_id)
        if channel is None:
            try:
                channel = await bot.fetch_channel(self.channel_id)
            except discord.DiscordException as exc:
                await self.promotion_repo.mark_failed(event_id, f"Channel fetch error: {exc}")
                raise DiscordPublicationError(f"Failed to fetch channel {self.channel_id}") from exc

        if not isinstance(channel, discord.TextChannel):
            await self.promotion_repo.mark_failed(event_id, "Configured channel is not a text channel.")
            raise DiscordPublicationError(f"Channel {self.channel_id} is not a TextChannel.")

        embed = build_promotion_embed(promotion)
        try:
            message = await channel.send(embed=embed)
        except discord.Forbidden as exc:
            await self.promotion_repo.mark_failed(event_id, "Missing Discord permissions to send embeds.")
            raise DiscordPublicationError("Missing permissions in promotion channel.") from exc
        except discord.DiscordException as exc:
            await self.promotion_repo.mark_failed(event_id, f"Discord send error: {exc}")
            raise DiscordPublicationError(f"Failed to send promotion embed: {exc}") from exc

        await self.promotion_repo.mark_announced(
            event_id=event_id,
            channel_id=channel.id,
            message_id=message.id,
        )
        await self.player_repo.set_last_announced_tier(
            player_uuid=promotion["player_uuid"],
            tier=promotion["new_tier"],
        )

        logger.info(
            "Published Sword promotion embed to Discord",
            extra={
                "context": {
                    "event_id": event_id,
                    "channel_id": channel.id,
                    "message_id": message.id,
                }
            },
        )
        return message.id
