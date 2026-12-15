# -*- coding: utf-8 -*-
"""خطاها و استثناهای کتابخانهٔ panir.py.

همهٔ خطاهای کتابخانه از :class:`PanirError` ارث می‌برند؛ خطاهای HTTP از
:class:`HTTPException` و کد HTTP را همراه خود دارند.
"""
from __future__ import annotations

from typing import Any, Optional

__all__ = (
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
)


class PanirError(Exception):
    """پایهٔ تمام خطاهای کتابخانهٔ panir."""


class ClientException(PanirError):
    """خطای سمت کلاینت — معمولاً قبل یا بعد از یک درخواست HTTP."""


class LoginError(ClientException):
    """توکن بات نامعتبر یا باطل‌شده است.

    این خطا وقتی رخ می‌دهد که REST با ``401 UNAUTHORIZED`` جواب بدهد یا
    گیت‌وی اتصال را با کد ``4004`` ببندد.
    """


class GatewayError(PanirError):
    """خطای دائمی روی گیت‌وی که با reconnect قابل حل نیست (مثل کد 4002 یا 4008)."""


class ConnectionClosed(ClientException):
    """اتصال گیت‌وی بسته شده است.

    Attributes
    ----------
    code:
        کد بسته‌شدن WebSocket (مثلاً ``4000`` برای reconnect).
    """

    def __init__(self, code: int, reason: str = "") -> None:
        self.code = code
        self.reason = reason
        super().__init__(f"Gateway closed with code {code}" + (f" ({reason})" if reason else ""))


class InvalidData(ClientException):
    """دادهٔ دریافتی از سرور شکل مورد انتظار را ندارد."""


class HTTPException(PanirError):
    """خطای یک درخواست HTTP به API پنیر.

    Attributes
    ----------
    status:
        کد وضعیت HTTP پاسخ (مثلاً ``403``).
    code:
        کد خطای رشته‌ای داخل بدنهٔ پاسخ، مثل ``ACCESS_DENIED`` یا ``RATE_LIMITED``.
    message:
        متن خطای برگردانده‌شده از سرور.
    errors:
        ساختار اختیاری جزئیات خطا در صورت وجود.
    """

    def __init__(
        self,
        status: int,
        code: Optional[str] = None,
        message: Optional[str] = None,
        errors: Any = None,
    ) -> None:
        self.status = status
        self.code = code
        self.message = message or ""
        self.errors = errors
        parts = [str(status)]
        if code:
            parts.append(code)
        if message:
            parts.append(message)
        super().__init__(" ".join(parts))


class Unauthorized(HTTPException):
    """HTTP 401 — هدر Authorization غایب، بدفرمت یا توکن باطل‌شده است."""


class Forbidden(HTTPException):
    """HTTP 403 — هویت معتبر است ولی این عملیات مجاز نیست (دسترسی ناکافی)."""


class NotFound(HTTPException):
    """HTTP 404 — شناسهٔ موردنظر وجود ندارد."""


class RateLimited(PanirError):
    """پاسخ 429 دریافت شد و پس از رسیدن به سقف تلاش‌های مجدد، درخواست رد شد.

    به‌طور عادی کتابخانه خودش ``retry_after`` را رعایت می‌کند و این خطا را
    نمی‌بینی؛ فقط وقتی raised می‌شود که تعداد تلاش‌های مجدد تمام شود.

    Attributes
    ----------
    retry_after:
        مدت انتظار (ثانیه) که سرور خواسته بود.
    is_global:
        ``True`` یعنی محدودیت سراسری روی کل توکن فعال شده است.
    """

    def __init__(self, retry_after: float, is_global: bool = False) -> None:
        self.retry_after = retry_after
        self.is_global = is_global
        scope = "global" if is_global else "bucket"
        super().__init__(f"Rate limited ({scope}); retry after {retry_after}s")
