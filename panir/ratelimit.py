# -*- coding: utf-8 -*-
"""مدیریت Rate Limit سمت کلاینت — صف‌بندی بر اساس باکت و احترام به 429.

این ماژول هدرهای ``X-RateLimit-*`` را می‌خواند، درخواست‌های هم‌باکت را صف
می‌کند و هنگام پاسخ 429 دقیقاً به‌اندازهٔ ``retry_after`` صبر می‌کند.
"""
from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from typing import Dict, Optional

__all__ = ("RateLimiter",)

_MAJOR_PARAMS = ("channels", "guilds", "webhooks")
_SNOWFLAKE_RE = re.compile(r"^[0-9]{5,25}$")


def route_key(method: str, path: str) -> str:
    """کلید مسیر را می‌سازد: متد + مسیر با شناسه‌های جزئی عمومی‌شده.

    شناسه‌های اصلی (major) مثل ``channel_id`` اول، در کلید باقی می‌مانند تا
    باکت‌های کانال‌های مختلف با هم قاطی نشوند.
    """
    parts = path.strip("/").split("/")
    out = []
    i = 0
    while i < len(parts):
        part = parts[i]
        if part in _MAJOR_PARAMS and i + 1 < len(parts):
            out.append(part)
            out.append(parts[i + 1])
            i += 2
        elif _SNOWFLAKE_RE.match(part):
            out.append("{id}")
            i += 1
        else:
            out.append(part)
            i += 1
    return f"{method.upper()}:{'/'.join(out)}"


@dataclass
class _Bucket:
    """وضعیت یک باکت محدودیت نرخ."""

    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    remaining: Optional[int] = None
    reset_at: float = 0.0  # بر اساس loop.time() (مونوتونیک)


class RateLimiter:
    """صف‌بندی درخواست‌ها بر اساس باکت، با پشتیبانی از محدودیت سراسری."""

    def __init__(self) -> None:
        self._buckets: Dict[str, _Bucket] = {}
        self._route_to_bucket: Dict[str, str] = {}
        self._global_reset_at: float = 0.0
        self._global_lock: asyncio.Lock = asyncio.Lock()

    def _bucket_for(self, key: str) -> _Bucket:
        bucket_name = self._route_to_bucket.get(key, key)
        bucket = self._buckets.get(bucket_name)
        if bucket is None:
            bucket = _Bucket()
            self._buckets[bucket_name] = bucket
        return bucket

    async def acquire(self, key: str) -> None:
        """قبل از ارسال درخواست صبر می‌کند تا سهمیهٔ باکت اجازه بدهد."""
        while True:
            now = asyncio.get_running_loop().time()
            if now < self._global_reset_at:
                await asyncio.sleep(self._global_reset_at - now)
                continue
            bucket = self._bucket_for(key)
            async with bucket.lock:
                now = asyncio.get_running_loop().time()
                if bucket.remaining is not None and bucket.remaining <= 0 and now < bucket.reset_at:
                    await asyncio.sleep(bucket.reset_at - now)
                    continue
                if bucket.remaining is not None and bucket.remaining > 0:
                    bucket.remaining -= 1
                return

    def update(self, key: str, headers) -> None:
        """بعد از هر پاسخ، وضعیت باکت را با هدرهای Rate Limit به‌روز می‌کند."""
        bucket_name = headers.get("X-RateLimit-Bucket")
        if bucket_name and self._route_to_bucket.get(key) != bucket_name:
            old = self._buckets.get(key)
            self._route_to_bucket[key] = bucket_name
            if old is not None and bucket_name not in self._buckets:
                self._buckets[bucket_name] = old
            self._buckets.pop(key, None)

        bucket = self._bucket_for(key)
        remaining = headers.get("X-RateLimit-Remaining")
        if remaining is not None:
            try:
                bucket.remaining = int(float(remaining))
            except ValueError:
                pass
        reset_after = headers.get("X-RateLimit-Reset-After")
        if reset_after is not None:
            try:
                bucket.reset_at = asyncio.get_running_loop().time() + max(float(reset_after), 0.0)
            except ValueError:
                pass

    def hit_limit(self, key: str, retry_after: float, is_global: bool) -> None:
        """بعد از پاسخ 429، زمان بازنشانی را ثبت می‌کند.

        Parameters
        ----------
        key:
            کلید مسیر درخواست.
        retry_after:
            مدت انتظار (ثانیه) از بدنهٔ پاسخ 429.
        is_global:
            آیا محدودیت سراسری است؟
        """
        now = asyncio.get_running_loop().time()
        if is_global:
            self._global_reset_at = max(self._global_reset_at, now + retry_after)
        bucket = self._bucket_for(key)
        bucket.remaining = 0
        bucket.reset_at = max(bucket.reset_at, now + retry_after)

    async def wait_global(self) -> None:
        """اگر محدودیت سراسری فعال است، تا پایان آن صبر می‌کند."""
        async with self._global_lock:
            now = asyncio.get_running_loop().time()
            if now < self._global_reset_at:
                await asyncio.sleep(self._global_reset_at - now)
