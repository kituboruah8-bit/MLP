"""
╔══════════════════════════════════════════════════════════════════════════════╗
║            PHONE TRACKER DISCORD BOT - PRIVATE USE ONLY                     ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import os
import sys
import asyncio
import logging
from datetime import datetime

os.makedirs("data", exist_ok=True)

import discord
from discord.ext import commands, tasks
import aiosqlite

# Logging Setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    handlers=[
        logging.FileHandler("data/bot.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("PHONE_TRACKER")

# Bot Intents
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

class PhoneTrackerBot(commands.Bot):
    def __init__(self):
        super().__init__(
            command_prefix="!",
            intents=intents,
            owner_ids=set(map(int, os.getenv("OWNER_IDS", "0").split(",")))
        )

    async def setup_hook(self):
        await self.load_extension("cogs.phone_tracker")
        logger.info("✅ Phone Tracker module loaded")

    async def on_ready(self):
        logger.info(f"✅ Bot online as {self.user}")
        logger.info(f"✅ Connected to {len(self.guilds)} guilds")


if __name__ == "__main__":
    bot = PhoneTrackerBot()
    TOKEN = os.getenv("DISCORD_BOT_TOKEN")
    if not TOKEN:
        logger.critical("❌ DISCORD_BOT_TOKEN environment variable not set")
        sys.exit(1)
    bot.run(TOKEN)