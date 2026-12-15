# -*- coding: utf-8 -*-
"""ربات مدیریت — پاک‌سازی پیام، حذف، سنجاق و اطلاعات کاربر.

فرمان‌ها:
    !clear <تعداد>        حذف گروهی پیام‌های اخیر (۲ تا ۱۰۰)
    !del                  حذف پیامی که به آن ریپلای کرده‌ای
    !pin / !unpin         سنجاق/حذف سنجاق پیام ریپلای‌شده
    !userinfo             امبد اطلاعات کاربری که منشن یا ریپلای شده
"""
import os
from typing import Set

import panir

bot = panir.Client(token=os.environ["PANIR_TOKEN"])

# ==== تنظیمات ====
OWNER_IDS: Set[int] = set()   # مثلاً {1581914389169045510} — خالی یعنی همه دسترسی دارند


def has_access(user_id: int) -> bool:
    return not OWNER_IDS or user_id in OWNER_IDS


@bot.event
async def on_ready():
    print(f"ربات مدیریت روشن شد | logged in as {bot.user}")


@bot.command(name="clear", aliases=["purge", "پاک"])
async def clear(ctx: panir.Context, count: int = 5):
    """حذف گروهی آخرین پیام‌ها."""
    if not has_access(ctx.author.id):
        await ctx.reply("اجازهٔ استفاده از این فرمان را نداری.")
        return
    if not 2 <= count <= 100:
        await ctx.reply("تعداد باید بین ۲ تا ۱۰۰ باشد.")
        return

    # تاریخچه را می‌خوانیم و پیام‌های بات‌ها را حذف می‌کنیم
    messages = await ctx.channel.history(limit=count + 10)
    ids = [m.id for m in messages if not m.pinned][:count]
    if len(ids) < 2:
        await ctx.reply("حداقل ۲ پیام قابل حذف پیدا نشد.")
        return
    await bot.http.bulk_delete_messages(ctx.channel.id, ids)
    await ctx.send(f"🧹 {len(ids)} پیام پاک شد.")


@bot.command()
async def dele(ctx: panir.Context):
    """حذف پیام ریپلای‌شده (یا خود پیام فرمان)."""
    if not has_access(ctx.author.id):
        return
    target_id = ctx.message.reference_id
    if target_id is None:
        await ctx.reply("روی پیام موردنظر ریپلای کن بعد `!dele` بزن.")
        return
    msg = await ctx.channel.fetch_message(target_id)
    await msg.delete()
    if ctx.message.id != target_id:
        await ctx.message.delete()


@bot.command(aliases=["pin"])
async def sejenak(ctx: panir.Context):
    """سنجاق کردن پیام ریپلای‌شده."""
    target_id = ctx.message.reference_id
    if target_id is None:
        await ctx.reply("روی پیام موردنظر ریپلای کن.")
        return
    await bot.http.pin_message(ctx.channel.id, target_id)
    await ctx.send("📌 سنجاق شد.")


@bot.command()
async def unpin(ctx: panir.Context):
    """حذف سنجاق پیام ریپلای‌شده."""
    target_id = ctx.message.reference_id
    if target_id is None:
        await ctx.reply("روی پیام موردنظر ریپلای کن.")
        return
    await bot.http.unpin_message(ctx.channel.id, target_id)
    await ctx.send("سنجاق برداشته شد.")


@bot.command(aliases=["user"])
async def userinfo(ctx: panir.Context):
    """امبد اطلاعات کاربر — با منشن یا ریپلای."""
    target = None
    if ctx.message.mentions:
        target = ctx.message.mentions[0]
    elif ctx.message.reference_id:
        ref = await ctx.channel.fetch_message(ctx.message.reference_id)
        target = ref.author
    else:
        target = ctx.author

    user = await bot.fetch_user(target.id)
    embed = (
        panir.Embed(title=str(user), description=user.bio or "بدون بایو", colour=panir.Colour.blue())
        .set_author(name=f"اطلاعات کاربر • {user.id}")
        .add_field(name="نام نمایشی", value=user.name, inline=True)
        .add_field(name="بات؟", value="بله 🤖" if user.bot else "نه", inline=True)
        .add_field(name="ساخت اکانت", value=f"<t:{int(user.created_at.timestamp())}>", inline=True)
    )
    await ctx.reply(embed=embed)


@bot.event
async def on_command_error(ctx: panir.Context, error: Exception):
    if isinstance(error, panir.BadArgument):
        await ctx.reply("آرگومان نامعتبر بود!")
    elif isinstance(error, panir.NotFound):
        await ctx.reply("چیزی که خواستی پیدا نشد (شاید حذف شده باشد).")
    else:
        await ctx.reply(f"خطا: {type(error).__name__}")


if __name__ == "__main__":
    bot.run()
