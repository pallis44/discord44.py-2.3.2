import os
import datetime
import logging
import zoneinfo
import discord
from discord.ext import tasks, commands

# Configure logging
logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

# Use environment variables for safety
TOKEN = os.environ.get("DISCORD_TOKEN")
# Optional: specify a channel ID directly. If not set, the bot will look for a channel named 'off-topic'.
CHANNEL_ID = int(os.environ.get("DISCORD_CHANNEL_ID", "0"))
# The channel name the bot should operate in when CHANNEL_ID is not provided
CHANNEL_NAME = os.environ.get("DISCORD_CHANNEL_NAME", "off-topic")

# Optional timezone name (IANA), e.g. "UTC", "Europe/London", "America/New_York"
TZ_NAME = os.environ.get("TZ", None)
TZ = zoneinfo.ZoneInfo(TZ_NAME) if TZ_NAME else None

if not TOKEN:
    raise SystemExit("DISCORD_TOKEN environment variable must be set before running this bot.")

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

# track last minute we sent to avoid duplicates
last_sent = None  # tuple (year, month, day, hour, minute)

async def resolve_channel():
    """Return a channel object. Prefer CHANNEL_ID if provided, otherwise find by name across guilds."""
    global CHANNEL_ID
    if CHANNEL_ID:
        try:
            return await bot.fetch_channel(CHANNEL_ID)
        except Exception:
            log.exception("Failed to fetch channel by ID %s", CHANNEL_ID)
            return None

    # Search for a text channel named CHANNEL_NAME across all guilds
    for channel in bot.get_all_channels():
        # channel.type is an Enum in discord.py; check name for compatibility
        ch_type = getattr(channel, "type", None)
        if channel.name == CHANNEL_NAME and getattr(ch_type, "name", None) == "text":
            return channel
    # fallback: return first channel with matching name even if type attribute differs
    for channel in bot.get_all_channels():
        if channel.name == CHANNEL_NAME:
            return channel
    return None

@bot.event
async def on_ready():
    log.info("Logged in as %s (tz=%s)", bot.user, TZ_NAME or 'system local')
    check_time.start()

@tasks.loop(seconds=5)
async def check_time():
    """Check the current time and send '44' at :14 and :44 exactly once per target minute."""
    global last_sent
    now = datetime.datetime.now(TZ) if TZ else datetime.datetime.now()
    if now.minute in (14, 44):
        current_key = (now.year, now.month, now.day, now.hour, now.minute)
        if last_sent == current_key:
            return
        try:
            channel = await resolve_channel()
            if channel is None:
                log.warning("Target channel not found (id=%s, name=%s).", CHANNEL_ID or None, CHANNEL_NAME)
                return
            await channel.send("44")
            log.info("Sent '44' to #%s at %s", getattr(channel, 'name', str(CHANNEL_ID)), now.isoformat())
            last_sent = current_key
        except Exception:
            log.exception("Failed to send message")

if __name__ == '__main__':
    try:
        bot.run(TOKEN)
    except KeyboardInterrupt:
        log.info("Shutting down")