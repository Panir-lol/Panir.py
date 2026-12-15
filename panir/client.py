# -*- coding: utf-8 -*-
""":class:`panir.Client` — نقطهٔ شروع هر ربات پنیر.

Usage::

    import panir

    bot = panir.Client(token="...")

    @bot.event
    async def on_ready():
        print("Logged in as", bot.user)

    @bot.event
    async def on_message(message):
        if message.content == "!ping":
            await message.reply("Pong!")

    bot.run()
"""
from __future__ import annotations

import asyncio
import inspect
import traceback
from typing import Any, Callable, Coroutine, Dict, List, Optional, Sequence, Tuple, Union

from .errors import HTTPException, LoginError
from .gateway import Gateway
from .http import HTTPClient
from .intents import Intents
from .models import Channel, Guild, Message, Object, State, User
from .types import JSONDict

__all__ = ("Client", "Context", "Command", "CommandError", "BadArgument")


class CommandError(Exception):
    """خطای عمودی فرمان‌ها — به ``on_command_error`` dispatch می‌شود."""


class BadArgument(CommandError):
    """آرگومان فرمان قابل تبدیل به تایپ اعلام‌شده نبود."""


class Command:
    """یک فرمان ثبت‌شده روی کلاینت.

    Usage::

        @bot.command(name="ping")
        async def ping(ctx: panir.Context, latency: int = 0):
            await ctx.reply("Pong!")
    """

    def __init__(self, callback: Callable[..., Coroutine[Any, Any, Any]], *, name: Optional[str] = None, aliases: Optional[Sequence[str]] = None) -> None:
        self.callback = callback
        self.name: str = name or callback.__name__
        self.aliases: List[str] = list(aliases or [])
        self._params: List[inspect.Parameter] = [
            p for p in inspect.signature(callback).parameters.values()
        ][1:]  # پارامتر اول ctx است

    async def invoke(self, ctx: "Context", args: List[str]) -> None:
        """فراخوانی فرمان با تبدیل سادهٔ آرگومان‌ها بر اساس annotation.

        چون با ``from __future__ import annotations`` ممکن است annotation ها
        رشته باشند، هر دو حالت (نوع واقعی و نام رشته‌ای) پشتیبانی می‌شوند.
        """
        string_types = {"int": int, "float": float, "str": str}
        converted: List[Any] = []
        for i, arg in enumerate(args):
            annotation: Any = inspect.Parameter.empty
            if i < len(self._params):
                annotation = self._params[i].annotation
            if isinstance(annotation, str):
                annotation = string_types.get(annotation, annotation)
            if annotation is int:
                try:
                    converted.append(int(arg))
                except ValueError:
                    raise BadArgument(f"argument {i + 1} must be an integer, got {arg!r}")
            elif annotation is float:
                try:
                    converted.append(float(arg))
                except ValueError:
                    raise BadArgument(f"argument {i + 1} must be a float, got {arg!r}")
            else:
                converted.append(arg)
        return await self.callback(ctx, *converted)


class Context:
    """زمینهٔ اجرای فرمان — پیام، کانال، نویسنده و ابزارهای ارسال.

    Attributes
    ----------
    bot:
        کلاینت صاحب فرمان.
    message:
        پیامی که فرمان را صدا زده.
    prefix:
        پیشوندی که استفاده شده.
    invoked_with:
        نام فرمانی که کاربر نوشته (حتی اگر alias باشد).
    args:
        آرگومان‌های رشته‌ای فرمان.
    """

    __slots__ = ("bot", "message", "prefix", "invoked_with", "args")

    def __init__(self, bot: "Client", message: Message, prefix: str, invoked_with: str, args: List[str]) -> None:
        self.bot = bot
        self.message = message
        self.prefix = prefix
        self.invoked_with = invoked_with
        self.args = args

    @property
    def channel(self) -> Optional[Channel]:
        """کانال فرمان (از کش)."""
        return self.message.channel

    @property
    def author(self) -> Union[User, Object]:
        """نویسندهٔ فرمان."""
        return self.message.author

    @property
    def guild(self) -> Optional[Guild]:
        """سرور فرمان (برای DM ``None``)."""
        return self.message.guild

    async def send(self, content: Optional[str] = None, **kwargs: Any) -> Message:
        """ارسال پیام در همان کانال فرمان."""
        return await self.message._send_to_channel(content, **kwargs)

    async def reply(self, content: Optional[str] = None, **kwargs: Any) -> Message:
        """پاسخ (reply) به پیام فرمان."""
        return await self.message.reply(content, **kwargs)

    def __repr__(self) -> str:
        return f"<Context invoked_with={self.invoked_with!r} author={self.author!r}>"


class Client:
    """کلاینت ربات پنیر — اتصال به گیت‌وی، مدیریت رویدادها و همهٔ متدهای REST.

    Parameters
    ----------
    token:
        توکن بات (بدون پیشوند ``Bot``). می‌توانی بعداً در :meth:`run` هم بدهی.
    intents:
        اختیاری؛ پنیر فعلاً Intents ندارد و این فیلد در Identify نادیده گرفته
        می‌شود — فقط برای سازگاری با سبک رایج کتابخانه‌ها نگه داشته شده.
    ignored_events:
        لیست نام رویدادهای گیت‌وی که نمی‌خواهی دریافت شوند
        (قابلیت رسمی پنیر، مثل ``["PRESENCE_UPDATE"]``).
    shard:
        تاپل ``[shard_id, shard_count]`` برای شاردینگ ربات‌های بزرگ.
    max_messages:
        اندازهٔ کش پیام‌ها (برای ``on_message_edit`` و ``history``).
    max_retries:
        حداکثر تلاش مجدد روی 429 در لایهٔ HTTP.
    command_prefix:
        پیشوند فرمان‌ها (پیش‌فرض ``"!"``).
    """

    def __init__(
        self,
        token: Optional[str] = None,
        *,
        intents: Optional[Intents] = None,
        ignored_events: Optional[Sequence[str]] = None,
        shard: Optional[Tuple[int, int]] = None,
        max_messages: int = 1000,
        max_retries: int = 5,
        command_prefix: str = "!",
        enable_commands: bool = True,
    ) -> None:
        self.token = token
        self.intents = intents
        self.ignored_events: List[str] = list(ignored_events or [])
        self.shard = shard
        self.max_retries = max_retries
        self.max_messages = max_messages
        self.command_prefix = command_prefix
        self.enable_commands = enable_commands
        self.http: Optional[HTTPClient] = None
        self.gateway: Optional[Gateway] = None
        self.user: Optional[User] = None
        self._state: Optional[State] = None
        self._events: Dict[str, Callable[..., Coroutine[Any, Any, Any]]] = {}
        self._commands: Dict[str, Command] = {}
        self._ready = asyncio.Event()
        self._closed = False

    # ================================================================ رویدادها
    def event(self, coro: Callable[..., Coroutine[Any, Any, Any]]) -> Callable[..., Coroutine[Any, Any, Any]]:
        """ثبت رویداد با نام تابع — مثلاً ``on_ready`` یا ``on_message``.

        Usage::

            @bot.event
            async def on_message(message):
                ...
        """
        if not asyncio.iscoroutinefunction(coro):
            raise TypeError("event handler must be a coroutine function")
        self._events[coro.__name__] = coro
        return coro

    listener = event

    def dispatch(self, event: str, *args: Any) -> None:
        """پخش یک رویداد به handler ثبت‌شده (``on_`` به نام اضافه می‌شود)."""
        handler = self._events.get("on_" + event)
        if handler is None:
            return
        task = asyncio.create_task(self._run_event(handler, event, args))
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)

    _background_tasks: set = set()

    async def _run_event(self, handler: Callable[..., Coroutine[Any, Any, Any]], event: str, args: tuple) -> None:
        try:
            await handler(*args)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            await self._call_error(event, exc, *args)

    async def _call_error(self, event: str, exc: Exception, *args: Any) -> None:
        # خطای فرمان‌ها به on_command_error و بقیه به on_error می‌روند
        handler = self._events.get("on_" + event) or self._events.get("on_error")
        try:
            if handler is not None:
                if event == "command_error":
                    await handler(*args, exc)  # on_command_error(ctx, exc)
                else:
                    await handler(event, exc, *args)  # on_error(event, exc, *args)
            else:
                print(f"Ignoring exception in event {event}:")
                traceback.print_exception(type(exc), exc, exc.__traceback__)
        except Exception:
            traceback.print_exception(type(exc), exc, exc.__traceback__)

    async def on_error_default(self) -> None:  # pragma: no cover — فقط برای مستندات
        """برای بازنویسی: ``@bot.event async def on_error(event, exc, *args)``"""

    # ================================================================ چرخهٔ حیات
    def run(self, token: Optional[str] = None) -> None:
        """اجرای بلاک‌کنندهٔ ربات — ``asyncio.run`` را خودش مدیریت می‌کند."""
        try:
            asyncio.run(self.start(token))
        except KeyboardInterrupt:
            pass

    async def start(self, token: Optional[str] = None) -> None:
        """اجرای async ربات — لاگین با REST و بعد اتصال به گیت‌وی."""
        token = token or self.token
        if not token:
            raise LoginError("توکن بات داده نشده — panir.Client(token=...) یا bot.run(token)")
        self.token = token
        self._closed = False
        self._ready.clear()
        self.http = HTTPClient(token, max_retries=self.max_retries)
        try:
            me = await self.http.get_me()
        except HTTPException as exc:
            await self.http.close()
            if exc.status == 401:
                raise LoginError("توکن بات نامعتبر است (HTTP 401)") from exc
            raise
        self._state = State(self, self.http, max_messages=self.max_messages)
        self.user = User(self._state, me)
        self.gateway = Gateway(
            token,
            self._handle_raw_gateway,
            ignored_events=set(self.ignored_events),
            shard=self.shard,
            intents=int(self.intents) if self.intents is not None else None,
        )
        try:
            await self.gateway.run()
        finally:
            await self.http.close()

    async def close(self) -> None:
        """بستن تمیز ربات — اتصال گیت‌وی و session HTTP."""
        self._closed = True
        if self.gateway is not None:
            await self.gateway.close()
        if self.http is not None:
            await self.http.close()

    async def wait_until_ready(self) -> None:
        """صبر تا رسیدن READY و آماده شدن کلاینت."""
        await self._ready.wait()

    @property
    def is_ready(self) -> bool:
        """آیا کلاینت READY را گرفته؟"""
        return self._ready.is_set()

    def __repr__(self) -> str:
        return f"<Client user={self.user!r} ready={self.is_ready}>"

    # ================================================================ دسترسی‌ها
    @property
    def guilds(self) -> List[Guild]:
        """سرورهای کش‌شدهٔ ربات."""
        return list(self._state.guilds.values()) if self._state else []

    @property
    def latency(self) -> Optional[float]:
        """تأخیر قلب‌زنی گیت‌وی به ثانیه (وقتی موجود)."""
        return self.gateway.latency if self.gateway else None

    def get_guild(self, guild_id: Union[int, str]) -> Optional[Guild]:
        """سرور از کش بر اساس شناسه."""
        if self._state is None:
            return None
        return self._state.guilds.get(int(guild_id))

    def get_channel(self, channel_id: Union[int, str]) -> Optional[Channel]:
        """کانال از کش بر اساس شناسه (شامل DMها)."""
        if self._state is None:
            return None
        return self._state.channels.get(int(channel_id))

    def get_user(self, user_id: Union[int, str]) -> Optional[User]:
        """کاربر از کش بر اساس شناسه."""
        if self._state is None:
            return None
        return self._state.users.get(int(user_id))

    def get_all_channels(self) -> List[Channel]:
        """همهٔ کانال‌های کش‌شده."""
        return list(self._state.channels.values()) if self._state else []

    # ================================================================ REST passthrough
    async def fetch_channel(self, channel_id: Union[int, str]) -> Channel:
        """GET /v1/channels/{id} — نسخهٔ تازهٔ کانال از API."""
        assert self._state is not None
        data = await self.http.get_channel(int(channel_id))
        return Channel(self._state, data)

    async def fetch_guild(self, guild_id: Union[int, str]) -> Guild:
        """GET /v1/guilds/{id} — نسخهٔ تازهٔ سرور با کانال‌ها و رول‌ها."""
        assert self._state is not None
        data = await self.http.get_guild(int(guild_id))
        return Guild(self._state, data)

    async def fetch_user(self, user_id: Union[int, str]) -> User:
        """GET /v1/users/{id} — نسخهٔ تازهٔ کاربر از API."""
        assert self._state is not None
        data = await self.http.get_user(int(user_id))
        return User(self._state, data)

    async def create_dm(self, user_id: Union[int, str]) -> Channel:
        """POST /v1/users/@me/channels — کانال DM با کاربر."""
        assert self._state is not None
        data = await self.http.create_dm(int(user_id))
        return Channel(self._state, data)

    async def send_message(self, channel_id: Union[int, str], content: Optional[str] = None, **kwargs: Any) -> Message:
        """میان‌بر ارسال پیام با شناسهٔ کانال، بدون نیاز به شیء کانال."""
        assert self._state is not None
        channel = self.get_channel(channel_id)
        if channel is None:
            channel = Channel(self._state, {"id": str(channel_id), "name": None, "type": 0})
        return await channel.send(content, **kwargs)

    async def trigger_typing(self, channel_id: Union[int, str]) -> None:
        """POST /v1/channels/{id}/typing — نمایش «در حال تایپ»."""
        await self.http.trigger_typing(int(channel_id))

    # ================================================================ گیت‌وی
    def _handle_raw_gateway(self, event: str, data: JSONDict) -> None:
        """هندل خام رویدادهای گیت‌وی و تبدیل به مدل‌ها."""
        state = self._state
        try:
            if event == "READY":
                if state is not None:
                    for ch in data.get("private_channels") or []:
                        Channel(state, ch)
                self._ready.set()
                self.dispatch("ready")
                return
            if event == "RESUMED":
                self.dispatch("resumed")
                return
            if event == "GUILD_CREATE":
                guild = self._upsert_guild(data)
                if guild is not None and state is not None:
                    is_new = guild.id not in state.guilds
                    state.add_guild(guild)
                    self.dispatch("guild_create", guild)
                    if is_new:
                        self.dispatch("guild_join", guild)
                return
            if event == "GUILD_DELETE":
                guild_id = data.get("id")
                guild = self.get_guild(guild_id) if guild_id else None
                if guild is not None and state is not None:
                    state.guilds.pop(guild.id, None)
                self.dispatch("guild_delete", guild or (Object(guild_id) if guild_id else None))
                self.dispatch("guild_remove", guild or (Object(guild_id) if guild_id else None))
                return
            if event == "MESSAGE_CREATE":
                if state is None:
                    return
                message = Message(state, data)
                self.dispatch("message", message)
                self.dispatch("message_create", message)
                # اگر کاربر on_message سفارشی ثبت کرده، پردازش فرمان را خودش
                # باید در انتهای handler با ``await bot.process_commands(message)``
                # صدا بزند — وگرنه فرمان‌ها دو بار اجرا می‌شدند.
                if self.enable_commands and "on_message" not in self._events:
                    task = asyncio.create_task(self.process_commands(message))
                    self._background_tasks.add(task)
                return
            if event == "MESSAGE_UPDATE":
                if state is None:
                    return
                before = state.get_message(data.get("id"))
                after = Message(state, data)
                self.dispatch("message_edit", before, after)
                return
            if event == "MESSAGE_DELETE":
                if state is None:
                    return
                message = state.pop_message(data.get("id"))
                payload: Union[Message, Object] = message or self._raw_deleted(data)
                self.dispatch("message_delete", payload)
                return
            if event in ("MESSAGE_REACTION_ADD", "MESSAGE_REACTION_REMOVE"):
                if state is None:
                    return
                reaction = self._build_reaction(data)
                user: Union[User, Object] = Object(data.get("user_id")) if data.get("user_id") else Object(0)
                user_data = data.get("user") or data.get("member", {}).get("user") if isinstance(data.get("member"), dict) else data.get("user")
                if user_data:
                    user = User(state, user_data)
                elif data.get("user_id") in state.users:
                    user = state.users[int(data["user_id"])]
                self.dispatch("reaction_add" if event == "MESSAGE_REACTION_ADD" else "reaction_remove", reaction, user)
                self.dispatch(event.lower(), reaction, user)
                return
            if event == "MESSAGE_REACTION_REMOVE_ALL":
                self.dispatch("reaction_clear", data)
                return
            if event == "TYPING_START":
                if state is None:
                    return
                channel = state.channels.get(int(data["channel_id"])) if data.get("channel_id") else None
                channel_obj: Union[Channel, Object] = channel or Object(data.get("channel_id") or 0)
                user = state.users.get(int(data["user_id"])) if data.get("user_id") else None
                user_obj: Union[User, Object] = user or Object(data.get("user_id") or 0)
                timestamp = data.get("timestamp")
                self.dispatch("typing", channel_obj, user_obj, timestamp)
                return
            if event == "RATE_LIMITED":
                self.dispatch("rate_limited", data)
                return
            if event == "GUILD_MEMBER_ADD":
                member = self._build_member(data)
                if member is not None:
                    self.dispatch("member_join", member)
                    return
            if event == "GUILD_MEMBER_REMOVE":
                member = self._build_member(data)
                payload = member or (Object(data.get("user_id") or data.get("id") or 0))
                self.dispatch("member_remove", payload)
                return
            # رویدادهای ناشناخته با نام کوتاه‌شده dispatch می‌شوند
            self.dispatch(event.lower(), data)
        except Exception as exc:
            task = asyncio.create_task(self._call_error(event, exc, data))
            self._background_tasks.add(task)

    def _upsert_guild(self, data: JSONDict) -> Optional[Guild]:
        state = self._state
        if state is None:
            return None
        # در GUILD_CREATE دادهٔ سرور زیر کلید properties می‌آید
        props = data.get("properties")
        payload = dict(props) if isinstance(props, dict) else dict(data)
        guild_id = data.get("id") or payload.get("id")
        if guild_id is None:
            return None
        payload["id"] = guild_id
        old = state.guilds.get(int(guild_id))
        if old is not None:
            members = old.members
        else:
            members = {}
        guild = Guild(state, payload)
        guild.members = members
        return guild

    def _raw_deleted(self, data: JSONDict) -> Object:
        obj = Object(data.get("id") or 0)
        channel_id = data.get("channel_id")
        if channel_id:
            obj.channel_id = int(channel_id)  # type: ignore[attr-defined]
        return obj

    def _build_reaction(self, data: JSONDict):
        from .models import Reaction

        message_id = int(data.get("message_id") or 0)
        channel_id = data.get("channel_id")
        cached = self._state.get_message(message_id) if self._state else None
        count = 1
        if cached is not None:
            for r in cached.reactions:
                if str(r.emoji) == str((data.get("emoji") or {}).get("name")) + ":" + str((data.get("emoji") or {}).get("id")):
                    count = r.count + 1
                    break
        return Reaction(self._state, {"emoji": data.get("emoji") or {}, "count": count}, message_id=message_id, channel_id=int(channel_id) if channel_id else None)

    def _build_member(self, data: JSONDict) -> Any:
        from .models import Member

        state = self._state
        if state is None:
            return None
        guild_id = data.get("guild_id")
        guild = self.get_guild(guild_id) if guild_id else None
        member_data = data.get("member") if isinstance(data.get("member"), dict) else data
        try:
            return Member(state, member_data, user=member_data.get("user"), guild=guild)
        except Exception:
            return None

    # ================================================================ فرمان‌ها
    def command(self, name: Optional[str] = None, *, aliases: Optional[Sequence[str]] = None) -> Callable:
        """ثبت یک فرمان با پیشوند کلاینت.

        Usage::

            @bot.command()
            async def hello(ctx, name: str = "دوست"):
                await ctx.reply(f"سلام {name}!")

            @bot.command(name="purge", aliases=["clear"])
            async def purge(ctx, count: int = 5):
                ...
        """
        def decorator(func: Callable[..., Coroutine[Any, Any, Any]]) -> Callable[..., Coroutine[Any, Any, Any]]:
            if not asyncio.iscoroutinefunction(func):
                raise TypeError("command callback must be a coroutine function")
            cmd = Command(func, name=name, aliases=aliases)
            self._commands[cmd.name] = cmd
            for alias in cmd.aliases:
                self._commands[alias] = cmd
            return func

        return decorator

    async def process_commands(self, message: Message) -> None:
        """پردازش فرمان‌های یک پیام — در on_message سفارشی خودت این را صدا بزن.

        اگر ``on_message`` شخصی تعریف کنی، پردازش خودکار فرمان‌ها غیرفعال
        می‌شود و باید انتهای handler خودت ``await bot.process_commands(message)``
        را صدا بزنی.
        """
        if not self.enable_commands:
            return
        if message.author.bot:
            return
        content = message.content or ""
        prefix = self.command_prefix
        if not content.startswith(prefix):
            return
        parts = content[len(prefix):].split()
        if not parts:
            return
        name, args = parts[0], parts[1:]
        cmd = self._commands.get(name)
        if cmd is None:
            return
        ctx = Context(self, message, prefix, name, args)
        try:
            await cmd.invoke(ctx, args)
        except CommandError as exc:
            await self._call_error("command_error", exc, ctx)
        except Exception as exc:
            await self._call_error("command_error", exc, ctx)
