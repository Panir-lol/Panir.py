# -*- coding: utf-8 -*-
"""ابزارهای کمکی کتابخانهٔ panir.py: زمان، اسنوفلک، جست‌وجو و رزولو اموجی."""
from __future__ import annotations

import datetime as dt
import re
from typing import Any, Callable, Iterable, Optional, Tuple, Union

__all__ = (
    "PANIR_EPOCH",
    "parse_time",
    "snowflake_time",
    "resolve_emoji",
    "find",
    "get",
)

#: مبنا (epoch) محاسبهٔ زمان از شناسه‌های اسنوفلک، بر حسب میلی‌ثانیه.
#: شناسه‌ها به‌شکل ``(id >> 22) + PANIR_EPOCH`` زمان ساخت را نگه می‌دارند.
PANIR_EPOCH = 1420070400000

_SNOWFLAKE_RE = re.compile(r"^[0-9]{5,25}$")
_EMOJI_TAG_RE = re.compile(r"^<?(a?:)?([A-Za-z0-9_~]+):([0-9]{5,25})>?$")


def parse_time(value: Optional[str]) -> Optional[dt.datetime]:
    """رشتهٔ ISO 8601 سرور را به :class:`datetime.datetime` آگاه (UTC) تبدیل می‌کند."""
    if not value:
        return None
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def snowflake_time(snowflake: Union[int, str]) -> dt.datetime:
    """زمان ساخت یک شناسهٔ اسنوفلک را برمی‌گرداند.

    Parameters
    ----------
    snowflake:
        شناسهٔ عددی (پیام، کاربر، کانال و …).
    """
    return dt.datetime.fromtimestamp(((int(snowflake) >> 22) + PANIR_EPOCH) / 1000, tz=dt.timezone.utc)


def _as_snowflake(value: Any) -> Optional[int]:
    """مقدار ورودی را در صورت ممکن به ``int`` شناسه تبدیل می‌کند."""
    if value is None:
        return None
    if isinstance(value, int):
        return value
    text = str(value)
    if _SNOWFLAKE_RE.match(text):
        return int(text)
    return None


def resolve_emoji(emoji: Any) -> str:
    """هر ورودی اموجی را به رشتهٔ قابل استفاده در مسیر Reactions تبدیل می‌کند.

    ورودی می‌تواند این‌ها باشد:

    * کاراکتر یونیکد: ``"👍"``
    * رشتهٔ ``name:id`` یا تگ کامل ``"<:name:id>"`` / ``"<a:name:id>"``
    * شیء :class:`panir.Emoji`
    """
    from .models import Emoji  # وارد کردن داخلی برای جلوگیری از چرخهٔ import

    if isinstance(emoji, Emoji):
        return emoji.api_format()
    text = str(emoji)
    match = _EMOJI_TAG_RE.match(text)
    if match:
        return f"{match.group(2)}:{match.group(3)}"
    return text


def find(predicate: Callable[[Any], bool], iterable: Iterable[Any]) -> Optional[Any]:
    """اولین عنصری که شرط را پاس کند را برمی‌گرداند و اگر نبود ``None``.

    Usage::

        channel = panir.find(lambda c: c.name == "general", bot.get_all_channels())
    """
    for item in iterable:
        if predicate(item):
            return item
    return None


def get(iterable: Iterable[Any], **attributes: Any) -> Optional[Any]:
    """اولین عنصری که همهٔ صفات مشخص‌شده را داشته باشد برمی‌گرداند.

    Usage::

        member = panir.get(guild.members, username="Test")
    """
    if not attributes:
        return next(iter(iterable), None)

    def predicate(item: Any) -> bool:
        for name, expected in attributes.items():
            value = getattr(item, name, None)
            if callable(value):
                value = value()
            if value != expected:
                return False
        return True

    return find(predicate, iterable)
