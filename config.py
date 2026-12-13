from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class BotConfig:
    discord_token: str
    discord_guild_id: int
    promotion_channel_id: int
    mongodb_uri: str
    mongodb_database: str
    pvphq_api_base_url: str
    pvphq_user_agent: str
    pvphq_max_leaderboard_pages: int
    pvphq_max_concurrent_profile_requests: int
    poll_interval_seconds: int
    log_level: str

    @classmethod
    def from_env(cls) -> "BotConfig":
        discord_token = os.getenv("DISCORD_TOKEN", "").strip()
        if not discord_token:
            raise ValueError("DISCORD_TOKEN is required in environment variables.")

        guild_id_raw = os.getenv("DISCORD_GUILD_ID", "").strip()
        if not guild_id_raw.isdigit():
            raise ValueError("DISCORD_GUILD_ID must be a valid integer Snowflake.")

        channel_id_raw = os.getenv("PROMOTION_CHANNEL_ID", "").strip()
        if not channel_id_raw.isdigit():
            raise ValueError("PROMOTION_CHANNEL_ID must be a valid integer Snowflake.")

        mongodb_uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017").strip()
        mongodb_database = os.getenv("MONGODB_DATABASE", "ht3_bot").strip()

        base_url = os.getenv("PVPHQ_API_BASE_URL", "https://pvphq.com/api").strip().rstrip("/")
        user_agent = os.getenv(
            "PVPHQ_USER_AGENT",
            "HT3SwordBot/1.0 (github.com/ht3-sword-bot)",
        ).strip()
        if not user_agent:
            raise ValueError(
                "PVPHQ_USER_AGENT is required (PvPHQ blocks generic User-Agents with HTTP 403)."
            )

        max_pages = int(os.getenv("PVPHQ_MAX_LEADERBOARD_PAGES", "10"))
        max_concurrency = int(os.getenv("PVPHQ_MAX_CONCURRENT_PROFILE_REQUESTS", "5"))
        poll_interval = int(os.getenv("POLL_INTERVAL_SECONDS", "120"))
        if poll_interval < 15:
            raise ValueError("POLL_INTERVAL_SECONDS must be at least 15 seconds.")

        log_level = os.getenv("LOG_LEVEL", "INFO").strip().upper()

        return cls(
            discord_token=discord_token,
            discord_guild_id=int(guild_id_raw),
            promotion_channel_id=int(channel_id_raw),
            mongodb_uri=mongodb_uri,
            mongodb_database=mongodb_database,
            pvphq_api_base_url=base_url,
            pvphq_user_agent=user_agent,
            pvphq_max_leaderboard_pages=max(1, max_pages),
            pvphq_max_concurrent_profile_requests=max(1, max_concurrency),
            poll_interval_seconds=poll_interval,
            log_level=log_level,
        )
