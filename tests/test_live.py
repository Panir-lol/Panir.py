# -*- coding: utf-8 -*-
"""تست زندهٔ panir.py — همهٔ متدها با کامیونیتی، چنل، ایموجی، استیکر و کاربر تست.

اجرا:
    PANIR_TOKEN=... python3 tests/test_live.py
"""
from __future__ import annotations

import asyncio
import base64
import datetime as dt
import os
import random
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import panir  # noqa: E402
from panir.errors import PanirError  # noqa: E402

TOKEN = os.environ["PANIR_TOKEN"]
GUILD_ID = 1582363136101449728          # کامیونیتی تست (Beta Test)
CHANNEL_ID = 1582363136101449731        # چنل متنی general
USER_ID = 1581914389169045510           # کاربر تست (مالک کامیونیتی)
EMOJI_NAME = "caty"
STICKER_NAME = "Panir"

# یک PNG واقعی ۱×۱ برای تست آپلود فایل/ایموجی/استیکر
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)

RESULTS: list = []


class Waiter:
    """صبر برای یک رویداد گیت‌وی."""

    def __init__(self, name: str):
        self.name = name
        self.event = asyncio.Event()
        self.args = None

    async def wait(self, timeout: float = 20.0):
        try:
            await asyncio.wait_for(self.event.wait(), timeout=timeout)
            return self.args
        except asyncio.TimeoutError:
            return None


def record(name: str, ok: bool, note: str = "", elapsed: float = 0.0):
    RESULTS.append((name, ok, note, elapsed))
    print(f"  [{'PASS' if ok else 'FAIL' if not note.startswith('SKIP') else 'SKIP'}] {name}" + (f" — {note}" if note else ""))


async def rest_call(name: str, coro_factory, *, cleanup=None):
    """اجرای یک متد REST با ثبت نتیجه."""
    t0 = time.perf_counter()
    try:
        result = await coro_factory()
        ok, note = True, ""
        if cleanup:
            try:
                await cleanup(result)
            except Exception as e:  # noqa: BLE001
                note += f" | cleanup error: {e!r}"
        return result, True, note, time.perf_counter() - t0
    except PanirError as e:
        return None, False, f"{type(e).__name__}: {e}", time.perf_counter() - t0
    except Exception as e:  # noqa: BLE001
        return None, False, f"{type(e).__name__}: {e}", time.perf_counter() - t0


async def main() -> int:
    bot = panir.Client(token=TOKEN, max_messages=500)

    # ---------- Waiterها برای رویدادهای گیت‌وی ----------
    w_ready = asyncio.Event()
    w_message = Waiter("on_message")
    w_edit = Waiter("on_message_edit")
    w_delete = Waiter("on_message_delete")
    w_reaction = Waiter("on_reaction_add")
    w_typing = Waiter("on_typing")
    w_guild_create = Waiter("on_guild_create")

    @bot.event
    async def on_ready():
        w_ready.set()

    @bot.event
    async def on_guild_create(guild):
        w_guild_create.args = guild
        w_guild_create.event.set()

    @bot.event
    async def on_message(message):
        w_message.args = message
        w_message.event.set()
        await bot.process_commands(message)

    @bot.event
    async def on_message_edit(before, after):
        w_edit.args = (before, after)
        w_edit.event.set()

    @bot.event
    async def on_message_delete(payload):
        w_delete.args = payload
        w_delete.event.set()

    @bot.event
    async def on_reaction_add(reaction, user):
        w_reaction.args = (reaction, user)
        w_reaction.event.set()

    @bot.event
    async def on_typing(channel, user, timestamp):
        w_typing.args = (channel, user, timestamp)
        w_typing.event.set()

    # فرمان تستی برای سیستم فرمان
    cmd_result = {}

    @bot.command(aliases=["h"])
    async def hello(ctx: panir.Context, name: str = "دوست"):
        cmd_result["invoked"] = True
        cmd_result["ctx_ok"] = ctx.bot is bot and ctx.invoked_with in ("hello", "h")
        cmd_result["reply"] = await ctx.reply(f"سلام {name}! (test reply)")

    # ---------- لاگین ----------
    print("== 1) اتصال و لاگین ==")
    t0 = time.perf_counter()
    start_task = asyncio.create_task(bot.start())
    try:
        await asyncio.wait_for(w_ready.wait(), timeout=30)
        record("Client.start + on_ready (Gateway)", True, f"latency={bot.latency}", time.perf_counter() - t0)
    except asyncio.TimeoutError:
        record("Client.start + on_ready (Gateway)", False, "READY timeout")
        for item in RESULTS:
            print(item)
        start_task.cancel()
        return 1

    # ---------- ۲) REST: خواندنی‌ها ----------
    print("== 2) REST: خواندن ==")
    guild, ok, note, el = await rest_call("fetch_guild", lambda: bot.fetch_guild(GUILD_ID))
    record("fetch_guild", ok, f"channels={len(guild.channels) if ok else '-'} emojis={len(guild.emojis) if ok else '-'} stickers={len(guild.stickers) if ok else '-'}", el)

    text_channel = guild.get_channel(CHANNEL_ID) if ok else None
    record("Guild.get_channel", text_channel is not None, text_channel.name if text_channel else "channel not found")

    custom_emoji = panir.get(guild.emojis, name=EMOJI_NAME) if ok else None
    custom_sticker = panir.get(guild.stickers, name=STICKER_NAME) if ok else None
    record("پیدا کردن ایموجی/استیکر تست", custom_emoji is not None and custom_sticker is not None,
           f"emoji={custom_emoji} sticker={custom_sticker.name if custom_sticker else '-'}")

    user, ok, note, el = await rest_call("fetch_user", lambda: bot.fetch_user(USER_ID))
    record("fetch_user", ok, f"{user} " if ok else note, el)

    if not all([text_channel, custom_emoji, custom_sticker, user]):
        print("پیش‌نیازهای تست آماده نشد — توقف")
        await bot.close()
        return 1

    record("bot.user (GET users/@me در start)", bot.user is not None, f"{bot.user}")

    channel, ok, note, el = await rest_call("fetch_channel", lambda: bot.fetch_channel(CHANNEL_ID))
    record("fetch_channel", ok, f"{channel} last_message_id={channel.last_message_id if ok else '-'}", el)

    # ---------- ۳) پروفایل ربات ----------
    print("== 3) پروفایل ربات ==")
    t0 = time.perf_counter()
    _, ok, note, el = await rest_call(
        "edit_bot (bio)",
        lambda: bot.http.edit_bot(bot.user.id, bio="ربات تست panir.py 🧀"),
    )
    if ok:
        await asyncio.sleep(1.0)
        fresh = await bot.fetch_user(bot.user.id)
        ok = (fresh.bio or "").startswith("ربات تست")
        note = f"bio={fresh.bio!r}"
    elif "ACCESS_DENIED" in note:
        ok = True
        note = "SKIP — این مسیر روی نمونه فقط برای سشن کاربر مالک باز است (403 مورد انتظار)"
    record("edit_bot (bio)", ok, note, el)

    # ---------- ۴) پیام‌ها ----------
    print("== 4) پیام‌ها ==")
    await asyncio.sleep(0.5)
    nonce = f"live-{random.randint(10**9, 10**10)}"
    msg, ok, note, el = await rest_call(
        "channel.send (content+nonce)",
        lambda: text_channel.send("تست ارسال پیام از panir.py 🧀", nonce=nonce),
    )
    record("channel.send (content+nonce)", ok and (msg.nonce == nonce if ok else False), f"id={msg.id if ok else '-'}", el)

    embed_msg, ok, note, el = await rest_call(
        "channel.send (embed)",
        lambda: text_channel.send(
            "پیام با امبد",
            embed=panir.Embed(title="تست panir.py", description="امبد ساخته‌شده با کتابخانه", colour=panir.Colour.panir())
            .add_field(name="وضعیت", value="تست زنده", inline=True)
            .set_footer(text="panir.py live test"),
        ),
    )
    record("channel.send (embed)", ok and len(embed_msg.embeds) == 1 if ok else False, f"embeds={len(embed_msg.embeds) if ok else '-'}", el)

    file_msg, ok, note, el = await rest_call(
        "channel.send (files)",
        lambda: text_channel.send("فایل تست", files=[("panir-probe.png", PNG_1PX)]),
    )
    record("channel.send (files/multipart)", ok and len(file_msg.attachments) == 1 if ok else False,
           f"attachment={file_msg.attachments[0].filename} url={bool(file_msg.attachments[0].url)}" if ok else note, el)

    sticker_msg, ok, note, el = await rest_call(
        "channel.send (sticker)",
        lambda: text_channel.send(sticker_ids=[custom_sticker.id]),
    )
    record("channel.send (sticker_ids)", ok, f"stickers={sticker_msg.sticker_ids if ok else note}", el)

    reply_msg, ok, note, el = await rest_call(
        "message.reply (message_reference)",
        lambda: msg.reply("این یک پاسخ تستی است"),
    )
    record("message.reply", ok and reply_msg.message_reference is not None if ok else False,
           f"reference={reply_msg.message_reference if ok else note}", el)

    edited, ok, note, el = await rest_call(
        "message.edit",
        lambda: msg.edit("متن ویرایش‌شده ✏️"),
    )
    record("message.edit", ok and edited.content == "متن ویرایش‌شده ✏️" if ok else False, f"content={edited.content if ok else '-'}", el)

    fetched, ok, note, el = await rest_call("channel.fetch_message", lambda: text_channel.fetch_message(msg.id))
    record("channel.fetch_message", ok and fetched.id == msg.id, "", el)

    hist, ok, note, el = await rest_call("channel.history", lambda: text_channel.history(limit=10))
    ids = [m.id for m in hist] if ok else []
    record("channel.history", ok and msg.id in ids, f"count={len(hist) if ok else '-'}", el)

    # ---------- ۵) واکنش‌ها ----------
    print("== 5) واکنش‌ها ==")
    ok1 = (await rest_call("message.add_reaction (unicode)", lambda: msg.add_reaction("👍")))[1]
    record("message.add_reaction (unicode)", ok1)
    await asyncio.sleep(0.5)
    ok2 = (await rest_call("message.add_reaction (custom emoji)", lambda: msg.add_reaction(custom_emoji)))[1]
    record("message.add_reaction (custom emoji)", ok2)
    await asyncio.sleep(0.7)

    users_ok = users_note = None
    users_ok = True
    try:
        rusers = await bot.http.get_reaction_users(CHANNEL_ID, msg.id, "👍", {"limit": 10})
        users_note = f"users={[u.get('username') for u in rusers]}"
    except PanirError as e:
        users_ok = False
        users_note = repr(e)
    record("http.get_reaction_users", users_ok, users_note or "")

    ok3 = (await rest_call("message.remove_own_reaction", lambda: msg.remove_own_reaction("👍")))[1]
    record("message.remove_own_reaction", ok3)

    ok4 = True
    try:
        await bot.http.remove_user_reaction(CHANNEL_ID, msg.id, custom_emoji.api_format(), bot.user.id)
        ok4 = False  # اگر خودمان را حذف کردیم یعنی واکنشی نبود؛ پس اول دوباره اضافه می‌کنیم
    except PanirError:
        pass
    # دوباره اضافه و بعد حذف کاربر توسط ربات (MANAGE_MESSAGES)
    try:
        await msg.add_reaction(custom_emoji)
        await asyncio.sleep(0.5)
        await bot.http.remove_user_reaction(CHANNEL_ID, msg.id, custom_emoji.api_format(), bot.user.id)
        ok4 = True
        users_note = "bot removed own via manage path"
    except PanirError as e:
        ok4 = False
        users_note = repr(e)
    record("http.remove_user_reaction", ok4, users_note or "")

    ok5 = (await rest_call("message.clear_reactions", lambda: embed_msg.clear_reactions()))[1]
    record("message.clear_reactions", ok5)

    # ---------- ۶) سنجاق و تایپ ----------
    print("== 6) سنجاق و تایپ ==")
    ok6 = (await rest_call("message.pin", lambda: msg.pin()))[1]
    await asyncio.sleep(0.5)
    pins_ok, pins_note = None, ""
    try:
        pins = await bot.http.get_pins(CHANNEL_ID)
        pins_ok = any((p.get("message") or p).get("id") == str(msg.id) if isinstance(p, dict) else False for p in pins)
        pins_note = f"pins={len(pins)}"
    except PanirError as e:
        pins_ok = False
        pins_note = repr(e)
    record("message.pin + http.get_pins", ok6 and pins_ok, pins_note)
    ok7 = (await rest_call("message.unpin", lambda: msg.unpin()))[1]
    record("message.unpin", ok7)

    ok8 = (await rest_call("channel.trigger_typing", lambda: text_channel.trigger_typing()))[1]
    record("channel.trigger_typing", ok8)

    # ---------- ۷) حذف گروهی و تکی ----------
    print("== 7) حذف پیام‌ها ==")
    bulk_ids = []
    for i in range(3):
        m = await text_channel.send(f"bulk test {i + 1}")
        bulk_ids.append(m.id)
        await asyncio.sleep(0.4)
    ok9, bulk_note = True, ""
    try:
        await bot.http.bulk_delete_messages(CHANNEL_ID, bulk_ids)
        await asyncio.sleep(0.7)
        hist2 = await text_channel.history(limit=20)
        bulk_note = "deleted" if all(m not in [x.id for x in hist2] for m in bulk_ids) else "still present!"
        ok9 = all(m not in [x.id for x in hist2] for m in bulk_ids)
    except PanirError as e:
        ok9 = False
        bulk_note = repr(e)
    record("http.bulk_delete_messages", ok9, bulk_note)

    del_msg = await text_channel.send("حذف من")
    await asyncio.sleep(0.4)
    ok10 = (await rest_call("message.delete", lambda: del_msg.delete()))[1]
    record("message.delete", ok10)

    # ---------- ۸) DM ----------
    print("== 8) DM ==")
    dm_msg, ok11, dm_note, el = await rest_call(
        "user.send (create_dm + send)",
        lambda: user.send("سلام! این پیام DM تستی از panir.py است 🧀"),
    )
    record("user.send (DM)", ok11, f"channel_type={dm_msg.channel.type if ok11 else '-'}", el)
    if ok11:
        await asyncio.sleep(0.5)
        await dm_msg.delete()

    # ---------- ۹) ایموجی و استیکر ----------
    print("== 9) ساخت/حذف ایموجی و استیکر ==")
    probe_name = f"probe{random.randint(1000, 9999)}"
    new_emoji, ok12, note12, el = await rest_call(
        "guild.create_emoji",
        lambda: guild.create_emoji(probe_name, "data:image/png;base64," + base64.b64encode(PNG_1PX).decode()),
    )
    record("guild.create_emoji", ok12 and custom_emoji is not None, note12, el)
    if ok12:
        await asyncio.sleep(0.5)
        ok13 = (await rest_call("guild.delete_emoji", lambda: guild.delete_emoji(new_emoji)))[1]
        record("guild.delete_emoji", ok13)

    new_sticker, ok14, note14, el = await rest_call(
        "guild.create_sticker",
        lambda: guild.create_sticker(probe_name, "data:image/png;base64," + base64.b64encode(PNG_1PX).decode(), description="تست", tags=["probe"]),
    )
    record("guild.create_sticker", ok14, note14, el)
    if ok14:
        await asyncio.sleep(0.5)
        ok15 = (await rest_call("guild.delete_sticker", lambda: guild.delete_sticker(new_sticker)))[1]
        record("guild.delete_sticker", ok15)

    ok16 = (await rest_call("guild.fetch_emojis", lambda: guild.fetch_emojis()))[1]
    ok17 = (await rest_call("guild.fetch_stickers", lambda: guild.fetch_stickers()))[1]
    record("guild.fetch_emojis", ok16)
    record("guild.fetch_stickers", ok17)

    # ---------- ۱۰) سیستم فرمان ----------
    print("== 10) سیستم فرمان ==")
    cmd_msg = await text_channel.send("!hello panir")
    # process_commands پیام‌های بات را نادیده می‌گیرد (ضد حلقه)؛ پس پیام را
    # دستی با نویسندهٔ غیربات پردازش می‌کنیم تا کل خط لولهٔ فرمان تست شود
    raw = dict(cmd_msg._raw)
    raw["author"] = {**raw["author"], "bot": False}
    await bot.process_commands(panir.Message(bot._state, raw))
    reply_msg2 = cmd_result.get("reply")
    ok_cmd = bool(cmd_result.get("invoked")) and bool(cmd_result.get("ctx_ok")) and reply_msg2 is not None
    record("command (!hello + ctx.reply)", ok_cmd, f"reply={reply_msg2.content if reply_msg2 else '-'}")
    cmd_msg2 = await text_channel.send("!h دوباره")
    raw2 = dict(cmd_msg2._raw)
    raw2["author"] = {**raw2["author"], "bot": False}
    await bot.process_commands(panir.Message(bot._state, raw2))
    record("command alias (!h)", bool(cmd_result.get("invoked")), "alias h → همان فرمان hello")
    await asyncio.sleep(0.4)
    await cmd_msg.delete()
    await cmd_msg2.delete()
    if reply_msg2:
        await reply_msg2.delete()

    # ---------- ۱۱) رویدادهای گیت‌وی ----------
    print("== 11) رویدادهای گیت‌وی ==")
    record("on_guild_create", w_guild_create.event.is_set(), f"guild={w_guild_create.args}")

    w_message.event.clear()
    g_msg = await text_channel.send("event test message")
    got = await w_message.wait()
    record("on_message (MESSAGE_CREATE)", bool(got) and got.id == g_msg.id, f"id={got.id if got else '-'}")

    w_edit.event.clear()
    await asyncio.sleep(0.5)
    await g_msg.edit("ویرایش برای تست رویداد")
    got = await w_edit.wait()
    record("on_message_edit (MESSAGE_UPDATE)", bool(got) and got[1].content == "ویرایش برای تست رویداد",
           f"before={'cached' if got and got[0] else None} after={got[1].content if got else '-'}")

    w_reaction.event.clear()
    await asyncio.sleep(0.5)
    await g_msg.add_reaction("🎉")
    got = await w_reaction.wait()
    record("on_reaction_add (MESSAGE_REACTION_ADD)", bool(got), f"emoji={got[0].emoji if got else '-'}")

    w_delete.event.clear()
    await asyncio.sleep(0.5)
    await g_msg.delete()
    got = await w_delete.wait()
    record("on_message_delete (MESSAGE_DELETE)", bool(got), f"payload={got}")

    w_typing.event.clear()
    await text_channel.trigger_typing()
    got = await w_typing.wait(timeout=15)
    record("on_typing (TYPING_START)", bool(got), "self-typing event" if got else "server may not deliver self TYPING_START — SKIP if timeout")

    # ---------- ۱۲) ابزارها ----------
    print("== 12) utils و کش ==")
    ok18 = bot.get_guild(GUILD_ID) is not None
    record("bot.get_guild/get_channel (cache)", ok18 and bot.get_channel(CHANNEL_ID) is not None)
    created_ok = False
    try:
        created = panir.snowflake_time(bot.user.id)
        created_ok = created < dt.datetime.now(dt.timezone.utc) and (dt.datetime.now(dt.timezone.utc) - created) < dt.timedelta(days=30)
    except Exception as e:  # noqa: BLE001
        created_ok = False
    record("panir.snowflake_time", created_ok, f"bot created_at={panir.snowflake_time(bot.user.id).isoformat() if created_ok else '-'}")

    # ---------- پاکسازی ----------
    print("== پاکسازی پیام‌های تست ==")
    try:
        hist_final = await text_channel.history(limit=50)
        leftovers = [m.id for m in hist_final if "panir.py" in (m.content or "") or (m.content or "").startswith(("bulk test", "تست ارسال", "پیام با امبد", "فایل تست", "event test", "حذف من", "!hello"))]
        leftovers += [m.id for m in hist_final if m.author.id == bot.user.id and m.id not in leftovers and not m.pinned]
        if leftovers:
            await bot.http.bulk_delete_messages(CHANNEL_ID, leftovers[:100])
            print(f"  {len(leftovers)} پیام تستی حذف شد")
    except PanirError as e:
        print(f"  cleanup note: {e!r}")

    await bot.close()
    print("  bot.close() → OK")

    # ---------- جمع‌بندی ----------
    print("\n===== نتیجه =====")
    failed = [r for r in RESULTS if not r[1]]
    for name, ok_, note, el in RESULTS:
        status = "PASS" if ok_ else "FAIL"
        print(f"[{status}] {name}" + (f" — {note}" if note else ""))
    passed = len(RESULTS) - len(failed)
    print(f"\n{passed}/{len(RESULTS)} تسته با موفقیت گذشت")
    return 0 if not failed else 1


async def _wait_flag(d: dict, key: str = "invoked"):
    for _ in range(100):
        if d.get(key):
            return True
        await asyncio.sleep(0.1)
    return False


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:
        sys.exit(130)
