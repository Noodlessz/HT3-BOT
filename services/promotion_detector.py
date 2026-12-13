from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from api.leaderboard_parser import SwordPlayerSnapshot
from database.mongodb import MongoDBManager
from database.players import PlayerRepository
from database.promotions import PromotionRepository
from utils.validators import is_ht3_or_higher, is_tier_promotion

logger = logging.getLogger(__name__)


class PromotionDetectorService:
    def __init__(
        self,
        db_manager: MongoDBManager,
        player_repo: PlayerRepository,
        promotion_repo: PromotionRepository,
    ) -> None:
        self.db_manager = db_manager
        self.player_repo = player_repo
        self.promotion_repo = promotion_repo

    async def process_snapshots(
        self,
        snapshots: list[SwordPlayerSnapshot],
    ) -> list[dict[str, Any]]:
        now = datetime.now(timezone.utc)
        initial_sync_done = await self.db_manager.is_initial_sync_completed()

        if not initial_sync_done:
            logger.info(
                "Running initial Sword leaderboard baseline synchronization",
                extra={"context": {"player_count": len(snapshots)}},
            )
            for snap in snapshots:
                existing = await self.player_repo.get_by_uuid(snap.uuid)
                baseline_announced = snap.tier if is_ht3_or_higher(snap.tier) else None
                await self.player_repo.upsert_player_snapshot(
                    snapshot=snap,
                    previous_tier=existing.get("current_tier") if existing else None,
                    last_announced_tier=baseline_announced,
                    now=now,
                )

            await self.db_manager.mark_initial_sync_completed(len(snapshots))
            logger.info(
                "Completed initial Sword leaderboard baseline synchronization",
                extra={"context": {"player_count": len(snapshots)}},
            )
            return []

        created_promotions: list[dict[str, Any]] = []

        for snap in snapshots:
            existing = await self.player_repo.get_by_uuid(snap.uuid)
            stored_current_tier: str | None = existing.get("current_tier") if existing else None
            stored_previous_tier: str | None = existing.get("previous_tier") if existing else None
            last_announced_tier: str | None = existing.get("last_announced_tier") if existing else None

            if existing is None:
                previous_tier_for_record = None
                qualifies = is_ht3_or_higher(snap.tier)
            elif stored_current_tier != snap.tier:
                previous_tier_for_record = stored_current_tier
                qualifies = is_tier_promotion(stored_current_tier, snap.tier)
            else:
                previous_tier_for_record = stored_previous_tier
                qualifies = False

            await self.player_repo.upsert_player_snapshot(
                snapshot=snap,
                previous_tier=previous_tier_for_record,
                now=now,
            )

            if not qualifies:
                continue

            if last_announced_tier is not None and not is_tier_promotion(last_announced_tier, snap.tier):
                continue

            promo_doc = await self.promotion_repo.create_promotion_event(
                player_uuid=snap.uuid,
                ign=snap.ign,
                gamemode=snap.gamemode,
                previous_tier=previous_tier_for_record,
                new_tier=snap.tier,
                leaderboard_position=snap.leaderboard_position,
                detected_at=now,
            )

            if promo_doc is not None:
                logger.info(
                    "Detected qualifying Sword HT3+ promotion",
                    extra={
                        "context": {
                            "event_id": promo_doc["event_id"],
                            "uuid": snap.uuid,
                            "ign": snap.ign,
                            "previous_tier": previous_tier_for_record,
                            "new_tier": snap.tier,
                            "position": snap.leaderboard_position,
                        }
                    },
                )
                created_promotions.append(promo_doc)

        return created_promotions
