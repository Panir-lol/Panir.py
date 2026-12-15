# -*- coding: utf-8 -*-
"""Gateway Intents — سازگار با سبک رایج کتابخانه‌ها.

.. note::
    پنیر در حال حاضر **Gateway Intents ندارد** و فیلد ``intents`` در پیام
    Identify صرفاً نادیده گرفته می‌شود. این کلاس برای سازگاری با سبک رایج
    کتابخانه‌های ربات و آمادگی برای آینده نگه داشته شده است؛ تعیین نکردن آن
    هم هیچ اشکالی ندارد و هیچ رویدادی را از دست نمی‌دهی.
"""
from __future__ import annotations

__all__ = ("Intents",)


class Intents:
    """پرچم‌های بیت‌محور برای فیلتر کردن رویدادهای گیت‌وی.

    Usage::

        intents = panir.Intents.DEFAULT
        bot = panir.Client(token="...", intents=intents)
    """

    NONE = 0
    GUILDS = 1 << 0
    GUILD_MEMBERS = 1 << 1
    GUILD_MODERATION = 1 << 2
    GUILD_EXPRESSIONS = 1 << 3
    GUILD_INVITES = 1 << 4
    GUILD_VOICE_STATES = 1 << 5
    GUILD_PRESENCES = 1 << 6
    GUILD_MESSAGES = 1 << 9
    GUILD_MESSAGE_REACTIONS = 1 << 10
    GUILD_MESSAGE_TYPING = 1 << 11
    DIRECT_MESSAGES = 1 << 12
    DIRECT_MESSAGE_REACTIONS = 1 << 13
    DIRECT_MESSAGE_TYPING = 1 << 14
    MESSAGE_CONTENT = 1 << 15

    #: ترکیب پرکاربرد برای ربات‌های پیام‌محور
    DEFAULT = GUILDS | GUILD_MESSAGES | DIRECT_MESSAGES | GUILD_MESSAGE_REACTIONS
    #: همهٔ پرچم‌ها
    ALL = (
        GUILDS
        | GUILD_MEMBERS
        | GUILD_MODERATION
        | GUILD_EXPRESSIONS
        | GUILD_INVITES
        | GUILD_VOICE_STATES
        | GUILD_PRESENCES
        | GUILD_MESSAGES
        | GUILD_MESSAGE_REACTIONS
        | GUILD_MESSAGE_TYPING
        | DIRECT_MESSAGES
        | DIRECT_MESSAGE_REACTIONS
        | DIRECT_MESSAGE_TYPING
        | MESSAGE_CONTENT
    )

    VALID_FLAGS = {
        name: value
        for name, value in vars().items()
        if name.isupper() and name not in ("NONE", "DEFAULT", "ALL", "VALID_FLAGS") and isinstance(value, int)
    }

    def __init__(self, **flags: bool) -> None:
        self.value: int = 0
        for name, enabled in flags.items():
            if name not in self.VALID_FLAGS:
                raise ValueError(f"Unknown intent flag: {name!r}")
            if enabled:
                self.value |= self.VALID_FLAGS[name]

    def __int__(self) -> int:
        return self.value

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Intents):
            return self.value == other.value
        if isinstance(other, int):
            return self.value == other
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self.value)

    def __repr__(self) -> str:
        names = [name for name, bit in self.VALID_FLAGS.items() if self.value & bit]
        return f"<Intents {', '.join(names) or 'NONE'}>"

    def is_enabled(self) -> bool:
        """آیا حداقل یک پرچم روشن است؟"""
        return self.value != 0
