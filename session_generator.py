"""Interactive user login. Writes channel_scraper.session in this folder.

Reads API_ID and API_HASH from .env in the current directory:
    API_ID=123456
    API_HASH=your_hash

Run from the TG MEM BOT directory:
    python session_gen.py
"""
import asyncio
import os
from telethon import TelegramClient

SESSION_NAME = "channel_scraper"


def load_dotenv(path=".env"):
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


async def main():
    load_dotenv()
    api_id_raw = os.environ.get("API_ID", "").strip()
    api_hash = os.environ.get("API_HASH", "").strip()
    if not api_id_raw or not api_hash:
        print("Missing API_ID or API_HASH in .env")
        return
    api_id = int(api_id_raw)

    client = TelegramClient(SESSION_NAME, api_id, api_hash)
    await client.start()
    me = await client.get_me()
    kind = "bot" if me.bot else "user"
    print(f"authorized {kind}: id={me.id} username={me.username or ''}")
    if me.bot:
        print("This is a bot session. Private messages to people who never started the bot will fail.")
    else:
        print(f"session saved: {SESSION_NAME}.session")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
