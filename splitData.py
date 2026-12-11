"""Split a subscribers JSON export into premium / non-premium files."""
import json
import os
import sys

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    "data", "subscribers_20261211_150824.json"
)

def main():
    with open(SRC, "r", encoding="utf-8") as f:
        rows = json.load(f)
    if isinstance(rows, dict):
        rows = rows.get("users", [])

    premium = [r for r in rows if r.get("is_premium") is True]
    not_premium = [r for r in rows if r.get("is_premium") is not True]

    out_dir = os.path.dirname(os.path.abspath(SRC)) or "."
    true_path = os.path.join(out_dir, "premiumTrue_subscribers.json")
    false_path = os.path.join(out_dir, "premiumFalse_subscribers.json")

    with open(true_path, "w", encoding="utf-8") as f:
        json.dump(premium, f, ensure_ascii=False, indent=2)
    with open(false_path, "w", encoding="utf-8") as f:
        json.dump(not_premium, f, ensure_ascii=False, indent=2)

    print(f"source: {SRC} ({len(rows)} users)")
    print(f"premium:     {len(premium)} -> {true_path}")
    print(f"not premium: {len(not_premium)} -> {false_path}")

if __name__ == "__main__":
    main()
