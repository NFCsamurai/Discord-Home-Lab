import os
import requests


def get_verse_of_the_day() -> str:
    url = "https://beta.ourmanna.com/api/v1/get?format=json&order=daily"
    headers = {"accept": "application/json"}
    try:
        res = requests.get(url, headers=headers, timeout=10)
        res.raise_for_status()
        details = res.json()["verse"]["details"]
        text = details["text"].strip()
        reference = details["reference"].strip()
        version = details.get("version", "").strip()
        label = f"{reference} ({version})" if version else reference
        return f"**📖 Verse of the Day — {label}**\n> *\"{text}\"*"
    except Exception:
        return (
            "**📖 Verse of the Day — Proverbs 3:5-6 (KJV)**\n"
            "> *\"Trust in the LORD with all thine heart; and lean not unto thine own understanding.\"*"
        )


def main() -> None:
    token = os.environ["DISCORD_BOT_TOKEN"]
    channel_id = os.environ["VERSE_CHANNEL_ID"]

    verse_message = get_verse_of_the_day()

    response = requests.post(
        f"https://discord.com/api/v10/channels/{channel_id}/messages",
        headers={
            "Authorization": f"Bot {token}",
            "Content-Type": "application/json",
        },
        json={"content": verse_message},
        timeout=10,
    )
    response.raise_for_status()
    print("Verse of the Day posted successfully!")


if __name__ == "__main__":
    main()
