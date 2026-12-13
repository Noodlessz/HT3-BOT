from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from utils.validators import normalize_tier, normalize_uuid

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RawLeaderboardRow:
    uuid: str
    ign: str
    position: int
    elo: int | None


@dataclass(frozen=True)
class SwordPlayerSnapshot:
    uuid: str
    ign: str
    tier: str
    leaderboard_position: int
    rating: int | None
    gamemode: str = "SWORD"


def parse_leaderboard_page(payload: Any) -> list[RawLeaderboardRow]:
    if not isinstance(payload, list):
        logger.warning("Unexpected leaderboard payload type", extra={"context": {"type": type(payload).__name__}})
        return []

    rows: list[RawLeaderboardRow] = []
    for item in payload:
        if not isinstance(item, dict):
            continue

        norm_uuid = normalize_uuid(item.get("uuid"))
        name = item.get("name")
        position = item.get("position")

        if not norm_uuid or not isinstance(name, str) or not name.strip():
            logger.debug("Skipping leaderboard row with missing UUID or name", extra={"context": {"item": item}})
            continue

        if not isinstance(position, int) or position < 1:
            logger.debug("Skipping leaderboard row with invalid position", extra={"context": {"uuid": norm_uuid}})
            continue

        elo_raw = item.get("elo")
        elo = elo_raw if isinstance(elo_raw, int) else None

        rows.append(
            RawLeaderboardRow(
                uuid=norm_uuid,
                ign=name.strip(),
                position=position,
                elo=elo,
            )
        )

    return rows


def parse_sword_ranked_profile(
    row: RawLeaderboardRow,
    ranked_payload: Any,
) -> SwordPlayerSnapshot | None:
    if ranked_payload is None or not isinstance(ranked_payload, dict):
        logger.debug("Empty or non-dict ranked profile", extra={"context": {"uuid": row.uuid}})
        return None

    data_map = ranked_payload.get("data")
    if not isinstance(data_map, dict):
        return None

    sword_stats = data_map.get("SWORD")
    if not isinstance(sword_stats, dict):
        logger.debug("Player has no SWORD stats entry", extra={"context": {"uuid": row.uuid}})
        return None

    tier = normalize_tier(sword_stats.get("grantedTier"))
    if tier is None:
        logger.debug(
            "Missing or unrecognized SWORD grantedTier",
            extra={"context": {"uuid": row.uuid, "raw_tier": sword_stats.get("grantedTier")}},
        )
        return None

    profile_pos = sword_stats.get("leaderboardPosition")
    position = profile_pos if isinstance(profile_pos, int) and profile_pos > 0 else row.position

    rating_raw = sword_stats.get("rating")
    rating = rating_raw if isinstance(rating_raw, int) else row.elo

    return SwordPlayerSnapshot(
        uuid=row.uuid,
        ign=row.ign,
        tier=tier,
        leaderboard_position=position,
        rating=rating,
        gamemode="SWORD",
    )
