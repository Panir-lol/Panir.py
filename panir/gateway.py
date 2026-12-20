# -*- coding: utf-8 -*-
"""Gateway پنیر — اتصال WebSocket با Heartbeat، Identify، Resume و Reconnect خودکار.

چرخهٔ اتصال بر اساس مستندات رسمی:

* اتصال به ``wss://app.panir.lol/gateway/?v=1&encoding=json``
* دریافت **Hello** (op 10) با ``heartbeat_interval``
* ارسال **Heartbeat** (op 1) با آخرین شمارهٔ Dispatch
* ارسال **Identify** (op 2) با توکن بات (بدون پیشوند ``Bot``)
* دریافت **READY** و نگه‌داشتن ``session_id`` برای Resume
* در صورت قطعی: **Resume** (op 6) تا ۶۰ ثانیه؛ وگرنه Identify تازه
"""
from __future__ import annotations

import asyncio
import json
import platform
import random
from typing import Any, Callable, Dict, Optional, Set, Tuple, Union

import aiohttp

from .errors import GatewayError, LoginError
from .types import JSONDict

__all__ = ("Gateway",)

GATEWAY_URL = "wss://app.panir.lol/gateway/?v=1&encoding=json"

# آپ‌کدهای گیت‌وی
OP_DISPATCH = 0
OP_HEARTBEAT = 1
OP_IDENTIFY = 2
OP_RESUME = 6
OP_RECONNECT = 7
OP_REQUEST_MEMBERS = 8
OP_INVALID_SESSION = 9
OP_HELLO = 10
OP_HEARTBEAT_ACK = 11

# کدهای بسته‌شدن مهم
CLOSE_INVALID_TOKEN = 4004
CLOSE_PAYLOAD_TOO_LARGE = 4002
CLOSE_RATE_LIMITED = 4008
CLOSE_RECONNECT = 4000


class Gateway:
    """مدیریت اتصال گیت‌وی یک سشن بات.

    این کلاس به‌طور معمول مستقیم استفاده نمی‌شود؛
    :class:`panir.Client` خودش آن را می‌سازد و مدیریت می‌کند.
    """

    def __init__(
        self,
        token: str,
        dispatch: Callable[[str, JSONDict], None],
        *,
        ignored_events: Optional[Set[str]] = None,
        shard: Optional[Tuple[int, int]] = None,
        intents: Optional[int] = None,
    ) -> None:
        self.token = token
        self._dispatch_raw = dispatch
        self.ignored_events: Set[str] = set(ignored_events or ())
        self.shard = shard
        self.intents = intents
        self._session: Optional[aiohttp.ClientSession] = None
        self._ws: Optional[aiohttp.ClientWebSocketResponse] = None
        self.session_id: Optional[str] = None
        self.seq: Optional[int] = None
        self._ack: bool = True
        self._last_beat: Optional[float] = None
        self.latency: Optional[float] = None
        self._heartbeat_task: Optional[asyncio.Task] = None
        self._closed = False
        self._session_established = False
        self._close_code: Optional[int] = None
        self._last_error: Optional[Exception] = None

    # ------------------------------------------------------------- helpers
    async def _send(self, payload: JSONDict) -> None:
        ws = self._ws
        if ws is not None and not ws.closed:
            await ws.send_str(json.dumps(payload))

    async def _heartbeat(self, interval: float) -> None:
        loop = asyncio.get_running_loop()
        # اولین قلب‌زنی کمی زودتر از فاصلهٔ کامل، تا جا نمانیم
        await asyncio.sleep(interval * 0.5)
        while True:
            if not self._ack:
                # ACK قبلی نیامده — اتصال مرده است؛ برای Resume می‌بندیم
                self._close_code = CLOSE_RECONNECT
                await self._ws.close(code=CLOSE_RECONNECT, message=b"heartbeat timeout")
                return
            self._ack = False
            self._last_beat = loop.time()
            await self._send({"op": OP_HEARTBEAT, "d": self.seq})
            await asyncio.sleep(interval)

    def _identify_payload(self) -> JSONDict:
        d: JSONDict = {
            "token": self.token,
            "properties": {
                "os": platform.system() or "Linux",
                "browser": "panir.py",
                "device": "panir.py",
            },
        }
        if self.intents is not None:
            d["intents"] = self.intents
        if self.shard is not None:
            d["shard"] = [self.shard[0], self.shard[1]]
        if self.ignored_events:
            d["ignored_events"] = sorted(self.ignored_events)
        return {"op": OP_IDENTIFY, "d": d}

    def _resume_payload(self) -> JSONDict:
        return {
            "op": OP_RESUME,
            "d": {
                "token": self.token,
                "session_id": self.session_id,
                "seq": self.seq,
            },
        }

    # ------------------------------------------------------------- اتصال
    async def run(self) -> None:
        """حلقهٔ اتصال — reconnect و Resume خودکار؛ تا :meth:`close` ادامه دارد."""
        attempt = 0
        while not self._closed:
            if self._session is None or self._session.closed:
                self._session = aiohttp.ClientSession()
            self._close_code = None
            try:
                code = await self._connect_and_read()
            except LoginError:
                await self._cleanup()
                raise
            except GatewayError:
                await self._cleanup()
                raise
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
                self._close_code = None
                self._last_error: Optional[Exception] = exc
                code = None
            finally:
                if self._heartbeat_task is not None:
                    self._heartbeat_task.cancel()
                    self._heartbeat_task = None
                self._ws = None

            if self._closed:
                await self._cleanup()
                return

            if code == CLOSE_INVALID_TOKEN:
                await self._cleanup()
                raise LoginError("توکن بات نامعتبر است (gateway close 4004)")
            if code in (CLOSE_PAYLOAD_TOO_LARGE, CLOSE_RATE_LIMITED):
                await self._cleanup()
                raise GatewayError(f"gateway closed with fatal code {code}")

            if self._session_established:
                attempt = 0
            else:
                attempt += 1
            # اگر سشن داشتیم، ۶۰ ثانیه فرصت Resume هست؛ پس بلافاصله دوباره وصل شو
            delay = 0.0 if self._session_established else min(1.0 + attempt, 15.0) + random.random()
            if delay:
                await asyncio.sleep(delay)
            self._session_established = False

    async def _connect_and_read(self) -> Optional[int]:
        assert self._session is not None
        async with self._session.ws_connect(GATEWAY_URL, max_msg_size=0) as ws:
            self._ws = ws
            interval = await self._wait_hello(ws)
            self._heartbeat_task = asyncio.create_task(self._heartbeat(interval))

            if self.session_id and self.seq is not None:
                await self._send(self._resume_payload())
            else:
                await self._send(self._identify_payload())

            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    payload = json.loads(msg.data)
                    code = await self._handle_payload(ws, payload)
                    if code is not None:
                        return code
                elif msg.type == aiohttp.WSMsgType.CLOSE:
                    self._close_code = msg.data
                    return msg.data
                elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                    return ws.close_code
            return ws.close_code

    async def _wait_hello(self, ws: aiohttp.ClientWebSocketResponse) -> float:
        async for msg in ws:
            if msg.type != aiohttp.WSMsgType.TEXT:
                continue
            payload = json.loads(msg.data)
            if payload.get("op") == OP_HELLO:
                data = payload.get("d") or {}
                interval_ms = int(data.get("heartbeat_interval") or 41250)
                return interval_ms / 1000
        raise GatewayError("connection closed before HELLO")

    # ------------------------------------------------------------- پیام‌ها
    async def _handle_payload(self, ws: aiohttp.ClientWebSocketResponse, payload: JSONDict) -> Optional[int]:
        op = payload.get("op")
        if op == OP_DISPATCH:
            self.seq = payload.get("s")
            event = payload.get("t")
            data = payload.get("d") or {}
            if event == "READY":
                self.session_id = data.get("session_id")
                self._session_established = True
                self._ack = True
            elif event == "RESUMED":
                self._session_established = True
                self._ack = True
            if event and event not in self.ignored_events:
                self._dispatch_raw(event, data)
            return None
        if op == OP_HEARTBEAT:
            # سرور قلب‌زنی خواسته — فوراً جواب بده
            await self._send({"op": OP_HEARTBEAT, "d": self.seq})
            return None
        if op == OP_HEARTBEAT_ACK:
            self._ack = True
            if self._last_beat is not None:
                self.latency = asyncio.get_running_loop().time() - self._last_beat
            return None
        if op == OP_RECONNECT:
            await ws.close(code=CLOSE_RECONNECT, message=b"server requested reconnect")
            self._close_code = CLOSE_RECONNECT
            return CLOSE_RECONNECT
        if op == OP_INVALID_SESSION:
            # پنیر همیشه d=false می‌فرستد: روی همین سوکت دوباره Identify کن
            self.session_id = None
            self.seq = None
            await self._send(self._identify_payload())
            return None
        return None

    # ------------------------------------------------------------- بستن
    async def close(self) -> None:
        """بستن تمیز اتصال گیت‌وی (کد 1000 — بدون Resume)."""
        self._closed = True
        ws = self._ws
        if ws is not None and not ws.closed:
            await ws.close(code=1000, message=b"client shutdown")
        await self._cleanup()

    async def _cleanup(self) -> None:
        if self._heartbeat_task is not None:
            self._heartbeat_task.cancel()
            self._heartbeat_task = None
        if self._session is not None and not self._session.closed:
            await self._session.close()

