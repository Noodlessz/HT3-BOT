from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from api.leaderboard_parser import SwordPlayerSnapshot


class PlayerRepository:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db.players

    async def get_by_uuid(self, player_uuid: str) -> dict[str, Any] | None:
        return await self.collection.find_one({"uuid": player_uuid})

    async def upsert_player_snapshot(
        self,
        snapshot: SwordPlayerSnapshot,
        previous_tier: str | None,
        last_announced_tier: str | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        ts = now or datetime.now(timezone.utc)
        set_fields: dict[str, Any] = {
            "ign": snapshot.ign,
            "gamemode": snapshot.gamemode,
            "current_tier": snapshot.tier,
            "previous_tier": previous_tier,
            "leaderboard_position": snapshot.leaderboard_position,
            "rating": snapshot.rating,
            "last_seen": ts,
            "last_updated": ts,
        }
        if last_announced_tier is not None:
            set_fields["last_announced_tier"] = last_announced_tier

        set_on_insert: dict[str, Any] = {
            "uuid": snapshot.uuid,
            "first_seen": ts,
        }
        if last_announced_tier is None:
            set_on_insert["last_announced_tier"] = None

        await self.collection.update_one(
            {"uuid": snapshot.uuid},
            {
                "$set": set_fields,
                "$setOnInsert": set_on_insert,
            },
            upsert=True,
        )
        doc = await self.get_by_uuid(snapshot.uuid)
        assert doc is not None
        return doc

    async def set_last_announced_tier(self, player_uuid: str, tier: str) -> None:
        await self.collection.update_one(
            {"uuid": player_uuid},
            {
                "$set": {
                    "last_announced_tier": tier,
                    "last_updated": datetime.now(timezone.utc),
                }
            },
        )
