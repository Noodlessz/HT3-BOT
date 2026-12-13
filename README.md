# HT3 Sword Promotion & Review Discord Bot (Part 1: Initial Build)

Monitors the PvPHQ `SWORD` leaderboard, resolves each player's `grantedTier` (`LT5`–`HT1`), stores player and promotion records in MongoDB (`ht3_bot`), and publishes deduplicated embeds to `#ht3-promotions`.

## Quick Start
1. `cp .env.example .env` and fill in `DISCORD_TOKEN`, `DISCORD_GUILD_ID`, `PROMOTION_CHANNEL_ID`, and `PVPHQ_USER_AGENT`.
2. Start with Docker: `docker compose up -d --build`
3. Run tests: `pytest -v`
