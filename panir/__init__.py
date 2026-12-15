# -*- coding: utf-8 -*-
"""panir.py — کتابخانهٔ مدرن پایتون برای ساخت ربات‌های پنیر.

Usage::

    import panir

    bot = panir.Client(token="YOUR_BOT_TOKEN")

    @bot.event
    async def on_ready():
        print("Logged in as", bot.user.username)

    @bot.event
    async def on_message(message):
        if message.content == "!ping":
            await message.reply("Pong!")

    bot.run()
"""
from __future__ import annotations

from .client import BadArgument, Client, Command, CommandError, Context
from .embed import AllowedMentions, Color, Colour, Embed
from .errors import (
    ClientException,
    ConnectionClosed,
    Forbidden,
    GatewayError,
    HTTPException,
    InvalidData,
    LoginError,
    NotFound,
    PanirError,
    RateLimited,
    Unauthorized,
)
from .gateway import Gateway
from .http import API_BASE, HTTPClient
from .intents import Intents
from .models import (
    Attachment,
    Channel,
    Emoji,
    Guild,
    Member,
    Message,
    Object,
    Reaction,
    Role,
    Sticker,
    User,
)
from .utils import find, get, parse_time, snowflake_time

__all__ = (
    # core
    "Client",
    "Command",
    "Context",
    "CommandError",
    "BadArgument",
    "HTTPClient",
    "Gateway",
    "API_BASE",
    # models
    "Attachment",
    "Channel",
    "Emoji",
    "Guild",
    "Member",
    "Message",
    "Object",
    "Reaction",
    "Role",
    "Sticker",
    "User",
    # embeds
    "Embed",
    "Colour",
    "Color",
    "AllowedMentions",
    # intents
    "Intents",
    # errors
    "PanirError",
    "ClientException",
    "LoginError",
    "ConnectionClosed",
    "GatewayError",
    "InvalidData",
    "HTTPException",
    "Unauthorized",
    "Forbidden",
    "NotFound",
    "RateLimited",
    # utils
    "find",
    "get",
    "parse_time",
    "snowflake_time",
)

__version__ = "0.1.1"
__license__ = "MIT"
__author__ = "panir.py developers"
