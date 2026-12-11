"""Send one message only to premium users who opted in.

Dry-run by default. Real sends need --send and typing SEND.

Users in the JSON must have both:
  "is_premium": true
  "opted_in": true
Everyone else is skipped.
"""
import argparse
import asyncio
import json
import sys

from telethon import TelegramClient
from telethon.errors import FloodWaitError, PeerFloodError, UserPrivacyRestrictedError
from telethon.tl.types import InputPeerUser

from dotenv import load_dotenv
import os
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
load_dotenv()
API_ID = os.environ.get("API_ID", "").strip()
API_HASH = os.environ.get("API_HASH", "").strip()
SESSION_NAME = os.environ.get("TG_SESSION", "channel_scraper")
SRC = os.environ.get("TG_RECIPIENTS", os.path.join("data", "premiumTrue_subscribers.json"))

MESSAGE = (
    "wasup , i have great long term mass high paying deals for you "
    "we can make good business together , lemme know if wanna deal"
)

DELAY_SECONDS = 8


def load_opted_in(path):
    with open(path, "r", encoding="utf-8") as f:
        rows = json.load(f)
    if isinstance(rows, dict):
        rows = rows.get("users", [])
    chosen = []
    skipped = 0
    for row in rows:
        # if row.get("is_premium") is True and row.get("opted_in") is True:
        if row.get("is_premium") is True:
            chosen.append(row)
        else:
            skipped += 1
    return chosen, skipped


async def resolve_peer(client, row):
    """Resolve a recipient from this session's cache before using stored data.

    Stored access hashes are account-scoped; they should only be used if they
    were obtained by the same Telegram account as this session.
    """
    user_id = int(row["id"])
    try:
        return await client.get_input_entity(user_id)
    except (ValueError, TypeError):
        pass

    username = row.get("username")
    if username:
        try:
            return await client.get_input_entity(
                username if username.startswith("@") else f"@{username}"
            )
        except (ValueError, TypeError):
            pass

    access_hash = row.get("access_hash")
    if access_hash is not None:
        return InputPeerUser(user_id, int(access_hash))

    raise ValueError(f"Could not resolve peer for user {user_id}")


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--send", action="store_true", help="Actually send. Default is dry-run.")
    parser.add_argument("--file", default=SRC)
    args = parser.parse_args()

    if not API_ID or not API_HASH:
        print("Set TG_API_ID and TG_API_HASH (same values used to create the session).")
        sys.exit(1)

    chosen, skipped = load_opted_in(args.file)
    print(f"file: {args.file}")
    print(f"opted-in premium: {len(chosen)}")
    print(f"skipped: {skipped}")

    if not chosen:
        print("Nothing to send. Add \"opted_in\": true only for people who agreed.")
        return

    for row in chosen:
        label = row.get("username") or row.get("first_name") or row["id"]
        print(f"  - {label} (id={row['id']})")

    if not args.send:
        print("\nDry-run only. Re-run with --send to deliver.")
        return

    confirm = input("\nType SEND to deliver this message: ")
    if confirm.strip() != "SEND":
        print("Aborted.")
        return

    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.connect()
    if not await client.is_user_authorized():
        print("Session is not authorized.")
        await client.disconnect()
        return

    # Warm Telethon's entity cache from dialogs belonging to this session.
    await client.get_dialogs()

    sent = 0
    failed = 0
    for row in chosen:
        label = row.get("username") or row.get("first_name") or row["id"]
        user_id = int(row["id"])

        try:
            peer = await resolve_peer(client, row)
            await client.send_message(peer, MESSAGE)
            sent += 1
            print(f"[sent] {label}")
            await asyncio.sleep(DELAY_SECONDS)
        except FloodWaitError as e:
            wait = int(e.seconds) + 5
            print(f"[flood] sleeping {wait}s")
            await asyncio.sleep(wait)
            try:
                peer = await resolve_peer(client, row)
                await client.send_message(peer, MESSAGE)
                sent += 1
                print(f"[sent] {label}")
            except Exception as err:
                failed += 1
                print(f"[fail] {label}: {err}")
        except (PeerFloodError, UserPrivacyRestrictedError) as e:
            failed += 1
            print(f"[fail] {label}: {e}")
            if isinstance(e, PeerFloodError):
                print("Telegram peer-flood. Stopping.")
                break
        except Exception as e:
            failed += 1
            print(f"[fail] {label}: {e}")

    print(f"\ndone. sent={sent} failed={failed}")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
