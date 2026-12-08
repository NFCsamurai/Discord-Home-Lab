import json
import os
from datetime import datetime, timezone
from pathlib import Path
import feedparser
import requests

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")
SEEN_FILE = Path(__file__).with_name("seen_links.json")
MAX_HEADLINES = 4

FEEDS = [
    ("Hacker News", "https://hnrss.org/frontpage"),
    ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/technology-lab"),
    ("The Verge", "https://www.theverge.com/rss/index.xml"),
]


def load_seen() -> set[str]:
    if not os.path.exists(SEEN_FILE):
        return set()
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    except (json.JSONDecodeError, OSError):
        return set()


def save_seen(seen: set[str]) -> None:
    # Keep the most recent 300 links so the file stays small
    trimmed = list(seen)[-300:]
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(trimmed, f, indent=2)


def fetch_headlines(seen: set[str], limit: int = MAX_HEADLINES) -> list[dict]:
    collected = []
    seen_in_run = set()

    # Round-robin across feeds so you get variety instead of 4 items from one site
    parsed_feeds = [(name, feedparser.parse(url).entries) for name, url in FEEDS]
    max_len = max((len(entries) for _, entries in parsed_feeds), default=0)

    for idx in range(max_len):
        for source_name, entries in parsed_feeds:
            if idx >= len(entries):
                continue
            entry = entries[idx]
            title = (entry.get("title") or "").strip()
            link = (entry.get("link") or "").strip()
            if not title or not link:
                continue
            if link in seen or link in seen_in_run:
                continue

            seen_in_run.add(link)
            collected.append({"source": source_name, "title": title, "link": link})
            if len(collected) >= limit:
                return collected

    return collected


def send_to_discord(headlines: list[dict]) -> None:
    if not WEBHOOK_URL:
        raise ValueError("Missing DISCORD_WEBHOOK_URL environment variable.")

    if not headlines:
        payload = {
            "username": "4AM Tech Brief",
            "content": "No new tech headlines found since the last run.",
        }
    else:
        lines = [
            f"**{i}. [{item['title']}]({item['link']})**\n*{item['source']}*"
            for i, item in enumerate(headlines, start=1)
        ]
        payload = {
            "username": "4AM Tech Brief",
            "embeds": [
                {
                    "title": "4 AM Tech Headlines",
                    "description": "\n\n".join(lines),
                    "color": 0x3B82F6,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            ],
        }

    resp = requests.post(WEBHOOK_URL, json=payload, timeout=15)
    resp.raise_for_status()


def main() -> None:
    seen = load_seen()
    headlines = fetch_headlines(seen, MAX_HEADLINES)
    send_to_discord(headlines)

    for item in headlines:
        seen.add(item["link"])
    save_seen(seen)


if __name__ == "__main__":
    main()
