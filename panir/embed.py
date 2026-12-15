# -*- coding: utf-8 -*-
"""ساخت امبدها، رنگ‌ها و کنترل منشن‌ها.

Usage::

    embed = panir.Embed(
        title="نسخهٔ جدید",
        description="خلاصهٔ تغییرات…",
        colour=panir.Colour.panir(),
    )
    embed.add_field(name="حجم", value="42 MB", inline=True)
    await channel.send(embed=embed)
"""
from __future__ import annotations

import datetime as dt
import random
from typing import Any, List, Optional

from .types import EmbedFieldPayload, EmbedPayload, JSONDict

__all__ = ("Colour", "Color", "Embed", "AllowedMentions")

_EMBED_LIMITS = {
    "title": 256,
    "description": 4096,
    "fields": 25,
    "field.name": 256,
    "field.value": 1024,
    "author.name": 256,
    "footer.text": 2048,
    "url": 2048,
}


class Colour(int):
    """رنگ امبد به‌شکل عدد صحیح RGB.

    Usage::

        colour=panir.Colour(0xF5C344)
        colour=panir.Colour.from_hex("#22c55e")
    """

    @classmethod
    def from_hex(cls, value: str) -> "Colour":
        """ساخت رنگ از رشتهٔ hex مثل ``"#f5c344"``."""
        return cls(int(value.lstrip("#"), 16))

    @classmethod
    def random(cls) -> "Colour":
        """یک رنگ تصادفی."""
        return cls(random.randint(0, 0xFFFFFF))

    @classmethod
    def panir(cls) -> "Colour":
        """رنگ برند پنیر (طلایی پنیری ``#ca8a04``)."""
        return cls(0xCA8A04)

    @classmethod
    def green(cls) -> "Colour":
        return cls(0x22C55E)

    @classmethod
    def red(cls) -> "Colour":
        return cls(0xEF4444)

    @classmethod
    def blue(cls) -> "Colour":
        return cls(0x3B82F6)

    @classmethod
    def yellow(cls) -> "Colour":
        return cls(0xF5C344)

    @classmethod
    def orange(cls) -> "Colour":
        return cls(0xF97316)

    @classmethod
    def gold(cls) -> "Colour":
        return cls(0xF5C344)


#: نام دیگر برای سازگاری با املای آمریکایی
Color = Colour


class Embed:
    """سازندهٔ امبد rich برای پیام‌ها.

    Parameters
    ----------
    title:
        عنوان امبد — حداکثر ۲۵۶ کاراکتر.
    description:
        متن امبد — حداکثر ۴۰۹۶ کاراکتر.
    colour / color:
        رنگ نوار کناری امبد (:class:`Colour` یا ``int``).
    url:
        لینک عنوان.
    timestamp:
        زمان‌نمایش پایین امبد (``datetime``).
    fields:
        فیلدهای اولیه به‌شکل تاپل ``(name, value, inline)`` یا دیکشنری.
    """

    __slots__ = ("title", "description", "url", "color", "timestamp", "_fields", "author", "footer", "image", "thumbnail")

    def __init__(
        self,
        *,
        title: Optional[str] = None,
        description: Optional[str] = None,
        url: Optional[str] = None,
        colour: Optional[int] = None,
        color: Optional[int] = None,
        timestamp: Optional[dt.datetime] = None,
        fields: Optional[List[Any]] = None,
    ) -> None:
        self.title: Optional[str] = title
        self.description: Optional[str] = description
        self.url: Optional[str] = url
        self.color: Optional[int] = colour if colour is not None else color
        self.timestamp: Optional[dt.datetime] = timestamp
        self._fields: List[EmbedFieldPayload] = []
        self.author: Optional[JSONDict] = None
        self.footer: Optional[JSONDict] = None
        self.image: Optional[JSONDict] = None
        self.thumbnail: Optional[JSONDict] = None
        if fields:
            for field_ in fields:
                if isinstance(field_, dict):
                    self._fields.append(field_)
                else:
                    name, value, *rest = field_
                    self._fields.append({"name": name, "value": value, "inline": bool(rest[0]) if rest else True})

    # -------------------------------------------------------------- فیلدها
    def add_field(self, *, name: str, value: str, inline: bool = True) -> "Embed":
        """افزودن یک فیلد — حداکثر ۲۵ فیلد، نام تا ۲۵۶ و مقدار تا ۱۰۲۴ کاراکتر."""
        if len(self._fields) >= _EMBED_LIMITS["fields"]:
            raise ValueError("embeds can have at most 25 fields")
        self._fields.append({"name": name, "value": value, "inline": inline})
        return self

    def insert_field_at(self, index: int, *, name: str, value: str, inline: bool = True) -> "Embed":
        """درج یک فیلد در جای مشخص."""
        self._fields.insert(index, {"name": name, "value": value, "inline": inline})
        return self

    def remove_field(self, index: int) -> "Embed":
        """حذف فیلد در شاخص مشخص."""
        self._fields.pop(index)
        return self

    def clear_fields(self) -> "Embed":
        """حذف همهٔ فیلدها."""
        self._fields.clear()
        return self

    # -------------------------------------------------------------- بخش‌ها
    def set_author(self, *, name: str, url: Optional[str] = None, icon_url: Optional[str] = None) -> "Embed":
        """تعیین نویسندهٔ امبد (نام تا ۲۵۶ کاراکتر)."""
        self.author = {"name": name}
        if url:
            self.author["url"] = url
        if icon_url:
            self.author["icon_url"] = icon_url
        return self

    def set_footer(self, *, text: str, icon_url: Optional[str] = None) -> "Embed":
        """تعیین فوتر امبد (متن تا ۲۰۴۸ کاراکتر)."""
        self.footer = {"text": text}
        if icon_url:
            self.footer["icon_url"] = icon_url
        return self

    def set_image(self, url: str) -> "Embed":
        """تصویر بزرگ امبد."""
        self.image = {"url": url}
        return self

    def set_thumbnail(self, url: str) -> "Embed":
        """تصویر کوچک (thumbnail) امبد."""
        self.thumbnail = {"url": url}
        return self

    def set_timestamp(self, value: Optional[dt.datetime] = None) -> "Embed":
        """زمان پایین امبد — پیش‌فرض «الان»."""
        self.timestamp = value or dt.datetime.now(dt.timezone.utc)
        return self

    # -------------------------------------------------------------- خروجی
    def _check_limits(self) -> None:
        if self.title and len(self.title) > _EMBED_LIMITS["title"]:
            raise ValueError("embed title exceeds 256 characters")
        if self.description and len(self.description) > _EMBED_LIMITS["description"]:
            raise ValueError("embed description exceeds 4096 characters")

    def to_dict(self) -> EmbedPayload:
        """تبدیل امبد به دیکشنری قابل ارسال در API."""
        self._check_limits()
        data: EmbedPayload = {}
        if self.title is not None:
            data["title"] = self.title
        if self.description is not None:
            data["description"] = self.description
        if self.url is not None:
            data["url"] = self.url
        if self.color is not None:
            data["color"] = int(self.color)
        if self.timestamp is not None:
            data["timestamp"] = self.timestamp.isoformat().replace("+00:00", "Z")
        if self.author is not None:
            data["author"] = self.author
        if self.footer is not None:
            data["footer"] = self.footer
        if self.image is not None:
            data["image"] = self.image
        if self.thumbnail is not None:
            data["thumbnail"] = self.thumbnail
        if self._fields:
            data["fields"] = self._fields
        return data

    @classmethod
    def from_dict(cls, data: JSONDict) -> "Embed":
        """ساخت امبد از دیکشنری خام (مثلاً payload پیام دریافتی)."""
        embed = cls(
            title=data.get("title"),
            description=data.get("description"),
            url=data.get("url"),
            color=data.get("color"),
        )
        timestamp = data.get("timestamp")
        if timestamp:
            try:
                embed.timestamp = dt.datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
            except ValueError:
                pass
        if data.get("author"):
            embed.author = dict(data["author"])
        if data.get("footer"):
            embed.footer = dict(data["footer"])
        if data.get("image"):
            embed.image = dict(data["image"])
        if data.get("thumbnail"):
            embed.thumbnail = dict(data["thumbnail"])
        embed._fields = [dict(f) for f in data.get("fields") or []]
        return embed

    def __len__(self) -> int:
        total = len(self.title or "") + len(self.description or "")
        total += len(self.author.get("name", "")) if self.author else 0
        total += len(self.footer.get("text", "")) if self.footer else 0
        total += sum(len(f.get("name", "")) + len(f.get("value", "")) for f in self._fields)
        return total


class AllowedMentions:
    """کنترل اینکه کدام منشن‌ها در پیام نوتیفیکیشن بدهند.

    Usage::

        # فقط منشن کاربران پینگ بدهد، منشن رول‌ها خام بماند
        await channel.send("سلام", allowed_mentions=panir.AllowedMentions(users=True))

        # هیچ‌چیز پینگ ندهد
        await channel.send(msg, allowed_mentions=panir.AllowedMentions.none())
    """

    __slots__ = ("parse", "users", "roles", "replied_user")

    def __init__(
        self,
        *,
        everyone: bool = True,
        users: Union[bool, List[Any]] = True,
        roles: Union[bool, List[Any]] = True,
        replied_user: bool = True,
    ) -> None:
        self.parse: List[str] = []
        if everyone:
            self.parse.append("everyone")
        if isinstance(users, bool) and users:
            self.parse.append("users")
        if isinstance(roles, bool) and roles:
            self.parse.append("roles")
        self.users: Optional[List[str]] = None if isinstance(users, bool) else [str(u) for u in users]
        self.roles: Optional[List[str]] = None if isinstance(roles, bool) else [str(r) for r in roles]
        self.replied_user = replied_user

    @classmethod
    def none(cls) -> "AllowedMentions":
        """هیچ منشنی نوتیفیکیشن ندهد."""
        return cls(everyone=False, users=False, roles=False, replied_user=False)

    def to_dict(self) -> JSONDict:
        """تبدیل به دیکشنری قابل ارسال."""
        data: JSONDict = {"parse": self.parse, "replied_user": self.replied_user}
        if self.users is not None:
            data["users"] = self.users
        if self.roles is not None:
            data["roles"] = self.roles
        return data
