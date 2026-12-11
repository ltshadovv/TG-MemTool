import os, json, csv, asyncio, string, signal
from datetime import datetime
from telethon import TelegramClient
from telethon.tl.functions.channels import GetParticipantsRequest
from telethon.tl.types import ChannelParticipantsSearch
from telethon.errors import FloodWaitError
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

# ============== CONFIG ==============
API_ID = os.environ.get("API_ID", "").strip()
API_HASH = os.environ.get("API_HASH", "").strip()
SESSION_NAME = r"C:\Users\lague\Desktop\programming\TG MEM BOT\channel_scraper"
CHANNEL = "@ltb4nning"  # target channel
OUTPUT_DIR = r"C:\Users\lague\Desktop\programming\TG MEM BOT\data"
# Set to True to also try 2-char queries (slower but can find a few more)
DEEP_SCAN = False
# ====================================

os.makedirs(OUTPUT_DIR, exist_ok=True)

def make_queries(deep=False):
    """Build search queries to enumerate members beyond Telegram's ~200 limit.
    Telegram participant search returns up to ~200 per query, so we sweep
    queries and dedupe by user id."""
    base = list(string.ascii_lowercase) + list(string.digits) + ["_", "-"]
    queries = list(base)
    if deep:
        for a in string.ascii_lowercase:
            for b in string.ascii_lowercase + string.digits:
                queries.append(a + b)
        for a in string.digits:
            for b in string.ascii_lowercase:
                queries.append(a + b)
    # dedupe while preserving order
    seen = set()
    out = []
    for q in queries:
        if q not in seen:
            seen.add(q)
            out.append(q)
    return out

def user_to_row(u):
    return {
        "id": u.id,
        "username": u.username or "",
        "first_name": u.first_name or "",
        "last_name": u.last_name or "",
        "phone": getattr(u, "phone", "") or "",
        "is_bot": bool(u.bot),
        "is_premium": bool(getattr(u, "premium", False)),
        "access_hash": str(u.access_hash),
    }

async def fetch_by_query(client, channel, query, limit=1200):
    users = []
    offset = 0
    while True:
        try:
            result = await client(GetParticipantsRequest(
                channel=channel,
                filter=ChannelParticipantsSearch(query),
                offset=offset,
                limit=limit,
                hash=0
            ))
            if not result.users:
                break
            users.extend(result.users)
            if len(result.users) < limit:
                break
            offset += len(result.users)
            await asyncio.sleep(0.4)
        except FloodWaitError as e:
            wait = e.seconds + 5
            print(f"[!] FloodWait: sleeping {wait}s...")
            await asyncio.sleep(wait)
        except Exception as e:
            print(f"[!] Error on query {q!r} offset {offset}: {e}")
            break
    return users

def _save_progress(path, all_users):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"saved_at": datetime.now().isoformat(), "count": len(all_users), "users": list(all_users.values())}, f, ensure_ascii=False)
    os.replace(tmp, path)

def _export(all_users, out_dir, total=None):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = os.path.join(out_dir, f"subscribers_{timestamp}.csv")
    json_path = os.path.join(out_dir, f"subscribers_{timestamp}.json")
    rows = list(all_users.values())
    rows.sort(key=lambda r: (r.get("is_bot", False), r["id"]))
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id","username","first_name","last_name","phone","is_bot","is_premium","access_hash"])
        writer.writeheader()
        writer.writerows(rows)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print(f"\n[+] Saved {len(rows)} unique subscribers")
    print(f"    CSV  -> {csv_path}")
    print(f"    JSON -> {json_path}")
    if total:
        print(f"    Coverage: {len(rows)}/{total} ({len(rows)*100/total:.1f}%)")
    return csv_path, json_path

async def main():
    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.connect()
    if not await client.is_user_authorized():
        print("[!] Session not authorized. Run an interactive login first.")
        await client.disconnect()
        return

    try:
        channel = await client.get_entity(CHANNEL)
    except Exception as e:
        print(f"[!] Could not find channel: {e}")
        await client.disconnect()
        return

    title = getattr(channel, "title", CHANNEL)
    total = getattr(channel, "participants_count", None)
    print(f"[+] Channel: {title} ({CHANNEL})")
    print(f"[+] Reported participants: {total}")

    progress_path = os.path.join(OUTPUT_DIR, "scrape_progress.json")
    seen_ids = set()
    all_users = {}
    if os.path.exists(progress_path):
        try:
            with open(progress_path, "r", encoding="utf-8") as f:
                prev = json.load(f)
            for row in prev.get("users", []):
                uid = int(row["id"])
                seen_ids.add(uid)
                all_users[uid] = row
            print(f"[+] Resumed: {len(seen_ids)} users already collected")
        except Exception as e:
            print(f"[!] Could not load progress ({e}), starting fresh")

    queries = make_queries(deep=DEEP_SCAN)
    print(f"[*] Running {len(queries)} search queries (DEEP_SCAN={DEEP_SCAN})...")

    stop = {"flag": False}
    def _handle_sigint(sig, frame):
        stop["flag"] = True
        print("\n[!] Stop requested, finishing current query and saving...")
    try:
        signal.signal(signal.SIGINT, _handle_sigint)
    except Exception:
        pass

    no_new_streak = 0
    for i, q in enumerate(queries, 1):
        if stop["flag"]:
            break
        users = await fetch_by_query(client, channel, q)
        new = 0
        for u in users:
            if u.id not in seen_ids:
                seen_ids.add(u.id)
                all_users[u.id] = user_to_row(u)
                new += 1
        if new == 0:
            no_new_streak += 1
        else:
            no_new_streak = 0
        if i % 10 == 0 or new > 0:
            print(f"    [{i}/{len(queries)}] q={q!r} +{new} new | total unique: {len(all_users)}")
        await asyncio.sleep(0.25)
        if i % 25 == 0:
            _save_progress(progress_path, all_users)
        # early stop if we've gone a long time with no new finds (only in deep mode)
        if DEEP_SCAN and no_new_streak >= 120:
            print("[*] No new users found in 120 consecutive queries; stopping early.")
            break

    _save_progress(progress_path, all_users)

    if not all_users:
        print("[!] No participants returned. Ensure the session has admin access with 'View Members'.")
        await client.disconnect()
        return

    _export(all_users, OUTPUT_DIR, total=total)
    print(f"    Progress -> {progress_path}")
    await client.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
