# -*- coding: utf-8 -*-
"""مثال پایه — ربات پینگ/پونگ با on_message سفارشی + سیستم فرمان.

اگر ``on_message`` سفارشی تعریف کنی، آخرش حتماً
``await bot.process_commands(message)`` را صدا بزن تا فرمان‌ها کار کنند.
"""
import os

import panir

bot = panir.Client(token=os.environ["PANIR_TOKEN"])


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} (latency={bot.latency})")


@bot.event
async def on_message(message: panir.Message):
    if message.author.bot:
        return

    # منطق دلخواه قبل از فرمان‌ها — مثلاً واکنش به یک کلمهٔ خاص:
    if "پنیر" in (message.content or ""):
        await message.add_reaction("🧀")

    # مهم: پردازش فرمان‌ها را خودت صدا بزن
    await bot.process_commands(message)


@bot.command(aliases=["p"])
async def ping(ctx: panir.Context):
    """ساده‌ترین فرمان دنیا."""
    await ctx.reply(f"Pong! latency={bot.latency}")


@bot.command()
async def say(ctx: panir.Context, *, text: str = ""):
    """بات هر چیزی را که بنویسی تکرار می‌کند — !say سلام"""
    if text:
        await ctx.send(text)


if __name__ == "__main__":
    bot.run()
