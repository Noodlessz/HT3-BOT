from __future__ import annotations


class HT3BotError(Exception):
    pass


class PvPHQAPIError(HT3BotError):
    pass


class DatabaseError(HT3BotError):
    pass


class DiscordPublicationError(HT3BotError):
    pass
