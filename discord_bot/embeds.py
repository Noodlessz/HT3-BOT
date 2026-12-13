from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import discord

TIER_EMBED_COLORS: dict[str, int] = {
    "HT3": 0x3498DB,
    "LT2": 0x2ECC71,
    "MT2": 0x1ABC9C,
    "HT2": 0x9B59B6,
    "LT1": 0xE67E22,
    "MT1": 0xE74C3C,
    "HT1": 0xF1C40F,
}


def build_promotion_embed(promotion: dict[str, Any]) -> discord.Embed:
    ign: str = promotion["ign"]
    player_uuid: str = promotion["player_uuid"]
    new_tier: str = promotion["new_tier"]
    previous_tier: str | None = promotion.get("previous_tier")
    position: int = promotion["leaderboard_position"]
    detected_at = promotion.get("detected_at") or datetime.now(timezone.utc)

    if isinstance(detected_at, str):
        detected_at = datetime.fromisoformat(detected_at)
    if detected_at.tzinfo is None:
        detected_at = detected_at.replace(tzinfo=timezone.utc)

    color = TIER_EMBED_COLORS.get(new_tier, 0x3498DB)
    pvphq_profile_url = f"https://pvphq.com/player/{player_uuid}"

    embed = discord.Embed(
        title=f"{new_tier} Sword Promotion",
        url=pvphq_profile_url,
        color=color,
        timestamp=detected_at,
    )

    embed.add_field(name="Player", value=f"**{ign}**", inline=True)
    embed.add_field(name="New Tier", value=f"**{new_tier}**", inline=True)
    embed.add_field(name="Leaderboard Position", value=f"**#{position}**", inline=True)

    embed.add_field(
        name="Previous Tier",
        value=previous_tier if previous_tier else "Unranked / First Appearance",
        inline=True,
    )
    embed.add_field(name="UUID", value=f"`{player_uuid}`", inline=False)
    embed.add_field(
        name="PvPHQ Reference",
        value=f"[View Player on PvPHQ]({pvphq_profile_url}) • [Sword Leaderboard](https://pvphq.com/leaderboards/SWORD)",
        inline=False,
    )

    embed.set_footer(text=f"PvPHQ Sword Tracker • Event {promotion['event_id']}")
    return embed
