# -*- coding: utf-8 -*-
"""لایهٔ REST کتابخانهٔ panir.py — همهٔ مسیرهای API که یک ربات لازم دارد.

هر متد این کلاس یک مسیر API را پوشش می‌دهد؛ نرخ ارسال، تلاش مجدد روی 429 و
نگاشت خطاها همه به‌صورت خودکار مدیریت می‌شوند. برای مسیرهایی که در این کلاس
نیست، از :meth:`HTTPClient.request` استفاده کن.
"""
from __future__ import annotations

import asyncio
import json as _json
from typing import Any, Dict, List, Optional, Sequence, Tuple

import aiohttp

from .errors import Forbidden, HTTPException, NotFound, RateLimited, Unauthorized
from .ratelimit import RateLimiter, route_key
from .types import JSONDict

__all__ = ("HTTPClient",)

API_BASE = "https://app.panir.lol/api"


class HTTPClient:
    """کلاینت HTTP پایه — مدیریت session، Rate Limit و خطاها.

    Parameters
    ----------
    token:
        توکن بات (بدون پیشوند ``Bot`` — پیشوند اینجا خودکار اضافه می‌شود).
    max_retries:
        حداکثر تلاش مجدد روی پاسخ 429 قبل از رد شدن (raise :class:`RateLimited`).
    """

    def __init__(self, token: str, *, max_retries: int = 5, user_agent: Optional[str] = None) -> None:
        self.token = token
        self.max_retries = max_retries
        self._session: Optional[aiohttp.ClientSession] = None
        self._rate = RateLimiter()
        self._closed = False
        from . import __version__
        self.user_agent = user_agent or f"panir.py/{__version__} (Python; https://app.panir.lol)"

    # ------------------------------------------------------------- session
    async def _ensure_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=60),
                headers={"User-Agent": self.user_agent},
            )
        return self._session

    async def close(self) -> None:
        """بستن session HTTP."""
        self._closed = True
        if self._session is not None and not self._session.closed:
            await self._session.close()

    # ------------------------------------------------------------- هسته
    async def request(
        self,
        method: str,
        path: str,
        *,
        payload: Optional[JSONDict] = None,
        params: Optional[Dict[str, Any]] = None,
        files: Optional[List[Tuple[str, bytes]]] = None,
        auth_scheme: str = "Bot",
    ) -> Any:
        """انجام یک درخواست خام به API — مناسب برای مسیرهایی که متد اختصاصی ندارند.

        Parameters
        ----------
        auth_scheme:
            ``"Bot"`` (پیش‌فرض)، ``"Bearer"``، ``"Admin"`` یا ``"None"``
            (هدر فقط خود توکن).
        """
        if self._closed:
            raise RuntimeError("HTTP client closed")
        url = API_BASE.rstrip("/") + path
        key = route_key(method, path)

        last_error: Optional[Exception] = None
        for attempt in range(max(self.max_retries, 1)):
            await self._rate.acquire(key)
            session = await self._ensure_session()

            headers: Dict[str, str] = {}
            if auth_scheme == "None":
                headers["Authorization"] = self.token
            elif auth_scheme:
                headers["Authorization"] = f"{auth_scheme} {self.token}"

            data: Optional[aiohttp.FormData] = None
            body: Optional[JSONDict] = payload
            if files:
                form = aiohttp.FormData()
                form.add_field("payload_json", _json.dumps(payload or {}), content_type="application/json")
                for i, (filename, content) in enumerate(files):
                    form.add_field(f"files[{i}]", content, filename=filename, content_type="application/octet-stream")
                data = form
                body = None

            try:
                async with session.request(method, url, json=body, data=data, params=params, headers=headers) as resp:
                    self._rate.update(key, resp.headers)
                    parsed: Any = None
                    if resp.content_type and "json" in resp.content_type:
                        parsed = await resp.json()

                    if resp.status == 429:
                        error_body: JSONDict = parsed or {}
                        retry_after = float(error_body.get("retry_after") or resp.headers.get("Retry-After") or 1.0)
                        is_global = bool(error_body.get("global")) or resp.headers.get("X-RateLimit-Global") == "true"
                        self._rate.hit_limit(key, retry_after, is_global)
                        last_error = RateLimited(retry_after, is_global)
                        if attempt == self.max_retries - 1:
                            raise last_error
                        await asyncio.sleep(retry_after)
                        continue

                    if resp.status >= 400:
                        error_body = parsed or {}
                        cls = {401: Unauthorized, 403: Forbidden, 404: NotFound}.get(resp.status, HTTPException)
                        raise cls(
                            resp.status,
                            error_body.get("code"),
                            error_body.get("message"),
                            error_body.get("errors"),
                        )
                    return parsed
            except RateLimited:
                raise
            except (HTTPException, aiohttp.ClientConnectionError, asyncio.TimeoutError):
                raise

        if last_error is not None:
            raise last_error
        raise RuntimeError("unreachable")

    # ------------------------------------------------------------- users
    async def get_me(self) -> JSONDict:
        """GET /v1/users/@me — اکانت خود بات."""
        return await self.request("GET", "/v1/users/@me")

    async def get_user(self, user_id: int) -> JSONDict:
        """GET /v1/users/{user_id} — اطلاعات یک کاربر."""
        return await self.request("GET", f"/v1/users/{user_id}")

    async def edit_bot(self, application_id: int, *, username: Optional[str] = None, bio: Optional[str] = None, avatar: Optional[str] = None, auth_scheme: str = "Bot") -> JSONDict:
        """PATCH /v1/oauth2/applications/{application_id}/bot — پروفایل ربات.

        ``avatar`` باید data URI باشد مثل ``data:image/png;base64,...``.
        تغییر نام (بیش از تغییر بزرگی حروف) discriminator جدید می‌دهد و سقفش ۵ بار در ۳ ساعت است.

        .. note::
            نمونه‌ها این مسیر را معمولاً فقط برای **سشن کاربر** (مالک اپلیکیشن)
            باز می‌گذارند و توکن بات با ``403 ACCESS_DENIED`` رد می‌شود؛
            در آن صورت با یک ``HTTPClient(token=USER_SESSION_TOKEN)`` و
            ``auth_scheme="None"`` یا ``"Bearer"`` صدا بزن.
        """
        body: JSONDict = {}
        if username is not None:
            body["username"] = username
        if bio is not None:
            body["bio"] = bio
        if avatar is not None:
            body["avatar"] = avatar
        return await self.request("PATCH", f"/v1/oauth2/applications/{application_id}/bot", payload=body, auth_scheme=auth_scheme)

    # ------------------------------------------------------------- guilds
    async def get_guilds(self) -> List[JSONDict]:
        """GET /v1/users/@me/guilds — سرورهایی که ربات در آن‌ها عضو است."""
        result = await self.request("GET", "/v1/users/@me/guilds")
        return list(result or [])

    async def get_guild(self, guild_id: int) -> JSONDict:
        """GET /v1/guilds/{guild_id} — جزئیات سرور با کانال‌ها، رول‌ها، ایموجی‌ها و استیکرها."""
        return await self.request("GET", f"/v1/guilds/{guild_id}")

    async def leave_guild(self, guild_id: int) -> None:
        """DELETE /v1/users/@me/guilds/{guild_id} — خروج ربات از سرور."""
        await self.request("DELETE", f"/v1/users/@me/guilds/{guild_id}")

    # ------------------------------------------------------------- emojis / stickers
    async def get_guild_emojis(self, guild_id: int) -> List[JSONDict]:
        """GET /v1/guilds/{guild_id}/emojis."""
        result = await self.request("GET", f"/v1/guilds/{guild_id}/emojis")
        return list(result or [])

    async def get_guild_emoji(self, guild_id: int, emoji_id: int) -> JSONDict:
        """GET /v1/guilds/{guild_id}/emojis/{emoji_id}."""
        return await self.request("GET", f"/v1/guilds/{guild_id}/emojis/{emoji_id}")

    async def create_guild_emoji(self, guild_id: int, name: str, image: str) -> JSONDict:
        """POST /v1/guilds/{guild_id}/emojis — ساخت ایموجی (نیازمند دسترسی مدیریت).

        ``image`` باید data URI باشد: ``data:image/png;base64,...``
        """
        return await self.request("POST", f"/v1/guilds/{guild_id}/emojis", payload={"name": name, "image": image})

    async def delete_guild_emoji(self, guild_id: int, emoji_id: int) -> None:
        """DELETE /v1/guilds/{guild_id}/emojis/{emoji_id}."""
        await self.request("DELETE", f"/v1/guilds/{guild_id}/emojis/{emoji_id}")

    async def get_guild_stickers(self, guild_id: int) -> List[JSONDict]:
        """GET /v1/guilds/{guild_id}/stickers."""
        result = await self.request("GET", f"/v1/guilds/{guild_id}/stickers")
        return list(result or [])

    async def get_guild_sticker(self, guild_id: int, sticker_id: int) -> JSONDict:
        """GET /v1/guilds/{guild_id}/stickers/{sticker_id}."""
        return await self.request("GET", f"/v1/guilds/{guild_id}/stickers/{sticker_id}")

    async def create_guild_sticker(self, guild_id: int, name: str, image: str, *, description: str = "", tags: Optional[Sequence[str]] = None) -> JSONDict:
        """POST /v1/guilds/{guild_id}/stickers — ساخت استیکر.

        ``image`` باید data URI باشد: ``data:image/png;base64,...``
        ``tags`` فهرست برچسب‌های اختیاری است (در پاسخ به‌شکل آرایه برمی‌گردد).
        """
        return await self.request(
            "POST",
            f"/v1/guilds/{guild_id}/stickers",
            payload={"name": name, "image": image, "description": description, "tags": list(tags or [])},
        )

    async def delete_guild_sticker(self, guild_id: int, sticker_id: int) -> None:
        """DELETE /v1/guilds/{guild_id}/stickers/{sticker_id}."""
        await self.request("DELETE", f"/v1/guilds/{guild_id}/stickers/{sticker_id}")

    # ------------------------------------------------------------- channels / DM
    async def get_channel(self, channel_id: int) -> JSONDict:
        """GET /v1/channels/{channel_id}."""
        return await self.request("GET", f"/v1/channels/{channel_id}")

    async def create_dm(self, recipient_id: int) -> JSONDict:
        """POST /v1/users/@me/channels — ساخت (یا بازیابی) کانال DM با یک کاربر."""
        return await self.request("POST", "/v1/users/@me/channels", payload={"recipient_id": str(recipient_id)})

    # ------------------------------------------------------------- messages
    async def get_messages(self, channel_id: int, params: Optional[Dict[str, Any]] = None) -> List[JSONDict]:
        """GET /v1/channels/{channel_id}/messages — تاریخچه با limit/before/after."""
        result = await self.request("GET", f"/v1/channels/{channel_id}/messages", params=params)
        return list(result or [])

    async def get_message(self, channel_id: int, message_id: int) -> JSONDict:
        """GET /v1/channels/{channel_id}/messages/{message_id}."""
        return await self.request("GET", f"/v1/channels/{channel_id}/messages/{message_id}")

    async def send_message(
        self,
        channel_id: int,
        payload: JSONDict,
        *,
        files: Optional[List[Tuple[str, bytes]]] = None,
    ) -> JSONDict:
        """POST /v1/channels/{channel_id}/messages — ارسال پیام (JSON یا multipart)."""
        return await self.request("POST", f"/v1/channels/{channel_id}/messages", payload=payload, files=files)

    async def edit_message(self, channel_id: int, message_id: int, payload: JSONDict) -> JSONDict:
        """PATCH /v1/channels/{channel_id}/messages/{message_id}."""
        return await self.request("PATCH", f"/v1/channels/{channel_id}/messages/{message_id}", payload=payload)

    async def delete_message(self, channel_id: int, message_id: int) -> None:
        """DELETE /v1/channels/{channel_id}/messages/{message_id}."""
        await self.request("DELETE", f"/v1/channels/{channel_id}/messages/{message_id}")

    async def bulk_delete_messages(self, channel_id: int, message_ids: Sequence[int]) -> None:
        """POST /v1/channels/{channel_id}/messages/bulk-delete — حذف گروهی ۲ تا ۱۰۰ پیام."""
        await self.request(
            "POST",
            f"/v1/channels/{channel_id}/messages/bulk-delete",
            payload={"messages": [str(m) for m in message_ids]},
        )

    # ------------------------------------------------------------- pins
    async def pin_message(self, channel_id: int, message_id: int) -> None:
        """PUT /v1/channels/{channel_id}/pins/{message_id} — سنجاق پیام."""
        await self.request("PUT", f"/v1/channels/{channel_id}/pins/{message_id}")

    async def unpin_message(self, channel_id: int, message_id: int) -> None:
        """DELETE /v1/channels/{channel_id}/pins/{message_id}."""
        await self.request("DELETE", f"/v1/channels/{channel_id}/pins/{message_id}")

    async def get_pins(self, channel_id: int) -> List[JSONDict]:
        """GET /v1/channels/{channel_id}/messages/pins — پیام‌های سنجاق‌شدهٔ کانال.

        پاسخ سرور قالب ``{"items": [{"message": {...}}]}`` دارد؛ این متد
        همان دیکشنری خام سرور را برمی‌گرداند (برای گرفتن شیء :class:`Message`
        از ``Channel`` یا ``Message`` روی هر ``item["message"]`` استفاده کن).
        """
        result = await self.request("GET", f"/v1/channels/{channel_id}/messages/pins")
        if isinstance(result, dict):
            return list(result.get("items") or [])
        return list(result or [])

    # ------------------------------------------------------------- reactions
    async def add_reaction(self, channel_id: int, message_id: int, emoji: str) -> None:
        """PUT /v1/channels/{channel_id}/messages/{message_id}/reactions/{emoji}/@me."""
        path = f"/v1/channels/{channel_id}/messages/{message_id}/reactions/{emoji}/@me"
        await self.request("PUT", path)

    async def remove_own_reaction(self, channel_id: int, message_id: int, emoji: str) -> None:
        """DELETE /v1/channels/{channel_id}/messages/{message_id}/reactions/{emoji}/@me."""
        path = f"/v1/channels/{channel_id}/messages/{message_id}/reactions/{emoji}/@me"
        await self.request("DELETE", path)

    async def remove_user_reaction(self, channel_id: int, message_id: int, emoji: str, user_id: int) -> None:
        """DELETE /v1/channels/{channel_id}/messages/{message_id}/reactions/{emoji}/{user_id}."""
        path = f"/v1/channels/{channel_id}/messages/{message_id}/reactions/{emoji}/{user_id}"
        await self.request("DELETE", path)

    async def get_reaction_users(self, channel_id: int, message_id: int, emoji: str, params: Optional[Dict[str, Any]] = None) -> List[JSONDict]:
        """GET /v1/channels/{channel_id}/messages/{message_id}/reactions/{emoji} — کاربرانِ یک واکنش."""
        path = f"/v1/channels/{channel_id}/messages/{message_id}/reactions/{emoji}"
        result = await self.request("GET", path, params=params)
        return list(result or [])

    async def clear_reactions(self, channel_id: int, message_id: int) -> None:
        """DELETE /v1/channels/{channel_id}/messages/{message_id}/reactions — پاک کردن همهٔ واکنش‌ها."""
        path = f"/v1/channels/{channel_id}/messages/{message_id}/reactions"
        await self.request("DELETE", path)

    # ------------------------------------------------------------- typing
    async def trigger_typing(self, channel_id: int) -> None:
        """POST /v1/channels/{channel_id}/typing."""
        await self.request("POST", f"/v1/channels/{channel_id}/typing")
