from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING

from utils.exceptions import DatabaseError

logger = logging.getLogger(__name__)


class MongoDBManager:
    def __init__(self, uri: str, database_name: str, client: Any | None = None) -> None:
        self.uri = uri
        self.database_name = database_name
        self._client = client or AsyncIOMotorClient(
            uri,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000,
        )
        self.db: AsyncIOMotorDatabase = self._client[database_name]

    async def connect_and_verify(self) -> None:
        try:
            await self._client.admin.command("ping")
            await self.ensure_indexes()
            logger.info(
                "Connected to MongoDB and verified indexes",
                extra={"context": {"database": self.database_name}},
            )
        except Exception as exc:
            raise DatabaseError("Failed to connect to MongoDB or create indexes.") from exc

    async def ensure_indexes(self) -> None:
        await self.db.players.create_index([("uuid", ASCENDING)], unique=True, name="idx_players_uuid_unique")
        await self.db.players.create_index([("current_tier", ASCENDING)], name="idx_players_current_tier")

        await self.db.promotions.create_index(
            [("event_id", ASCENDING)], unique=True, name="idx_promotions_event_id_unique"
        )
        await self.db.promotions.create_index(
            [("player_uuid", ASCENDING), ("detected_at", ASCENDING)],
            name="idx_promotions_player_detected",
        )
        await self.db.promotions.create_index(
            [("announcement_status", ASCENDING)],
            name="idx_promotions_status",
        )

        await self.db.bot_config.create_index([("key", ASCENDING)], unique=True, name="idx_bot_config_key_unique")

    async def is_initial_sync_completed(self) -> bool:
        doc = await self.db.bot_config.find_one({"key": "sword_initial_sync"})
        return bool(doc and doc.get("completed") is True)

    async def mark_initial_sync_completed(self, player_count: int) -> None:
        await self.db.bot_config.update_one(
            {"key": "sword_initial_sync"},
            {
                "$set": {
                    "key": "sword_initial_sync",
                    "completed": True,
                    "completed_at": datetime.now(timezone.utc),
                    "baseline_player_count": player_count,
                }
            },
            upsert=True,
        )

    async def close(self) -> None:
        self._client.close()
