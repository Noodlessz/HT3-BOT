from __future__ import annotations

import logging

import discord

from database.promotions import PromotionRepository
from services.promotion_announcer import PromotionAnnouncerService
from utils.exceptions import DiscordPublicationError

logger = logging.getLogger(__name__)


async def recover_unannounced_promotions(
    bot: discord.Client,
    promotion_repo: PromotionRepository,
    announcer: PromotionAnnouncerService,
) -> int:
    pending = await promotion_repo.get_unannounced_promotions()
    if not pending:
        return 0

    logger.info(
        "Recovering unannounced promotion events",
        extra={"context": {"pending_count": len(pending)}},
    )

    recovered = 0
    for promo in pending:
        try:
            await announcer.publish_promotion(bot, promo)
            recovered += 1
        except DiscordPublicationError as exc:
            logger.error(
                "Failed to recover unannounced promotion",
                extra={"context": {"event_id": promo["event_id"], "error": str(exc)}},
            )

    return recovered
