from __future__ import annotations

import pytest
from mongomock_motor import AsyncMongoMockClient

from api.leaderboard_parser import SwordPlayerSnapshot
from database.mongodb import MongoDBManager
from database.players import PlayerRepository
from database.promotions import PromotionRepository
from services.promotion_detector import PromotionDetectorService


@pytest.fixture
async def detector_bundle():
    mock_client = AsyncMongoMockClient()
    db_mgr = MongoDBManager("mongodb://localhost:27017", "test_ht3_bot", client=mock_client)
    await db_mgr.ensure_indexes()
    player_repo = PlayerRepository(db_mgr.db)
    promo_repo = PromotionRepository(db_mgr.db)
    detector = PromotionDetectorService(db_mgr, player_repo, promo_repo)
    return db_mgr, player_repo, promo_repo, detector


@pytest.mark.asyncio
async def test_initial_sync_establishes_baseline_without_announcing(detector_bundle) -> None:
    db_mgr, player_repo, _, detector = detector_bundle

    initial_players = [
        SwordPlayerSnapshot("11111111-1111-1111-1111-111111111111", "ExistingHT1", "HT1", 1, 2100),
        SwordPlayerSnapshot("22222222-2222-2222-2222-222222222222", "ExistingLT3", "LT3", 15, 1600),
    ]

    promos = await detector.process_snapshots(initial_players)
    assert promos == []
    assert await db_mgr.is_initial_sync_completed() is True

    p1 = await player_repo.get_by_uuid("11111111-1111-1111-1111-111111111111")
    assert p1 is not None
    assert p1["last_announced_tier"] == "HT1"


@pytest.mark.asyncio
async def test_promotion_transitions_and_duplicate_prevention(detector_bundle) -> None:
    _, _, _, detector = detector_bundle

    await detector.process_snapshots(
        [
            SwordPlayerSnapshot("11111111-1111-1111-1111-111111111111", "Climber", "LT3", 20, 1550),
            SwordPlayerSnapshot("22222222-2222-2222-2222-222222222222", "SteadyHT3", "HT3", 10, 1700),
            SwordPlayerSnapshot("33333333-3333-3333-3333-333333333333", "Demoted", "HT2", 5, 1850),
        ]
    )

    cycle2 = await detector.process_snapshots(
        [
            SwordPlayerSnapshot("11111111-1111-1111-1111-111111111111", "Climber", "HT3", 12, 1710),
            SwordPlayerSnapshot("22222222-2222-2222-2222-222222222222", "SteadyHT3", "HT3", 10, 1700),
            SwordPlayerSnapshot("33333333-3333-3333-3333-333333333333", "Demoted", "HT3", 14, 1690),
            SwordPlayerSnapshot("44444444-4444-4444-4444-444444444444", "Newcomer", "HT3", 11, 1715),
        ]
    )

    assert len(cycle2) == 2
    assert {p["ign"] for p in cycle2} == {"Climber", "Newcomer"}
