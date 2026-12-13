from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError


def build_promotion_event_id(
    player_uuid: str,
    gamemode: str,
    previous_tier: str | None,
    new_tier: str,
) -> str:
    prev_label = previous_tier if previous_tier else "NONE"
    return f"{gamemode}:{player_uuid}:{prev_label}->{new_tier}"


class PromotionRepository:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db.promotions

    async def create_promotion_event(
        self,
        *,
        player_uuid: str,
        ign: str,
        gamemode: str,
        previous_tier: str | None,
        new_tier: str,
        leaderboard_position: int,
        detected_at: datetime | None = None,
    ) -> dict[str, Any] | None:
        ts = detected_at or datetime.now(timezone.utc)
        event_id = build_promotion_event_id(player_uuid, gamemode, previous_tier, new_tier)

        document: dict[str, Any] = {
            "event_id": event_id,
            "player_uuid": player_uuid,
            "ign": ign,
            "gamemode": gamemode,
            "previous_tier": previous_tier,
            "new_tier": new_tier,
            "leaderboard_position": leaderboard_position,
            "detected_at": ts,
            "announced_at": None,
            "discord_channel_id": None,
            "discord_message_id": None,
            "announcement_status": "PENDING",
        }

        try:
            result = await self.collection.insert_one(document)
            document["_id"] = result.inserted_id
            return document
        except DuplicateKeyError:
            return None

    async def mark_announced(
        self,
        event_id: str,
        channel_id: int,
        message_id: int,
        announced_at: datetime | None = None,
    ) -> None:
        ts = announced_at or datetime.now(timezone.utc)
        await self.collection.update_one(
            {"event_id": event_id},
            {
                "$set": {
                    "announced_at": ts,
                    "discord_channel_id": str(channel_id),
                    "discord_message_id": str(message_id),
                    "announcement_status": "ANNOUNCED",
                }
            },
        )

    async def mark_failed(self, event_id: str, error_reason: str) -> None:
        await self.collection.update_one(
            {"event_id": event_id},
            {
                "$set": {
                    "announcement_status": "FAILED",
                    "last_error": error_reason[:300],
                }
            },
        )

    async def get_unannounced_promotions(self) -> list[dict[str, Any]]:
        cursor = self.collection.find(
            {
                "announcement_status": {"$in": ["PENDING", "FAILED"]},
                "discord_message_id": None,
            }
        ).sort("detected_at", 1)
        return await cursor.to_list(length=500)
