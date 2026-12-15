# -*- coding: utf-8 -*-
"""ربات پاسخگوی خودکار — واکنش به کلمه‌های کلیدی، جواب خودکار و شمارنده.

ویژگی‌ها:
    • واکنش خودکار به پیام‌هایی که «پنیر» دارند
    • جواب خودکار به سؤال‌های رایج (مثل «سلام» و «قیمت»)
    • آمار زندهٔ پیام‌ها با فرمان !stats
    • پاک‌سازی خودکار پیام‌های تکراری (اسپم ساده)
"""
import os
import time
from collections import defaultdict

import panir

bot = panir.Client(token=os.environ["PANIR_TOKEN"], max_messages=2000)

# ==== تنظیمات ====
AUTO_REACTIONS = {"پنیر": "🧀", "خوبی": "❤"}
AUTO_RESPONSES = {
    "سلام": "سلام! خوش آمدی 👋",
    "قیمت": "قیمت‌ها را می‌توانی در کانال #shop ببینی 🛒",
}
SPAM_WINDOW = 5.0      # ثانیه
SPAM_LIMIT = 5         # بیش از این تعداد پیام در بازهٔ بالا = اسپم

message_times: defaultdict = defaultdict(list)
stats = {"messages": 0, "auto_replies": 0, "spam_removed": 0}


@bot.event
async def on_ready():
    print(f"پاسخگوی خودکار روشن شد | logged in as {bot.user}")


@bot.event
async def on_message(message: panir.Message):
    if message.author.bot or message.guild is None:
        return

    stats["messages"] += 1
    content = message.content or ""

    # --- واکنش خودکار به کلمه‌های کلیدی ---
    for keyword, emoji in AUTO_REACTIONS.items():
        if keyword in content:
            await message.add_reaction(emoji)

    # --- جواب خودکار ---
    for keyword, response in AUTO_RESPONSES.items():
        if keyword in content:
            await message.reply(response)
            stats["auto_replies"] += 1
            break

    # --- ضد اسپم ساده: پیام‌های سریع پشت‌سرهم ---
    now = time.time()
    times = message_times[message.author.id]
    times.append(now)
    message_times[message.author.id] = [t for t in times if now - t < SPAM_WINDOW]
    if len(message_times[message.author.id]) > SPAM_LIMIT:
        try:
            await message.delete()
            stats["spam_removed"] += 1
            await message.channel.send(
                f"{message.author.mention} آرام‌تر! پیام‌های پشت‌سرهم حذف می‌شوند.",
            )
        except panir.Forbidden:
            pass  # اجازهٔ حذف نداریم
        return

    await bot.process_commands(message)


@bot.command(aliases=["آمار"])
async def stats(ctx: panir.Context):
    """آمار زندهٔ ربات."""
    embed = (
        panir.Embed(title="📈 آمار ربات", colour=panir.Colour.panir())
        .add_field(name="پیام‌های پردازش‌شده", value=str(stats["messages"]), inline=True)
        .add_field(name="جواب‌های خودکار", value=str(stats["auto_replies"]), inline=True)
        .add_field(name="اسپم حذف‌شده", value=str(stats["spam_removed"]), inline=True)
        .add_field(name="تأخیر Gateway", value=f"{(bot.latency or 0) * 1000:.0f} ms", inline=True)
        .add_field(name="سرورها", value=str(len(bot.guilds)), inline=True)
        .set_footer(text="panir.py")
    )
    await ctx.reply(embed=embed)


@bot.command()
async def learn(ctx: panir.Context, keyword: str = "", *, response: str = ""):
    """آموزش جواب خودکار جدید در همین لحظه — !learn بای بای خدانگهدار"""
    if not keyword or not response:
        await ctx.reply("شکل درست: `!learn <کلمه> <جواب>`")
        return
    AUTO_RESPONSES[keyword] = response
    await ctx.reply(f"یاد گرفتم! از این به بعد روی «{keyword}» جواب می‌دهم ✅")


if __name__ == "__main__":
    bot.run()
