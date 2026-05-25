import os
import json
import asyncio
from pathlib import Path
from typing import Dict, Optional

import discord
from discord.ext import commands
from dotenv import load_dotenv
from deep_translator import GoogleTranslator
from langdetect import detect, LangDetectException

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = os.getenv("PREFIX", "!")

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

USER_LANG_FILE = DATA_DIR / "user_languages.json"
CHANNEL_FILE = DATA_DIR / "enabled_channels.json"
SETTINGS_FILE = DATA_DIR / "settings.json"

SUPPORTED_LANGS = {
    "de": "german",
    "en": "english",
    "fr": "french",
    "pl": "polish",
    "german": "de",
    "deutsch": "de",
    "english": "en",
    "englisch": "en",
    "french": "fr",
    "französisch": "fr",
    "franzoesisch": "fr",
    "polish": "pl",
    "polnisch": "pl",
}

LANG_NAMES = {
    "de": "Deutsch",
    "en": "English",
    "fr": "Français",
    "pl": "Polski",
}


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path: Path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


user_languages: Dict[str, str] = load_json(USER_LANG_FILE, {})
enabled_channels = set(load_json(CHANNEL_FILE, []))
settings = load_json(SETTINGS_FILE, {"delete_original": False})


intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.members = False

bot = commands.Bot(command_prefix=PREFIX, intents=intents)


def normalize_lang(value: str) -> Optional[str]:
    value = value.lower().strip()
    return SUPPORTED_LANGS.get(value)


def detect_language(text: str) -> Optional[str]:
    try:
        lang = detect(text)
        if lang in {"de", "en", "fr", "pl"}:
            return lang
        return lang
    except LangDetectException:
        return None


async def translate_text(text: str, target_lang: str, source_lang: str = "auto") -> Optional[str]:
    try:
        # deep-translator is sync, so run it away from Discord event loop.
        return await asyncio.to_thread(
            GoogleTranslator(source=source_lang, target=target_lang).translate,
            text,
        )
    except Exception as exc:
        print(f"Translation error: {exc}")
        return None


async def get_or_create_webhook(channel: discord.TextChannel) -> Optional[discord.Webhook]:
    webhooks = await channel.webhooks()
    for wh in webhooks:
        if wh.name == "Inline Translator":
            return wh

    try:
        return await channel.create_webhook(name="Inline Translator")
    except discord.Forbidden:
        return None


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} ({bot.user.id})")
    print("Translator bot ready.")


@bot.command(name="lang")
async def set_language(ctx: commands.Context, lang: str):
    normalized = normalize_lang(lang)
    if not normalized:
        await ctx.reply("Bitte nutze: `!lang de`, `!lang en`, `!lang fr` oder `!lang pl`")
        return

    user_languages[str(ctx.author.id)] = normalized
    save_json(USER_LANG_FILE, user_languages)
    await ctx.reply(f"✅ Deine Lesesprache ist jetzt **{LANG_NAMES[normalized]}**.")


@bot.command(name="mylang")
async def my_language(ctx: commands.Context):
    lang = user_languages.get(str(ctx.author.id))
    if not lang:
        await ctx.reply("Du hast noch keine Sprache gesetzt. Beispiel: `!lang de`")
        return
    await ctx.reply(f"Deine Lesesprache ist **{LANG_NAMES[lang]}**.")


@bot.command(name="translate_on")
@commands.has_permissions(manage_guild=True)
async def translate_on(ctx: commands.Context):
    enabled_channels.add(ctx.channel.id)
    save_json(CHANNEL_FILE, list(enabled_channels))
    await ctx.reply("✅ Auto-Translation ist in diesem Channel aktiviert.")


@bot.command(name="translate_off")
@commands.has_permissions(manage_guild=True)
async def translate_off(ctx: commands.Context):
    enabled_channels.discard(ctx.channel.id)
    save_json(CHANNEL_FILE, list(enabled_channels))
    await ctx.reply("✅ Auto-Translation ist in diesem Channel deaktiviert.")


@bot.command(name="delete_original")
@commands.has_permissions(manage_guild=True)
async def delete_original(ctx: commands.Context, mode: str):
    mode = mode.lower().strip()
    if mode not in {"on", "off"}:
        await ctx.reply("Nutze: `!delete_original on` oder `!delete_original off`")
        return

    settings["delete_original"] = mode == "on"
    save_json(SETTINGS_FILE, settings)
    await ctx.reply(f"✅ Originalnachrichten löschen: **{mode}**")


@bot.command(name="translator_help")
async def translator_help(ctx: commands.Context):
    await ctx.reply(
        "**Translator Commands**\n"
        "`!lang de` / `!lang en` / `!lang fr` / `!lang pl` — Lesesprache setzen\n"
        "`!mylang` — eigene Sprache anzeigen\n"
        "`!translate_on` — Channel aktivieren, Admin only\n"
        "`!translate_off` — Channel deaktivieren, Admin only\n"
        "`!delete_original on/off` — Original löschen, Admin only"
    )


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot or not message.guild:
        return

    # Let commands work first.
    if message.content.startswith(PREFIX):
        await bot.process_commands(message)
        return

    if message.channel.id not in enabled_channels:
        return

    if not message.content.strip():
        return

    source_lang = detect_language(message.content)
    if not source_lang:
        return

    # Unique target languages from registered users in this guild/channel.
    target_langs = set()
    for member in message.channel.members:
        if member.bot:
            continue
        lang = user_languages.get(str(member.id))
        if lang and lang != source_lang:
            target_langs.add(lang)

    if not target_langs:
        return

    webhook = await get_or_create_webhook(message.channel)
    if webhook is None:
        await message.channel.send("⚠️ Mir fehlt `Manage Webhooks`.")
        return

    for target in sorted(target_langs):
        translated = await translate_text(message.content, target, "auto")
        if not translated:
            continue

        # Avoid reposting if translation is effectively same.
        if translated.strip().lower() == message.content.strip().lower():
            continue

        display_name = f"{message.author.display_name} [{target.upper()}]"
        avatar_url = message.author.display_avatar.url

        await webhook.send(
            content=translated,
            username=display_name[:80],
            avatar_url=avatar_url,
            allowed_mentions=discord.AllowedMentions.none(),
        )

    if settings.get("delete_original"):
        try:
            await message.delete()
        except discord.Forbidden:
            pass


if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN fehlt. Bitte .env Datei erstellen.")

bot.run(TOKEN)
