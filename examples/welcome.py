# -*- coding: utf-8 -*-
"""ربات خوش‌آمدگویی — پیام ورود/خروج اعضا + پیام DM خودکار.

تنظیمات را در بخش زیر عوض کن: شناسهٔ کانال خوش‌آمد و متن پیام‌ها.
"""
import os

import panir

bot = panir.Client(token=os.environ["PANIR_TOKEN"])

# ==== تنظیمات ====
WELCOME_CHANNEL_ID = 1234567890123456789   # کانالی که پیام خوش‌آمد در آن رد می‌شود
SEND_DM_GREETING = True                    # پیام خصوصی به عضو جدید هم بفرست؟
DM_TEXT = "سلام {name}! به **{guild}** خوش اومدی 🧀 فراموش کن قوانین رو بخونی."
WELCOME_TEXT = "خوش اومدی {mention} به **{guild}**! 🎉 الان {count} عضو داریم."
GOODBYE_TEXT = "{name} سرور رو ترک کرد… فعلاً 👋"


def _fmt(template: str, **kwargs) -> str:
    """جای‌گذاری سادهٔ {key} در متن‌ها."""
    out = template
    for key, value in kwargs.items():
        out = out.replace("{" + key + "}", value)
    return out


@bot.event
async def on_ready():
    print(f"خوش‌آمدگو روشن شد | logged in as {bot.user}")


@bot.event
async def on_member_join(member: panir.Member):
    """عضو جدید وارد سرور شد."""
    guild = member.guild
    print(f"+ عضو جدید: {member} در {guild}")

    if guild is None:
        return

    channel = bot.get_channel(WELCOME_CHANNEL_ID) or guild.get_channel(WELCOME_CHANNEL_ID)
    if channel is not None:
        embed = panir.Embed(
            title="عضو جدید 🎉",
            description=_fmt(
                WELCOME_TEXT,
                mention=member.mention,
                guild=str(guild),
                count=str(guild.member_count or "?"),
            ),
            colour=panir.Colour.green(),
        )
        if member.avatar:
            embed.set_thumbnail(url=f"https://app.panir.lol/avatars/{member.id}/{member.avatar}.webp")
        embed.set_footer(text=f"عضو #{guild.member_count} • {member.id}")
        await channel.send(embed=embed)

    if SEND_DM_GREETING:
        try:
            await member.send(_fmt(DM_TEXT, name=member.name, guild=str(guild)))
        except panir.Forbidden:
            print("  DM به عضو جدید بسته بود؛ رد شد.")


@bot.event
async def on_member_remove(member: panir.Member):
    """عضوی سرور را ترک کرد."""
    guild = member.guild
    if guild is None:
        return
    channel = bot.get_channel(WELCOME_CHANNEL_ID) or guild.get_channel(WELCOME_CHANNEL_ID)
    if channel is not None:
        await channel.send(_fmt(GOODBYE_TEXT, name=str(member)))


@bot.command()
async def welcome(ctx: panir.Context):
    """تست دستی پیام خوش‌آمد."""
    embed = panir.Embed(title="این بات خوش‌آمدگویی فعال است ✅", colour=panir.Colour.panir())
    await ctx.reply(embed=embed)


if __name__ == "__main__":
    bot.run()
