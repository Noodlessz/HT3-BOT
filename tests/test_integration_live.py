from __future__ import annotations

import os
import pytest

from api.pvp_hq import PvPHQClient


@pytest.mark.asyncio
@pytest.mark.skipif(
    os.getenv("RUN_LIVE_PVPHQ_TESTS") != "1",
    reason="Set RUN_LIVE_PVPHQ_TESTS=1 to run live integration checks against https://pvphq.com/api",
)
async def test_live_pvphq_sword_leaderboard() -> None:
    async with PvPHQClient(
        base_url="https://pvphq.com/api",
        user_agent="HT3SwordBot-IntegrationTest/1.0 (github.com/ht3-sword-bot)",
        max_leaderboard_pages=1,
        max_concurrent_profiles=3,
    ) as client:
        rows = await client.fetch_sword_leaderboard_rows()
        assert len(rows) > 0
        profile = await client.fetch_player_ranked_profile(rows[0].uuid)
        assert profile is not None
        assert "SWORD" in profile.get("data", {})
