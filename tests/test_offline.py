# -*- coding: utf-8 -*-
"""تست‌های آفلاین panir.py — بدون شبکه، سریع و قابل اجرا در CI."""
from __future__ import annotations

import datetime as dt
import unittest

import panir
from panir import errors
from panir.models import Channel, Guild, Message, Object, User
from panir.ratelimit import route_key
from panir.utils import find, get, parse_time, resolve_emoji, snowflake_time


class TestEmbed(unittest.TestCase):
    def test_to_dict_roundtrip(self):
        e = panir.Embed(title="عنوان", description="توضیح", colour=panir.Colour.panir())
        e.add_field(name="الف", value="ب", inline=False)
        e.set_footer(text="panir.py")
        d = e.to_dict()
        self.assertEqual(d["title"], "عنوان")
        self.assertEqual(d["color"], 0xCA8A04)
        self.assertEqual(d["fields"][0]["inline"], False)
        e2 = panir.Embed.from_dict(d)
        self.assertEqual(e2.title, "عنوان")
        self.assertEqual(len(e2._fields), 1)

    def test_limits(self):
        with self.assertRaises(ValueError):
            panir.Embed(title="x" * 257).to_dict()
        e = panir.Embed()
        for i in range(25):
            e.add_field(name=str(i), value="v")
        with self.assertRaises(ValueError):
            e.add_field(name="26", value="v")

    def test_allowed_mentions(self):
        self.assertEqual(panir.AllowedMentions.none().to_dict()["parse"], [])
        am = panir.AllowedMentions(users=["1", "2"], everyone=False, roles=False, replied_user=False)
        d = am.to_dict()
        self.assertNotIn("everyone", d["parse"])
        self.assertEqual(d["users"], ["1", "2"])


class TestUtils(unittest.TestCase):
    def test_snowflake_time(self):
        t = snowflake_time(1582363136101449728)
        self.assertEqual(t.year, 2026)
        self.assertEqual(t.tzinfo, dt.timezone.utc)

    def test_resolve_emoji(self):
        self.assertEqual(resolve_emoji("👍"), "👍")
        self.assertEqual(resolve_emoji("<:caty:1582367247463088130>"), "caty:1582367247463088130")
        self.assertEqual(resolve_emoji("<a:caty:1582367247463088130>"), "caty:1582367247463088130")
        emoji = panir.Emoji({"id": "1582367247463088130", "name": "caty", "animated": True})
        self.assertEqual(resolve_emoji(emoji), "caty:1582367247463088130")
        self.assertEqual(emoji.mention, "<a:caty:1582367247463088130>")

    def test_find_get(self):
        channels = [
            Channel(None, {"id": "1", "name": "general", "type": 0}),
            Channel(None, {"id": "2", "name": "off-topic", "type": 0}),
        ]
        self.assertEqual(get(channels, name="off-topic").id, 2)
        self.assertEqual(find(lambda c: c.name == "general", channels).id, 1)
        self.assertIsNone(get(channels, name="nope"))

    def test_parse_time(self):
        self.assertEqual(parse_time("2026-12-15T12:00:00.000Z").hour, 12)
        self.assertIsNone(parse_time(None))
        self.assertIsNone(parse_time("not a date"))

    def test_route_key(self):
        k = route_key("POST", "/v1/channels/1582363136101449731/messages")
        self.assertEqual(k, "POST:v1/channels/1582363136101449731/messages")
        k2 = route_key("GET", "/v1/users/1582366702086127617")
        self.assertEqual(k2, "GET:v1/users/{id}")


class TestModels(unittest.TestCase):
    def test_user(self):
        u = User(None, {"id": "1582366702086127617", "username": "Test", "discriminator": "9864", "bot": True})
        self.assertEqual(u.id, 1582366702086127617)
        self.assertTrue(u.bot)
        self.assertEqual(str(u), "Test#9864")
        self.assertEqual(u.mention, "<@1582366702086127617>")

    def test_message(self):
        data = {
            "id": "1582373515984633856",
            "channel_id": "1582363136101449731",
            "content": "سلام",
            "author": {"id": "1582366702086127617", "username": "Test", "bot": True, "discriminator": "9864"},
            "timestamp": "2026-12-15T12:27:25.289Z",
            "type": 0,
            "embeds": [{"title": "امبد"}],
        }
        m = Message(None, data)
        self.assertEqual(m.content, "سلام")
        self.assertEqual(m.author.username, "Test")
        self.assertEqual(len(m.embeds), 1)
        self.assertEqual(m.created_at.hour, 12)

    def test_channel_props(self):
        c = Channel(None, {"id": "1582363136101449731", "name": "general", "type": 0})
        self.assertTrue(c.is_text())
        self.assertEqual(c.mention, "<#1582363136101449731>")
        v = Channel(None, {"id": "2", "name": "voice", "type": 2})
        self.assertTrue(v.is_voice())

    def test_guild(self):
        g = Guild(None, {
            "id": "1582363136101449728",
            "name": "Beta Test",
            "owner_id": "1581914389169045510",
            "channels": [{"id": "1582363136101449731", "name": "general", "type": 0}],
            "emojis": [{"id": "1582367247463088130", "name": "caty"}],
            "stickers": [{"id": "1582367399598882816", "name": "Panir"}],
            "roles": [{"id": "1582367039022956545", "name": "Test", "permissions": "8"}],
        })
        self.assertEqual(g.name, "Beta Test")
        self.assertEqual(g.get_channel(1582363136101449731).name, "general")
        self.assertEqual(g.get_role(1582367039022956545).permissions, 8)
        self.assertEqual(g.emojis[0].name, "caty")

    def test_object(self):
        o = Object("1582363136101449728")
        self.assertEqual(o.id, 1582363136101449728)
        self.assertEqual(o, Object(1582363136101449728))


class TestCommands(unittest.IsolatedAsyncioTestCase):
    def _message(self, content: str) -> Message:
        return Message(None, {
            "id": "1582373515984633856",
            "channel_id": "1582363136101449731",
            "content": content,
            "author": {"id": "1581914389169045510", "username": "Amir", "discriminator": "0001", "bot": False},
            "timestamp": "2026-12-15T12:27:25.289Z",
            "type": 0,
        })

    async def test_invoke_and_args(self):
        bot = panir.Client(token="x.y", command_prefix="!")
        called = {}

        @bot.command()
        async def hello(ctx, name: str = "دوست"):
            called["name"] = name
            called["ctx"] = ctx

        await bot.process_commands(self._message("!hello panir"))
        self.assertEqual(called.get("name"), "panir")
        self.assertIsInstance(called.get("ctx"), panir.Context)

    async def test_alias_and_int(self):
        bot = panir.Client(token="x.y", command_prefix="!")
        called = {}

        @bot.command(name="purge", aliases=["clear"])
        async def purge(ctx, count: int = 5):
            called["count"] = count
            called["via"] = ctx.invoked_with

        await bot.process_commands(self._message("!clear 3"))
        self.assertEqual(called.get("count"), 3)
        self.assertEqual(called.get("via"), "clear")

    async def test_bot_authors_skipped(self):
        bot = panir.Client(token="x.y", command_prefix="!")
        called = {}

        @bot.command()
        async def ping(ctx):
            called["hit"] = True

        msg = self._message("!ping")
        msg.author.bot = True
        await bot.process_commands(msg)
        self.assertNotIn("hit", called)

    async def test_bad_int_argument(self):
        bot = panir.Client(token="x.y", command_prefix="!")
        errors_seen = []

        @bot.command()
        async def purge(ctx, count: int = 5):
            pass

        @bot.event
        async def on_command_error(ctx, exc):
            errors_seen.append(exc)

        await bot.process_commands(self._message("!purge abc"))
        self.assertTrue(errors_seen and isinstance(errors_seen[0], panir.BadArgument))


class TestIntentsAndCommands(unittest.TestCase):
    def test_intents(self):
        i = panir.Intents(GUILD_MESSAGES=True, GUILDS=True)
        self.assertEqual(int(i), panir.Intents.GUILDS | panir.Intents.GUILD_MESSAGES)
        with self.assertRaises(ValueError):
            panir.Intents(BAD_FLAG=True)

    def test_command_conversion(self):
        bot = panir.Client(token="x.y")

        @bot.command()
        async def purge(ctx, count: int = 5):
            return count

        self.assertIn("purge", bot._commands)

    def test_errors_hierarchy(self):
        self.assertTrue(issubclass(errors.NotFound, errors.HTTPException))
        self.assertTrue(issubclass(errors.HTTPException, errors.PanirError))
        exc = errors.RateLimited(1.5, True)
        self.assertTrue(exc.is_global)
        self.assertIn("global", str(exc))

    def test_version(self):
        self.assertEqual(panir.__version__, "0.1.0")


if __name__ == "__main__":
    unittest.main()
