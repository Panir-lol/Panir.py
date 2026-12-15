# -*- coding: utf-8 -*-
"""مدل‌های دامنهٔ API پنیر: کاربر، عضو، پیام، کانال، سرور، ایموجی، استیکر و…

هر مدل payload خام سرور را دور می‌پیچد و متدهای async مورد نیاز ربات را
همراه خود دارد؛ مثلاً :meth:`Message.reply` یا :meth:`Channel.send`.
"""
from __future__ import annotations

import collections
import datetime as dt
from typing import (
    TYPE_CHECKING,
    Any,
    Dict,
    List,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from .embed import AllowedMentions, Embed
from .types import JSONDict, MessageReference, SendMessagePayload
from .utils import _as_snowflake, parse_time, resolve_emoji, snowflake_time

if TYPE_CHECKING:  # pragma: no cover
    from .client import Client
    from .http import HTTPClient

__all__ = (
    "Object",
    "State",
    "User",
    "Member",
    "Role",
    "Emoji",
    "Sticker",
    "Attachment",
    "Reaction",
    "Message",
    "Channel",
    "Guild",
)

#: حداکثر پیام‌های قابل ارسال در bulk-delete (مقدار پیش‌فرض امن)
BULK_DELETE_LIMIT = 100


class Object:
    """نمایندهٔ حداقلی یک شناسه، وقتی فقط id در دسترس است."""

    __slots__ = ("id",)

    def __init__(self, id: Union[int, str]) -> None:
        self.id = int(id)

    def __repr__(self) -> str:
        return f"<Object id={self.id}>"

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Object):
            return self.id == other.id
        if isinstance(other, int):
            return self.id == other
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self.id)


class State:
    """حالت داخلی کلاینت — کش پیام‌ها، سرورها، کانال‌ها و کاربران."""

    def __init__(self, client: "Client", http: "HTTPClient", max_messages: int = 1000) -> None:
        self.client = client
        self.http = http
        self.max_messages = max_messages
        self._messages: "collections.OrderedDict[int, Message]" = collections.OrderedDict()
        self.guilds: Dict[int, Guild] = {}
        self.channels: Dict[int, Channel] = {}
        self.users: Dict[int, User] = {}

    # ---------------------------------------------------------- پیام‌ها
    def store_message(self, message: "Message") -> None:
        """ذخیرهٔ پیام در کش با حذف قدیمی‌ترین در صورت پر شدن."""
        self._messages[message.id] = message
        while len(self._messages) > self.max_messages:
            self._messages.popitem(last=False)

    def get_message(self, message_id: Union[int, str]) -> Optional["Message"]:
        """پیام کش‌شده را بر اساس شناسه برمی‌گرداند."""
        sid = _as_snowflake(message_id)
        return self._messages.get(sid) if sid is not None else None

    def pop_message(self, message_id: Union[int, str]) -> Optional["Message"]:
        """پیام را از کش برمی‌دارد و خودش را برمی‌گرداند."""
        sid = _as_snowflake(message_id)
        return self._messages.pop(sid, None) if sid is not None else None

    # ---------------------------------------------------------- کش عمومی
    def add_guild(self, guild: "Guild") -> None:
        self.guilds[guild.id] = guild
        for channel in guild.channels:
            self.channels[channel.id] = channel

    def add_channel(self, channel: "Channel") -> None:
        self.channels[channel.id] = channel

    def cache_user(self, user: "User") -> None:
        self.users[user.id] = user


class User:
    """یک کاربر پنیر (کاربر عادی یا بات).

    Attributes
    ----------
    id:
        شناسهٔ عددی کاربر.
    username:
        نام کاربری.
    discriminator:
        شناسهٔ چهاررقمی بعد از ``#``.
    global_name:
        نام نمایشی عمومی (اگر ست شده باشد).
    bot:
        آیا این اکانت بات است؟
    avatar:
        هش آواتار (``None`` یعنی آواتار ندارد).
    """

    __slots__ = ("_state", "_raw", "id", "username", "discriminator", "global_name", "bot", "avatar", "flags", "bio")

    def __init__(self, state: Optional[State], data: JSONDict) -> None:
        self._state = state
        self._raw = dict(data)
        self.id: int = int(data["id"])
        self.username: str = data.get("username") or ""
        self.discriminator: Optional[str] = data.get("discriminator")
        self.global_name: Optional[str] = data.get("global_name")
        self.bot: bool = bool(data.get("bot", False))
        self.avatar: Optional[str] = data.get("avatar")
        self.flags: int = int(data.get("flags") or 0)
        self.bio: Optional[str] = data.get("bio")
        if state is not None:
            state.cache_user(self)

    @property
    def name(self) -> str:
        """نام نمایشی کاربر (``global_name`` یا ``username``)."""
        return self.global_name or self.username

    @property
    def mention(self) -> str:
        """رشتهٔ منشن کاربر."""
        return f"<@{self.id}>"

    @property
    def created_at(self) -> dt.datetime:
        """زمان ساخت اکانت، محاسبه‌شده از شناسه."""
        return snowflake_time(self.id)

    def __str__(self) -> str:
        if self.discriminator and self.discriminator != "0":
            return f"{self.username}#{self.discriminator}"
        return self.username

    def __repr__(self) -> str:
        return f"<User id={self.id} name={self.username!r} bot={self.bot}>"

    async def fetch(self) -> "User":
        """نسخهٔ تازه‌ی این کاربر را مستقیم از API می‌گیرد."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        data = await self._state.http.get_user(self.id)
        return User(self._state, data)

    async def create_dm(self) -> "Channel":
        """کانال DM با این کاربر را می‌سازد (یا کانال موجود را برمی‌گرداند)."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        data = await self._state.http.create_dm(self.id)
        channel = Channel(self._state, data)
        self._state.add_channel(channel)
        return channel

    async def send(self, content: Optional[str] = None, **kwargs: Any) -> "Message":
        """میان‌بر ارسال DM به این کاربر.

        معادل ``await user.create_dm()`` و بعد ``await channel.send(...)``.
        """
        dm = await self.create_dm()
        return await dm.send(content, **kwargs)


class Member(User):
    """یک عضو داخل یک سرور — کاربر + اطلاعات عضویت."""

    __slots__ = ("nick", "joined_at", "guild", "_role_ids", "avatar_decoration")

    def __init__(self, state: Optional[State], data: JSONDict, user: Optional[JSONDict] = None, guild: Optional["Guild"] = None) -> None:
        user_data = user if user is not None else (data.get("user") or {})
        super().__init__(state, {**user_data})
        self.nick: Optional[str] = data.get("nick")
        self.joined_at: Optional[dt.datetime] = parse_time(data.get("joined_at"))
        self.guild = guild
        self._role_ids: List[int] = [int(r) for r in data.get("roles") or []]
        self.avatar_decoration = data.get("avatar_decoration")

    @property
    def display_name(self) -> str:
        """نام نمایشی عضو (``nick`` یا نام کاربر)."""
        return self.nick or self.name

    @property
    def role_ids(self) -> List[int]:
        """شناسهٔ رول‌های این عضو."""
        return list(self._role_ids)

    @property
    def roles(self) -> List["Role"]:
        """رول‌های عضو به‌صورت شیء :class:`Role` (اگر سرور در کش باشد)."""
        if self.guild is None:
            return []
        out = []
        for role_id in self._role_ids:
            role = self.guild.get_role(role_id)
            if role is not None:
                out.append(role)
        return out

    def __repr__(self) -> str:
        return f"<Member id={self.id} name={self.display_name!r} guild_id={getattr(self.guild, 'id', None)}>"


class Role:
    """یک رول داخل سرور."""

    __slots__ = ("id", "name", "color", "position", "permissions", "hoist", "mentionable", "managed")

    def __init__(self, data: JSONDict) -> None:
        self.id: int = int(data["id"])
        self.name: str = data.get("name") or ""
        self.color: int = int(data.get("color") or 0)
        self.position: int = int(data.get("position") or 0)
        self.permissions: int = int(data.get("permissions") or 0)
        self.hoist: bool = bool(data.get("hoist", False))
        self.mentionable: bool = bool(data.get("mentionable", False))
        self.managed: bool = bool(data.get("managed", False))

    @property
    def mention(self) -> str:
        """رشتهٔ منشن رول."""
        return f"<@&{self.id}>"

    @property
    def is_everyone(self) -> bool:
        """آیا این رول پیش‌فرض ``@everyone`` است؟"""
        return self.position == 0

    def __repr__(self) -> str:
        return f"<Role id={self.id} name={self.name!r}>"


class Emoji:
    """یک ایموجی اختصاصی سرور.

    Usage::

        emoji = guild.emojis[0]
        await message.add_reaction(emoji)
        print(emoji.mention)  # <:caty:1582367247463088130>
    """

    __slots__ = ("id", "name", "animated", "nsfw", "require_colons", "managed")

    def __init__(self, data: JSONDict) -> None:
        self.id: int = int(data["id"])
        self.name: Optional[str] = data.get("name")
        self.animated: bool = bool(data.get("animated", False))
        self.nsfw: bool = bool(data.get("nsfw", False))
        self.require_colons: bool = bool(data.get("require_colons", True))
        self.managed: bool = bool(data.get("managed", False))

    @property
    def mention(self) -> str:
        """رشتهٔ منشن ایموجی."""
        if self.id is None:
            return self.name or ""
        return f"<{'a' if self.animated else ''}:{self.name}:{self.id}>"

    def api_format(self) -> str:
        """قالب مورد نیاز مسیر Reactions: ``name:id``."""
        return f"{self.name}:{self.id}"

    def __str__(self) -> str:
        return self.api_format()

    def __repr__(self) -> str:
        return f"<Emoji id={self.id} name={self.name!r} animated={self.animated}>"


class Sticker:
    """یک استیکر اختصاصی سرور."""

    __slots__ = ("id", "name", "description", "tags", "animated", "nsfw", "available")

    def __init__(self, data: JSONDict) -> None:
        self.id: int = int(data["id"])
        self.name: str = data.get("name") or ""
        self.description: Optional[str] = data.get("description")
        self.tags: List[str] = list(data.get("tags") or [])
        self.animated: bool = bool(data.get("animated", False))
        self.nsfw: bool = bool(data.get("nsfw", False))
        self.available: bool = bool(data.get("available", True))

    def __repr__(self) -> str:
        return f"<Sticker id={self.id} name={self.name!r}>"


class Attachment:
    """یک فایل پیوست‌شده به پیام."""

    __slots__ = ("id", "filename", "size", "url", "proxy_url", "content_type", "width", "height")

    def __init__(self, data: JSONDict) -> None:
        self.id: int = int(data["id"])
        self.filename: str = data.get("filename") or ""
        self.size: int = int(data.get("size") or 0)
        self.url: Optional[str] = data.get("url")
        self.proxy_url: Optional[str] = data.get("proxy_url")
        self.content_type: Optional[str] = data.get("content_type")
        self.width: Optional[int] = data.get("width")
        self.height: Optional[int] = data.get("height")

    def __repr__(self) -> str:
        return f"<Attachment id={self.id} filename={self.filename!r} size={self.size}>"


class Reaction:
    """یک واکنش روی پیام."""

    __slots__ = ("_state", "message_id", "channel_id", "emoji", "count", "me")

    def __init__(self, state: Optional[State], data: JSONDict, *, message_id: int, channel_id: Optional[int] = None) -> None:
        self._state = state
        self.message_id = message_id
        self.channel_id = channel_id
        emoji_data = data.get("emoji") or {}
        if emoji_data.get("id"):
            self.emoji: Union[Emoji, str] = Emoji(emoji_data)
        else:
            self.emoji = emoji_data.get("name") or ""
        self.count: int = int(data.get("count") or 1)
        self.me: bool = bool(data.get("me", False))

    async def users(self, limit: int = 25) -> List[User]:
        """کاربرانی که این واکنش را زده‌اند."""
        if self._state is None or self.channel_id is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        params = {"limit": limit}
        return [User(self._state, u) for u in await self._state.http.get_reaction_users(self.channel_id, self.message_id, self.emoji, params)]

    def __repr__(self) -> str:
        return f"<Reaction emoji={self.emoji!r} count={self.count} me={self.me}>"


class Message:
    """یک پیام داخل کانال — قلب ربات‌های پیام‌محور.

    Attributes
    ----------
    id:
        شناسهٔ پیام.
    channel_id:
        شناسهٔ کانال پیام.
    guild_id:
        شناسهٔ سرور (برای DM ``None``).
    author:
        فرستندهٔ پیام (:class:`User` یا :class:`Member`).
    content:
        متن پیام (ممکن است خالی باشد، مثلاً برای پیام فقط-امبد).
    timestamp:
        زمان ارسال پیام.
    edited_at:
        زمان آخرین ویرایش (``None`` اگر ویرایش نشده).
    embeds:
        امبدهای پیام به‌شکل :class:`panir.Embed`.
    attachments:
        پیوست‌های پیام به‌شکل :class:`Attachment`.
    pinned:
        آیا پیام سنجاق شده است؟
    """

    __slots__ = (
        "_state", "id", "channel_id", "guild_id", "author", "content", "timestamp",
        "edited_at", "tts", "pinned", "flags", "type", "nonce", "mention_everyone",
        "mentions", "mention_roles", "attachments", "embeds", "sticker_ids",
        "message_reference", "reactions", "_raw",
    )

    def __init__(self, state: Optional[State], data: JSONDict) -> None:
        self._state = state
        self._raw = dict(data)
        self.id: int = int(data["id"])
        self.channel_id: int = int(data["channel_id"])
        guild_id = _as_snowflake(data.get("guild_id"))
        self.guild_id: Optional[int] = guild_id
        author_data = data.get("author") or {}
        member_data = data.get("member")
        guild = state.guilds.get(guild_id) if state and guild_id else None
        if member_data:
            self.author: Union[User, Member] = Member(state, member_data, user=author_data, guild=guild)
        else:
            self.author = User(state, author_data)
        self.content: str = data.get("content") or ""
        self.timestamp: Optional[dt.datetime] = parse_time(data.get("timestamp"))
        self.edited_at: Optional[dt.datetime] = parse_time(data.get("edited_timestamp"))
        self.tts: bool = bool(data.get("tts", False))
        self.pinned: bool = bool(data.get("pinned", False))
        self.flags: int = int(data.get("flags") or 0)
        self.type: int = int(data.get("type") or 0)
        self.nonce: Optional[str] = data.get("nonce")
        self.mention_everyone: bool = bool(data.get("mention_everyone", False))
        self.mentions: List[User] = [User(state, u) for u in data.get("mentions") or []]
        self.mention_roles: List[int] = [int(r) for r in data.get("mention_roles") or []]
        self.attachments: List[Attachment] = [Attachment(a) for a in data.get("attachments") or []]
        self.embeds: List[Embed] = [Embed.from_dict(e) for e in data.get("embeds") or []]
        self.sticker_ids: List[int] = [int(s["id"]) for s in data.get("stickers") or data.get("sticker_items") or []]
        self.message_reference: Optional[MessageReference] = data.get("message_reference")
        self.reactions: List[Reaction] = [
            Reaction(state, r, message_id=self.id, channel_id=self.channel_id)
            for r in data.get("reactions") or []
        ]
        if state is not None:
            state.store_message(self)

    # ------------------------------------------------------------ ویژگی‌ها
    @property
    def created_at(self) -> dt.datetime:
        """زمان ساخت پیام از شناسه (وقتی timestamp موجود نباشد هم کار می‌کند)."""
        return self.timestamp or snowflake_time(self.id)

    @property
    def channel(self) -> Optional["Channel"]:
        """کانال پیام از کش (اگر موجود باشد)."""
        if self._state is None:
            return None
        return self._state.channels.get(self.channel_id)

    @property
    def guild(self) -> Optional["Guild"]:
        """سرور پیام از کش (برای DM ``None``)."""
        if self._state is None or self.guild_id is None:
            return None
        return self._state.guilds.get(self.guild_id)

    @property
    def reference_id(self) -> Optional[int]:
        """شناسهٔ پیامِ در‌جواب (اگر این پیام reply باشد)."""
        if self.message_reference:
            return _as_snowflake(self.message_reference.get("message_id"))
        return None

    def __repr__(self) -> str:
        return f"<Message id={self.id} channel_id={self.channel_id} author={self.author!r}>"

    # ------------------------------------------------------------ متدها
    async def reply(self, content: Optional[str] = None, **kwargs: Any) -> "Message":
        """پاسخ (reply) به این پیام.

        Usage::

            @bot.on_message
            async def on_message(message):
                if message.content == "!سلام":
                    await message.reply("سلام! خوش آمدی 👋")
        """
        kwargs.setdefault("reference", self)
        return await self._send_to_channel(content, **kwargs)

    async def _send_to_channel(self, content: Optional[str], **kwargs: Any) -> "Message":
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        channel = self.channel
        if channel is None:
            channel = Channel(self._state, {"id": str(self.channel_id), "name": None, "type": 0})
        return await channel.send(content, **kwargs)

    async def edit(self, content: Optional[str] = None, *, embed: Optional[Embed] = None, embeds: Optional[List[Embed]] = None, allowed_mentions: Optional[AllowedMentions] = None, flags: Optional[int] = None) -> "Message":
        """ویرایش این پیام (فقط پیام‌های خود بات).

        آرایهٔ ``embeds`` جایگزین کامل می‌شود؛ فیلدی که نفرستی مقدار قبلی‌اش می‌ماند.
        """
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        payload: JSONDict = {}
        if content is not None:
            payload["content"] = content
        if embeds is not None:
            payload["embeds"] = [e.to_dict() for e in embeds]
        elif embed is not None:
            payload["embeds"] = [embed.to_dict()]
        if allowed_mentions is not None:
            payload["allowed_mentions"] = allowed_mentions.to_dict()
        if flags is not None:
            payload["flags"] = flags
        data = await self._state.http.edit_message(self.channel_id, self.id, payload)
        return Message(self._state, data)

    async def delete(self) -> None:
        """حذف این پیام (پیام خود بات، یا پیام دیگران با دسترسی MANAGE_MESSAGES)."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        await self._state.http.delete_message(self.channel_id, self.id)

    async def add_reaction(self, emoji: Union[str, Emoji]) -> None:
        """افزودن واکنش — اموجی یونیکد، ``name:id``، تگ کامل یا شیء :class:`Emoji`."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        await self._state.http.add_reaction(self.channel_id, self.id, resolve_emoji(emoji))

    async def remove_own_reaction(self, emoji: Union[str, Emoji]) -> None:
        """برداشتن واکنش خود بات از این پیام."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        await self._state.http.remove_own_reaction(self.channel_id, self.id, resolve_emoji(emoji))

    async def remove_reaction(self, emoji: Union[str, Emoji], user_id: Union[int, str]) -> None:
        """برداشتن واکنش یک کاربر مشخص (نیازمند MANAGE_MESSAGES)."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        await self._state.http.remove_user_reaction(self.channel_id, self.id, resolve_emoji(emoji), int(user_id))

    async def clear_reactions(self) -> None:
        """پاک کردن همهٔ واکنش‌های این پیام (نیازمند MANAGE_MESSAGES)."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        await self._state.http.clear_reactions(self.channel_id, self.id)

    async def pin(self) -> None:
        """سنجاق کردن پیام."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        await self._state.http.pin_message(self.channel_id, self.id)

    async def unpin(self) -> None:
        """برداشتن سنجاق پیام."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        await self._state.http.unpin_message(self.channel_id, self.id)

    async def fetch(self) -> "Message":
        """نسخهٔ تازهٔ این پیام را از API می‌گیرد."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        data = await self._state.http.get_message(self.channel_id, self.id)
        return Message(self._state, data)


class Channel:
    """یک کانال — متنی، صوتی، دسته یا DM.

    انواع کانال: ``TEXT = 0`` ، ``DM = 1`` ، ``VOICE = 2`` ، ``GROUP = 3`` ، ``CATEGORY = 4``.
    """

    TEXT = 0
    DM = 1
    VOICE = 2
    GROUP = 3
    CATEGORY = 4

    __slots__ = (
        "_state", "id", "name", "type", "guild_id", "position", "parent_id",
        "topic", "rate_limit_per_user", "nsfw", "last_message_id", "_raw",
    )

    def __init__(self, state: Optional[State], data: JSONDict) -> None:
        self._state = state
        self._raw = dict(data)
        self.id: int = int(data["id"])
        self.name: Optional[str] = data.get("name")
        self.type: int = int(data.get("type") or 0)
        guild_id = _as_snowflake(data.get("guild_id"))
        self.guild_id: Optional[int] = guild_id
        self.position: Optional[int] = data.get("position")
        parent_id = _as_snowflake(data.get("parent_id"))
        self.parent_id: Optional[int] = parent_id
        self.topic: Optional[str] = data.get("topic")
        self.rate_limit_per_user: int = int(data.get("rate_limit_per_user") or 0)
        self.nsfw: bool = bool(data.get("nsfw", False))
        self.last_message_id: Optional[int] = _as_snowflake(data.get("last_message_id"))
        if state is not None:
            state.add_channel(self)

    @property
    def mention(self) -> str:
        """رشتهٔ منشن کانال."""
        return f"<#{self.id}>"

    @property
    def guild(self) -> Optional["Guild"]:
        """سرور کانال (برای DM ``None``)."""
        if self._state is None or self.guild_id is None:
            return None
        return self._state.guilds.get(self.guild_id)

    @property
    def created_at(self) -> dt.datetime:
        """زمان ساخت کانال از شناسه."""
        return snowflake_time(self.id)

    def is_text(self) -> bool:
        """آیا کانال متنی است؟"""
        return self.type == self.TEXT

    def is_voice(self) -> bool:
        """آیا کانال صوتی است؟"""
        return self.type == self.VOICE

    def is_category(self) -> bool:
        """آیا کانال دسته (category) است؟"""
        return self.type == self.CATEGORY

    def is_dm(self) -> bool:
        """آیا کانال DM یا گروهی است؟"""
        return self.type in (self.DM, self.GROUP)

    def __str__(self) -> str:
        return self.name or f"channel-{self.id}"

    def __repr__(self) -> str:
        return f"<Channel id={self.id} name={self.name!r} type={self.type}>"

    # ------------------------------------------------------------ متدها
    async def send(
        self,
        content: Optional[str] = None,
        *,
        embed: Optional[Embed] = None,
        embeds: Optional[List[Embed]] = None,
        files: Optional[List[Tuple[str, bytes]]] = None,
        reference: Union[None, "Message", int, str] = None,
        sticker_ids: Optional[List[Union[int, str]]] = None,
        allowed_mentions: Optional[AllowedMentions] = None,
        tts: Optional[bool] = None,
        flags: Optional[int] = None,
        nonce: Optional[str] = None,
        poll: Optional[JSONDict] = None,
    ) -> "Message":
        """ارسال پیام به این کانال.

        Usage::

            await channel.send("سلام دنیا")
            await channel.send(embed=panir.Embed(title="گزارش"))
            await channel.send("فایل گزارش", files=[("report.txt", data)])

        Parameters
        ----------
        content:
            متن پیام — اگر پیام فقط مدیا باشد می‌تواند ``None`` باشد.
        embed / embeds:
            امبد یا حداکثر ۱۰ امبد.
        files:
            فایل‌ها به‌شکل ``[(filename, bytes), ...]`` — حداکثر ۱۰ پیوست.
        reference:
            پیام یا شناسهٔ پیام برای reply.
        sticker_ids:
            حداکثر ۳ استیکر اختصاصی سرور.
        allowed_mentions:
            کنترل پینگ‌شدن منشن‌ها.
        nonce:
            شناسهٔ اختیاری تا ۳۲ کاراکتر برای ارسال مطمئن (در retry همان را بفرست).
        """
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        payload: SendMessagePayload = {}
        if content is not None:
            payload["content"] = content
        if embeds is not None:
            payload["embeds"] = [e.to_dict() for e in embeds]
        elif embed is not None:
            payload["embeds"] = [embed.to_dict()]
        if sticker_ids:
            payload["sticker_ids"] = [str(s) for s in sticker_ids]
        if tts is not None:
            payload["tts"] = tts
        if flags is not None:
            payload["flags"] = flags
        if nonce is not None:
            payload["nonce"] = str(nonce)
        if poll is not None:
            payload["poll"] = poll
        if reference is not None:
            message_id = reference.id if isinstance(reference, Message) else int(reference)
            payload["message_reference"] = {"message_id": str(message_id), "channel_id": str(self.id), "type": 0}
        if allowed_mentions is not None:
            payload["allowed_mentions"] = allowed_mentions.to_dict()
        data = await self._state.http.send_message(self.id, payload, files=files)
        return Message(self._state, data)

    async def trigger_typing(self) -> None:
        """نمایش وضعیت «در حال تایپ» برای چند ثانیه."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        await self._state.http.trigger_typing(self.id)

    # نام کوتاه‌تر و سازگار با نام متد API
    typing = trigger_typing

    async def fetch_message(self, message_id: Union[int, str]) -> "Message":
        """یک پیام مشخص از این کانال را می‌گیرد."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        cached = self._state.get_message(message_id)
        if cached is not None and cached.channel_id == self.id:
            return cached
        data = await self._state.http.get_message(self.id, int(message_id))
        return Message(self._state, data)

    async def history(
        self,
        limit: int = 50,
        *,
        before: Union[None, Message, int, str] = None,
        after: Union[None, Message, int, str] = None,
    ) -> List[Message]:
        """تاریخچهٔ پیام‌های کانال — قدیمی‌ترین در ابتدای لیست نیست؛ ترتیب سرور حفظ می‌شود.

        Parameters
        ----------
        limit:
            حداکثر تعداد پیام (۱ تا ۱۰۰).
        before:
            فقط پیام‌های قبل از این پیام/شناسه.
        after:
            فقط پیام‌های بعد از این پیام/شناسه.
        """
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        params: JSONDict = {"limit": limit}
        if before is not None:
            params["before"] = str(before.id if isinstance(before, Message) else int(before))
        if after is not None:
            params["after"] = str(after.id if isinstance(after, Message) else int(after))
        payload = await self._state.http.get_messages(self.id, params)
        return [Message(self._state, m) for m in payload]


class Guild:
    """یک سرور (کامیونیتی) که ربات در آن عضو است."""

    __slots__ = ("_state", "id", "name", "owner_id", "member_count", "online_count",
                 "features", "verification_level", "roles", "emojis", "stickers",
                 "_channels", "members", "_raw")

    def __init__(self, state: Optional[State], data: JSONDict) -> None:
        self._state = state
        self._raw = dict(data)
        self.id: int = int(data["id"])
        self.name: Optional[str] = data.get("name")
        self.owner_id: Optional[int] = _as_snowflake(data.get("owner_id"))
        self.member_count: Optional[int] = data.get("member_count")
        self.online_count: Optional[int] = data.get("online_count")
        self.features: List[str] = list(data.get("features") or [])
        self.verification_level: int = int(data.get("verification_level") or 0)
        self.roles: List[Role] = [Role(r) for r in data.get("roles") or []]
        self.emojis: List[Emoji] = [Emoji(e) for e in data.get("emojis") or []]
        self.stickers: List[Sticker] = [Sticker(s) for s in data.get("stickers") or []]
        self._channels: List[Channel] = [Channel(state, c) for c in data.get("channels") or []]
        self.members: Dict[int, Member] = {}
        for member_data in data.get("members") or []:
            member = Member(state, member_data, guild=self)
            self.members[member.id] = member

    @property
    def channels(self) -> List["Channel"]:
        """کانال‌های سرور (از آخرین GUILD_CREATE)."""
        return list(self._channels)

    @property
    def text_channels(self) -> List["Channel"]:
        """فقط کانال‌های متنی."""
        return [c for c in self._channels if c.type == Channel.TEXT]

    @property
    def voice_channels(self) -> List["Channel"]:
        """فقط کانال‌های صوتی."""
        return [c for c in self._channels if c.type == Channel.VOICE]

    @property
    def created_at(self) -> dt.datetime:
        """زمان ساخت سرور از شناسه."""
        return snowflake_time(self.id)

    @property
    def me(self) -> Optional[Member]:
        """عضو متناظر با خود بات (اگر در دادهٔ سرور موجود باشد)."""
        if self._state is None or self._state.client is None:
            return None
        bot_id = self._state.client.user.id if self._state.client.user else None
        return self.members.get(bot_id) if bot_id else None

    def get_channel(self, channel_id: Union[int, str]) -> Optional["Channel"]:
        """کانال سرور را بر اساس شناسه برمی‌گرداند."""
        cid = _as_snowflake(channel_id)
        if cid is None:
            return None
        for channel in self._channels:
            if channel.id == cid:
                return channel
        return None

    def get_role(self, role_id: Union[int, str]) -> Optional[Role]:
        """رول سرور را بر اساس شناسه برمی‌گرداند."""
        rid = _as_snowflake(role_id)
        if rid is None:
            return None
        for role in self.roles:
            if role.id == rid:
                return role
        return None

    def get_member(self, member_id: Union[int, str]) -> Optional[Member]:
        """عضو کش‌شدهٔ سرور را بر اساس شناسه برمی‌گرداند."""
        mid = _as_snowflake(member_id)
        return self.members.get(mid) if mid is not None else None

    def __str__(self) -> str:
        return self.name or f"guild-{self.id}"

    def __repr__(self) -> str:
        return f"<Guild id={self.id} name={self.name!r} member_count={self.member_count}>"

    # ------------------------------------------------------------ متدها
    async def fetch_emojis(self) -> List[Emoji]:
        """لیست تازهٔ ایموجی‌های سرور."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        payload = await self._state.http.get_guild_emojis(self.id)
        return [Emoji(e) for e in payload]

    async def fetch_stickers(self) -> List[Sticker]:
        """لیست تازهٔ استیکرهای سرور."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        payload = await self._state.http.get_guild_stickers(self.id)
        return [Sticker(s) for s in payload]

    async def create_emoji(self, name: str, image: str) -> Emoji:
        """ساخت ایموجی اختصاصی — ``image`` باید data URI باشد مثل ``data:image/png;base64,...``."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        data = await self._state.http.create_guild_emoji(self.id, name, image)
        emoji = Emoji(data)
        self.emojis.append(emoji)
        return emoji

    async def delete_emoji(self, emoji: Union[Emoji, int, str]) -> None:
        """حذف ایموجی سرور."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        emoji_id = emoji.id if isinstance(emoji, Emoji) else int(emoji)
        await self._state.http.delete_guild_emoji(self.id, emoji_id)
        self.emojis = [e for e in self.emojis if e.id != emoji_id]

    async def create_sticker(self, name: str, image: str, *, description: str = "", tags: Optional[Sequence[str]] = None) -> Sticker:
        """ساخت استیکر اختصاصی — ``image`` باید data URI باشد مثل ``data:image/png;base64,...``."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        data = await self._state.http.create_guild_sticker(self.id, name, image, description=description, tags=tags)
        sticker = Sticker(data)
        self.stickers.append(sticker)
        return sticker

    async def delete_sticker(self, sticker: Union[Sticker, int, str]) -> None:
        """حذف استیکر سرور."""
        if self._state is None:
            raise RuntimeError("این شیء به کلاینت متصل نیست")
        sticker_id = sticker.id if isinstance(sticker, Sticker) else int(sticker)
        await self._state.http.delete_guild_sticker(self.id, sticker_id)
        self.stickers = [s for s in self.stickers if s.id != sticker_id]
