from __future__ import annotations

from api.leaderboard_parser import (
    RawLeaderboardRow,
    parse_leaderboard_page,
    parse_sword_ranked_profile,
)


def test_parse_leaderboard_page_valid_and_invalid_rows() -> None:
    sample_payload = [
        {"position": 1, "uuid": "d57d4dfa-67b1-4331-b40c-ab2e03068e88", "name": "Dodged", "elo": 1850},
        {"position": 2, "uuid": "invalid-uuid", "name": "BadUUID", "elo": 1700},
        {"position": 3, "uuid": "d5048416-88e2-4a83-a56f-953ab38cd73d", "name": "", "elo": 1650},
        {"position": -1, "uuid": "d5048416-88e2-4a83-a56f-953ab38cd73d", "name": "NegPos", "elo": 1600},
    ]

    rows = parse_leaderboard_page(sample_payload)
    assert len(rows) == 1
    assert rows[0] == RawLeaderboardRow(
        uuid="d57d4dfa-67b1-4331-b40c-ab2e03068e88",
        ign="Dodged",
        position=1,
        elo=1850,
    )


def test_parse_sword_ranked_profile() -> None:
    row = RawLeaderboardRow(
        uuid="d5048416-88e2-4a83-a56f-953ab38cd73d",
        ign="Zenith",
        position=12,
        elo=1720,
    )
    ranked_payload = {
        "_id": "d5048416-88e2-4a83-a56f-953ab38cd73d",
        "data": {
            "SWORD": {
                "rating": 1725,
                "grantedTier": "HT3",
                "leaderboardPosition": 12,
            }
        },
        "globalPosition": 40,
        "rank": "HT3",
    }

    snap = parse_sword_ranked_profile(row, ranked_payload)
    assert snap is not None
    assert snap.uuid == "d5048416-88e2-4a83-a56f-953ab38cd73d"
    assert snap.ign == "Zenith"
    assert snap.tier == "HT3"
    assert snap.leaderboard_position == 12
    assert snap.rating == 1725


def test_parse_sword_ranked_profile_missing_sword_ladder() -> None:
    row = RawLeaderboardRow(
        uuid="d5048416-88e2-4a83-a56f-953ab38cd73d",
        ign="Zenith",
        position=12,
        elo=1720,
    )
    assert parse_sword_ranked_profile(row, {"_id": row.uuid, "data": {}}) is None
    assert parse_sword_ranked_profile(row, None) is None
