from __future__ import annotations

import asyncio
import logging

from config import BotConfig
from discord_bot.bot import HT3SwordBot
from utils.logging_config import setup_logging

logger = logging.getLogger(__name__)


async def run_bot() -> None:
    config = BotConfig.from_env()
    setup_logging(config.log_level)

    bot = HT3SwordBot(config)
    try:
        await bot.start(config.discord_token)
    finally:
        if not bot.is_closed():
            await bot.close()


def main() -> None:
    try:
        asyncio.run(run_bot())
    except KeyboardInterrupt:
        logger.info("Shutdown requested via KeyboardInterrupt.")


if __name__ == "__main__":
    main()
