# -*- coding: utf-8 -*-
"""ساختارهای تایپ‌دار (TypedDict) برای payloadهای API پنیر.

این تایپ‌ها برای این هستند که IDE هنگام ساختن دیکشنری‌ها autocomplete و
چک تایپ داشته باشد. پاس دادن دیکشنری خام هم همیشه مجاز است.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict, Union

__all__ = (
    "MessageReference",
    "AllowedMentionsPayload",
    "EmbedPayload",
    "EmbedFieldPayload",
    "SendMessagePayload",
    "EditMessagePayload",
    "CreateApplicationPayload",
    "GatewayDispatch",
    "JSONDict",
)

#: دیکشنری JSON عمومی
JSONDict = Dict[str, Any]


class MessageReference(TypedDict, total=False):
    """ارجاع یک پیام به پیام دیگر (Reply یا Forward)."""

    message_id: str
    channel_id: str
    guild_id: str
    type: int  # 0 = reply


class AllowedMentionsPayload(TypedDict, total=False):
    """کنترل اینکه کدام منشن‌ها نوتیفیکیشن بدهند."""

    parse: List[str]  # "users" | "roles" | "everyone"
    users: List[str]
    roles: List[str]
    replied_user: bool


class EmbedFieldPayload(TypedDict, total=False):
    """یک فیلد داخل امبد."""

    name: str
    value: str
    inline: bool


class EmbedPayload(TypedDict, total=False):
    """ساختار امبد rich — سقف‌ها: عنوان ۲۵۶، توضیحات ۴۰۹۶، فیلد ۲۵ عدد."""

    title: str
    description: str
    url: str
    color: int
    timestamp: str
    author: JSONDict
    footer: JSONDict
    image: JSONDict
    thumbnail: JSONDict
    fields: List[EmbedFieldPayload]


class SendMessagePayload(TypedDict, total=False):
    """بدنهٔ POST /v1/channels/{channel_id}/messages."""

    content: str
    nonce: str
    embeds: List[EmbedPayload]
    message_reference: MessageReference
    allowed_mentions: AllowedMentionsPayload
    flags: int
    sticker_ids: List[str]
    tts: bool
    poll: JSONDict


class EditMessagePayload(TypedDict, total=False):
    """بدنهٔ PATCH /v1/channels/{channel_id}/messages/{message_id}."""

    content: str
    embeds: List[EmbedPayload]
    allowed_mentions: AllowedMentionsPayload
    flags: int
    attachments: List[JSONDict]


class CreateApplicationPayload(TypedDict, total=False):
    """بدنهٔ POST /v1/oauth2/applications (نیازمند سشن کاربر، نه توکن بات)."""

    name: str
    bot_public: bool
    bot_require_code_grant: bool
    redirect_uris: List[str]


class GatewayDispatch(TypedDict, total=False):
    """قالب هر پیام Dispatch روی گیت‌وی."""

    op: int
    t: Optional[str]
    s: Optional[int]
    d: Any
