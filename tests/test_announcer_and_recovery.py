from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import discord
import pytest
from mongomock_motor import AsyncMongoMockClient

from database.mongodb import MongoDBManager
from database.players import PlayerRepository
from database.promotions import PromotionRepository
from services.promotion_announcer import PromotionAnnouncerService
from tasks.recovery import recover_unannounced_promotions
from utils.exceptions import DiscordPublicationError


@pytest.mark.asyncio
async def test_failed_publication_recovers_without_duplicate() -> None:
    mock_client = AsyncMongoMockClient()
    db_mgr = MongoDBManager("mongodb://localhost:27017", "test_recovery", client=mock_client)
    await db_mgr.ensure_indexes()

    player_repo = PlayerRepository(db_mgr.db)
    promo_repo = PromotionRepository(db_mgr.db)
    announcer = PromotionAnnouncerService(promo_repo, player_repo, channel_id=999999)

    promo = await promo_repo.create_promotion_event(
        player_uuid="d5048416-88e2-4a83-a56f-953ab38cd73d",
        ign="Zenith",
        gamemode="SWORD",
        previous_tier="LT3",
        new_tier="HT3",
        leaderboard_position=12,
    )
    assert promo is not None

    failing_channel = MagicMock(spec=discord.TextChannel)
    failing_channel.id = 999999
    failing_channel.send = AsyncMock(side_effect=discord.HTTPException(MagicMock(status=503), "Unavailable"))

    bot = MagicMock(spec=discord.Client)
    bot.get_channel = MagicMock(return_value=failing_channel)

    with pytest.raises(DiscordPublicationError):
        await announcer.publish_promotion(bot, promo)

    sent_message = MagicMock()
    sent_message.id = 777888999
    working_channel = MagicMock(spec=discord.TextChannel)
    working_channel.id = 999999
    working_channel.send = AsyncMock(return_value=sent_message)
    bot.get_channel = MagicMock(return_value=working_channel)

    recovered = await recover_unannounced_promotions(bot, promo_repo, announcer)
    assert recovered == 1

    recovered_again = await recover_unannounced_promotions(bot, promo_repo, announcer)
    assert recovered_again == 0
    assert working_channel.send.call_count == 1
