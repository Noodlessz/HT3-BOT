from __future__ import annotations

import uuid

TIER_ORDER: tuple[str, ...] = (
    "LT5",
    "MT5",
    "HT5",
    "LT4",
    "MT4",
    "HT4",
    "LT3",
    "MT3",
    "HT3",
    "LT2",
    "MT2",
    "HT2",
    "LT1",
    "MT1",
    "HT1",
)

TIER_RANK_MAP: dict[str, int] = {tier: idx for idx, tier in enumerate(TIER_ORDER)}
HT3_MIN_INDEX: int = TIER_RANK_MAP["HT3"]


def normalize_uuid(raw_uuid: str | None) -> str | None:
    if not raw_uuid or not isinstance(raw_uuid, str):
        return None
    try:
        return str(uuid.UUID(raw_uuid.strip()))
    except (ValueError, AttributeError):
        return None


def normalize_tier(raw_tier: str | None) -> str | None:
    if not raw_tier or not isinstance(raw_tier, str):
        return None
    cleaned = raw_tier.strip().upper()
    return cleaned if cleaned in TIER_RANK_MAP else None


def is_ht3_or_higher(tier: str | None) -> bool:
    normalized = normalize_tier(tier)
    if normalized is None:
        return False
    return TIER_RANK_MAP[normalized] >= HT3_MIN_INDEX


def is_tier_promotion(previous_tier: str | None, new_tier: str | None) -> bool:
    norm_new = normalize_tier(new_tier)
    if norm_new is None or not is_ht3_or_higher(norm_new):
        return False

    if previous_tier is None:
        return True

    norm_prev = normalize_tier(previous_tier)
    if norm_prev is None:
        return True

    return TIER_RANK_MAP[norm_new] > TIER_RANK_MAP[norm_prev]
