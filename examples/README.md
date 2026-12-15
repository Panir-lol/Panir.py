# نمونه‌های آمادهٔ panir.py 🧀

هر فایل یک ربات کامل و قابل‌اجراست. فقط کافیست:

```bash
export PANIR_TOKEN="توکن بات خودت"
python3 examples/ping.py
```

| فایل | چه چیزی یاد می‌گیری | سطح |
| --- | --- | --- |
| [ping.py](ping.py) | حداقل ربات دنیا — رویداد `on_message` + سیستم فرمان + `process_commands` | 🟢 مبتدی |
| [embeds.py](embeds.py) | امبد، آپلود فایل، استیکر و ایموجی اختصاصی | 🟢 مبتدی |
| [auto_responder.py](auto_responder.py) | جواب خودکار کلمه‌کلیدی، واکنش خودکار، ضد اسپم و آمار زنده | 🟡 متوسط |
| [poll.py](poll.py) | نظرسنجی با واکنش 👍👎 و چندگزینه‌ای ۱️⃣…۹️⃣ + شمردن نتیجه | 🟡 متوسط |
| [welcome.py](welcome.py) | خوش‌آمد/خداحافظی اعضا با `on_member_join/remove` + پیام DM | 🟡 متوسط |
| [moderation.py](moderation.py) | حذف گروهی، حذف تک‌پیام، سنجاق و `userinfo` | 🟠 متوسط رو به بالا |
| [support_dm.py](support_dm.py) | تیکت پشتیبانی با DM — ریلهٔ پیام خصوصی به کانال و پاسخ استف | 🟠 متوسط رو به بالا |

## نکته‌های مهم

- **توکن هرگز در کد نباشد** — همهٔ مثال‌ها از متغیر محیطی `PANIR_TOKEN` می‌خوانند.
- اگر `on_message` سفارشی نوشتی، آخرش `await bot.process_commands(message)` را صدا بزن؛
  وگرنه فرمان‌ها اجرا نمی‌شوند.
- شناسه‌های کانال (مثل `WELCOME_CHANNEL_ID`) را با شناسهٔ کانال‌های سرور خودت عوض کن.
- خطاهای رایج: `panir.Forbidden` (دسترسی ندارد)، `panir.NotFound` (چیز پیدا نشد)،
  `panir.RateLimited` (نرخ ارسال) — همه از `panir.PanirError` ارث می‌برند.

## الگوی پایهٔ هر ربات

```python
import panir

bot = panir.Client(token="TOKEN")

@bot.event
async def on_ready():
    print("آماده!", bot.user)

@bot.command()
async def hello(ctx: panir.Context):
    await ctx.reply(f"سلام {ctx.author.mention}!")

bot.run()
```
