# -*- coding: utf-8 -*-
"""ربات پشتیبانی با DM — پیام خصوصی کاربرها را به کانال پشتیبانی می‌فرستد
و با فرمان !reply از داخل سرور جوابشان را در DM می‌دهد.

فرمان‌ها (فقط ادمین‌ها):
    !reply <user_id> <متن>    پاسخ در DM به کاربر
    !tickets                  تعداد تیکت‌های باز
"""
import os
import time

import panir

bot = panir.Client(token=os.environ["PANIR_TOKEN"])

# ==== تنظیمات ====
SUPPORT_CHANNEL_ID = 1234567890123456789   # کانالی که DMها به آن ریله می‌شوند
STAFF_IDS: set = set()                     # مثلاً {1581914389169045510}
CLOSED_AFTER = 3600                        # بعد از یک ساعت بی‌کاری، تیکت بسته شود

tickets: dict = {}  # user_id -> {"last": timestamp, "messages": count}


@bot.event
async def on_ready():
    print(f"ربات پشتیبانی روشن شد | logged in as {bot.user}")
    print("کاربرها می‌توانند به بات DM بدهند؛ پیام‌ها به کانال پشتیبانی ریله می‌شوند.")


@bot.event
async def on_message(message: panir.Message):
    # ۱) DM از کاربر → تیکت جدید/ادامهٔ تیکت
    if message.guild is None and not message.author.bot:
        user = message.author
        entry = tickets.setdefault(user.id, {"last": time.time(), "messages": 0})
        entry["last"] = time.time()
        entry["messages"] += 1

        embed = (
            panir.Embed(title="📩 تیکت جدید", description=message.content or "*(بدون متن)*", colour=panir.Colour.gold())
            .set_author(name=str(user))
            .add_field(name="شناسهٔ کاربر", value=str(user.id), inline=True)
            .add_field(name="تعداد پیام‌های این تیکت", value=str(entry["messages"]), inline=True)
        )
        await bot.send_message(SUPPORT_CHANNEL_ID, embed=embed)

        channel = message.channel or await user.create_dm()
        await channel.send("پیامت به تیم پشتیبانی رسید ✅ به‌زودی جواب می‌گیری.")
        return

    await bot.process_commands(message)


@bot.command()
async def reply(ctx: panir.Context, user_id: int = 0, *, text: str = ""):
    """پاسخ استف به یک تیکت — !reply <user_id> <متن>"""
    if STAFF_IDS and ctx.author.id not in STAFF_IDS:
        await ctx.reply("این فرمان فقط برای تیم پشتیبانی است.")
        return
    if not user_id or not text:
        await ctx.reply("شکل درست: `!reply <user_id> <متن>`")
        return

    user = await bot.fetch_user(user_id)
    await user.send(f"💬 **پشتیبانی:** {text}")
    await ctx.send(f"پاسخ به {user} فرستاده شد ✅")


@bot.command(aliases=["تیکت‌ها"])
async def tickets(ctx: panir.Context):
    """تعداد تیکت‌های فعال."""
    now = time.time()
    active = {uid: e for uid, e in tickets.items() if now - e["last"] < CLOSED_AFTER}
    lines = [f"• <@{uid}> — {e['messages']} پیام" for uid, e in list(active.items())[:10]]
    embed = panir.Embed(
        title=f"🎫 تیکت‌های فعال: {len(active)}",
        description="\n".join(lines) or "فعلاً هیچ تیکتی باز نیست.",
        colour=panir.Colour.panir(),
    )
    await ctx.send(embed=embed)


@bot.event
async def on_error(event: str, error: Exception, *args):
    print(f"خطا در رویداد {event}: {error!r}")


if __name__ == "__main__":
    bot.run()
