# -*- coding: utf-8 -*-
"""ربات نظرسنجی — ساخت نظرسنجی با واکنش و شمردن نتایج.

فرمان‌ها:
    !poll <سؤال>                    نظرسنجی 👍/👎 می‌سازد
    !pollnum گزینه۱ | گزینه۲ | ...   نظرسنجی چندگزینه‌ای با ۱️⃣ تا ۹️⃣
    !result                          روی پیام نظرسنجی ریپلای کن تا نتیجه بیاید
"""
import asyncio
import os

import panir

bot = panir.Client(token=os.environ["PANIR_TOKEN"])

NUMBER_EMOJIS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣"]


@bot.event
async def on_ready():
    print(f"ربات نظرسنجی روشن شد | logged in as {bot.user}")


@bot.command()
async def poll(ctx: panir.Context, *, question: str = ""):
    """نظرسنجی ساده با 👍 و 👎."""
    if not question:
        await ctx.reply("سؤال را بنویس: `!poll پنیر بهتره یا عسل؟`")
        return
    embed = (
        panir.Embed(title="📊 نظرسنجی", description=question, colour=panir.Colour.gold())
        .set_author(name=f"توسط {ctx.author}")
        .set_footer(text="با 👍 یا 👎 رأی بده")
    )
    message = await ctx.send(embed=embed)
    await message.add_reaction("👍")
    await message.add_reaction("👎")


@bot.command(aliases=["pollmulti"])
async def pollnum(ctx: panir.Context, *, raw: str = ""):
    """نظرسنجی چندگزینه‌ای — گزینه‌ها را با | جدا کن."""
    options = [o.strip() for o in raw.split("|") if o.strip()]
    if len(options) < 2:
        await ctx.reply("حداقل دو گزینه لازم است:\n`!pollnum پنیر | عسل | مربا`")
        return
    options = options[:9]

    body = "\n".join(f"{NUMBER_EMOJIS[i]}  {option}" for i, option in enumerate(options))
    embed = (
        panir.Embed(title="📊 نظرسنجی چندگزینه‌ای", description=body, colour=panir.Colour.panir())
        .set_author(name=f"توسط {ctx.author}")
        .set_footer(text="روی عدد گزینهٔ موردنظر رأی بده")
    )
    message = await ctx.send(embed=embed)
    for i in range(len(options)):
        await message.add_reaction(NUMBER_EMOJIS[i])
        await asyncio.sleep(0.35)  # فاصلهٔ کوتاه برای احترام به rate limit


@bot.command()
async def result(ctx: panir.Context):
    """روی پیام نظرسنجی ریپلای کن تا نتایج شمرده شود."""
    target_id = ctx.message.reference_id
    if target_id is None:
        await ctx.reply("روی پیام نظرسنجی ریپلای کن.")
        return
    message = await ctx.channel.fetch_message(target_id)
    if not message.reactions:
        await ctx.reply("هنوز هیچ رأیی نیامده 😴")
        return

    lines = []
    total = 0
    best_count = max(r.count for r in message.reactions)
    for reaction in sorted(message.reactions, key=lambda r: r.count, reverse=True):
        total += reaction.count
        bar = "█" * reaction.count + "░" * max(best_count - reaction.count, 0)
        lines.append(f"{reaction.emoji}  {bar}  **{reaction.count}**")

    embed = panir.Embed(
        title="نتایج نظرسنجی",
        description="\n".join(lines) + f"\n\nمجموع رأی‌ها: **{total}**",
        colour=panir.Colour.green(),
    )
    await ctx.reply(embed=embed)


@bot.event
async def on_reaction_add(reaction: panir.Reaction, user):
    """وقتی کسی به نظرسنجی رأی داد لاگ می‌کنیم (اختیاری)."""
    if str(reaction.emoji) in ("👍", "👎") and user and not getattr(user, "bot", False):
        print(f"رأی {reaction.emoji} از {user}")


if __name__ == "__main__":
    bot.run()
