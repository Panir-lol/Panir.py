# panir.py

**کتابخانهٔ مدرن، async و کاملاً type-hint دار برای ساخت ربات‌های [پنیر](https://app.panir.lol)**

`panir.py` همهٔ کارهای سخت را خودش انجام می‌دهد — احراز هویت، اتصال Gateway با Heartbeat و Resume خودکار، صف‌بندی Rate Limit و مدیریت 429 — و تو فقط رباتت را می‌نویسی.

- **async تمام‌عیار** بر پایهٔ `aiohttp`
- **پشتیبانی کامل IDE** — همهٔ کلاس‌ها و متدها type hint و docstring دارند (`py.typed` دارد)
- **Gateway آماده** — Identify، Heartbeat، Resume، Reconnect و شاردینگ
- **همهٔ متدهای REST** — پیام، امبد، واکنش‌ها، تایپ، سنجاق، حذف گروهی، DM، ایموجی، استیکر، پروفایل ربات و…
- **سیستم فرمان داخلی** مثل سبک کتابخانه‌های معروف
- **Rate Limit هوشمند** — احترام دقیق به `retry_after`، صف بر اساس باکت، محدودیت سراسری

## نصب

```bash
pip install panir.py
```

## شروع سریع

```python
import panir

bot = panir.Client(token="YOUR_BOT_TOKEN")

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} | latency={bot.latency}")

@bot.event
async def on_message(message: panir.Message):
    if message.author.bot:
        return
    if message.content == "!ping":
        await message.reply("Pong! 🧀")

bot.run()
```

همین! ربات متصل می‌شود، قلب می‌زند، اگر قطع شد دوباره وصل می‌شود و پیام‌ها را می‌گیرد.

## ربات‌های آماده 🤖

در پوشهٔ [examples](examples/) چند ربات کامل و قابل‌اجرا هست — هر کدام را کپی کن، توکن بده و اجرا:

- [ping.py](examples/ping.py) — حداقل ربات + سیستم فرمان
- [embeds.py](examples/embeds.py) — امبد، فایل، استیکر و ایموجی
- [auto_responder.py](examples/auto_responder.py) — جواب خودکار، ضد اسپم، آمار
- [poll.py](examples/poll.py) — نظرسنجی با واکنش و شمردن نتیجه
- [welcome.py](examples/welcome.py) — خوش‌آمدگویی به اعضا + پیام DM
- [moderation.py](examples/moderation.py) — پاک‌سازی، حذف، سنجاق، userinfo
- [support_dm.py](examples/support_dm.py) — تیکت پشتیبانی با DM

ساختار پروژه: `panir/` هستهٔ کتابخانه • `examples/` ربات‌های آماده • `tests/` تست‌ها (تست زنده فقط با متغیر محیطی `PANIR_TOKEN` اجرا می‌شود).

## فرمان‌ها

```python
import panir

bot = panir.Client(token="YOUR_BOT_TOKEN")

@bot.command()
async def hello(ctx: panir.Context, name: str = "دوست"):
    await ctx.reply(f"سلام {name}! 👋")

@bot.command(name="purge", aliases=["clear"])
async def purge(ctx: panir.Context, count: int = 5):
    await ctx.send(f"باید {count} پیام پاک می‌کردم… هنوز پیاده‌سازی نشده 😅")

bot.run()
```

اگر `on_message` سفارشی نوشتی، آخرش `await bot.process_commands(message)` را صدا بزن.

## امبد و فایل

```python
import panir

embed = panir.Embed(
    title="نسخهٔ ۲.۴ منتشر شد",
    description="خلاصهٔ تغییرات این نسخه…",
    colour=panir.Colour.panir(),
).add_field(name="حجم", value="42 MB", inline=True)

await channel.send("به‌روزرسانی جدید!", embed=embed)
await channel.send("گزارش دمو", files=[("demo.txt", b"payload...")])
```

## ایموجی، استیکر و واکنش

```python
guild = bot.get_guild(1582363136101449728)
emoji = panir.get(guild.emojis, name="caty")
sticker = panir.get(guild.stickers, name="Panir")

await message.add_reaction(emoji)          # ایموجی اختصاصی
await message.add_reaction("👍")            # یونیکد
await channel.send(sticker_ids=[sticker.id])  # استیکر در پیام
```

## DM و تایپ

```python
user = await bot.fetch_user(1581914389169045510)
await user.send("سلام از طرف ربات! 🧀")

await channel.trigger_typing()  # «در حال تایپ…»
```

## شاردینگ و کم‌کردن ترافیک

```python
bot = panir.Client(
    token="YOUR_BOT_TOKEN",
    shard=[0, 2],                            # شارد ۱ از ۲
    ignored_events=["PRESENCE_UPDATE"],      # رویدادهای ناخواسته را قطع کن
)
```

> نکته: پنیر Gateway Intents ندارد؛ پارامتر `intents` فقط برای سازگاری نگه داشته شده و نادیده گرفته می‌شود.

## مدیریت خطا

```python
from panir.errors import NotFound, Forbidden, RateLimited

try:
    await bot.fetch_channel(0)
except NotFound:
    ...
except Forbidden:
    ...
```

همهٔ خطاها از `panir.PanirError` ارث می‌برند.

## متدهای REST کامل

| کار | متد |
| --- | --- |
| ارسال پیام | `channel.send(...)` یا `bot.send_message(channel_id, ...)` |
| ویرایش / حذف | `message.edit(...)`, `message.delete()` |
| پاسخ (reply) | `message.reply(...)`, `channel.send(..., reference=msg)` |
| حذف گروهی | `bot.http.bulk_delete_messages(channel_id, ids)` |
| تاریخچه | `channel.history(limit=50)` |
| واکنش‌ها | `message.add_reaction/remove_own_reaction/clear_reactions` |
| سنجاق | `message.pin()`, `message.unpin()`, `bot.http.get_pins(cid)` |
| تایپ | `channel.trigger_typing()` |
| DM | `user.send(...)`, `bot.create_dm(user_id)` |
| سرور | `bot.fetch_guild(gid)`, `bot.guilds` |
| ایموجی/استیکر | `guild.emojis`, `guild.stickers`, `guild.create_emoji/delete_emoji`, `guild.create_sticker/delete_sticker` |
| پروفایل ربات | `bot.http.edit_bot(app_id, username=..., bio=..., avatar=...)` |
| مسیر دلخواه | `await bot.http.request("GET", "/v1/...")` |

## پیش‌نیازها

- پایتون ۳.۹ به بالا
- یک توکن بات — [ساخت ربات در پنیر](https://app.panir.lol)

## مجوز

MIT — فایل [LICENSE](LICENSE)
