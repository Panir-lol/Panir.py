# -*- coding: utf-8 -*-
"""مثال امبد، فایل، استیکر و ایموجی."""
import os

import panir

bot = panir.Client(token=os.environ["PANIR_TOKEN"])


@bot.event
async def on_message(message: panir.Message):
    if message.author.bot:
        return
    channel = message.channel

    if message.content == "!embed":
        embed = (
            panir.Embed(title="گزارش روزانه", description="خلاصهٔ فعالیت امروز", colour=panir.Colour.panir())
            .add_field(name="کاربران", value="۱٬۲۴۰", inline=True)
            .add_field(name="پیام‌ها", value="۸٬۹۰۰", inline=True)
            .set_footer(text="panir.py")
        )
        await channel.send(embed=embed)

    elif message.content == "!file":
        await channel.send("گزارش دمو:", files=[("demo.txt", "این یک فایل آزمایشی است.".encode())])

    elif message.content == "!react":
        await message.add_reaction("👍")
        guild = message.guild
        if guild:
            emoji = panir.get(guild.emojis, name="caty")
            if emoji:
                await message.add_reaction(emoji)

    elif message.content == "!sticker":
        guild = message.guild
        if guild:
            sticker = panir.get(guild.stickers, name="Panir")
            if sticker:
                await channel.send(sticker_ids=[sticker.id])


if __name__ == "__main__":
    bot.run()
