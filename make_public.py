"""
make_public.py — Makes the latest uploaded video PUBLIC on YouTube.
Runs 6 hours after the upload via GitHub Actions schedule.
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

YT_CLIENT_ID     = os.environ["YT_CLIENT_ID"]
YT_CLIENT_SECRET = os.environ["YT_CLIENT_SECRET"]
YT_REFRESH_TOKEN = os.environ["YT_REFRESH_TOKEN"]
STATE_FILE = Path("state/latest_video.json")


def load_state() -> dict:
    if not STATE_FILE.exists():
        print("ERROR: state/latest_video.json not found")
        sys.exit(1)
    data = json.loads(STATE_FILE.read_text())
    if not data.get("video_id"):
        print("ERROR: video_id is empty in state file")
        sys.exit(1)
    return data


def yt_service():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    creds = Credentials(
        token=None, refresh_token=YT_REFRESH_TOKEN,
        client_id=YT_CLIENT_ID, client_secret=YT_CLIENT_SECRET,
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube"],
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def make_public(state: dict):
    yt = yt_service()
    vid = state["video_id"]

    print(f"📢 Making video PUBLIC: {vid}")
    yt.videos().update(
        part="snippet,status",
        body={
            "id": vid,
            "snippet": {
                "title": state["title"],
                "description": state["description"],
                "tags": state.get("tags", []),
                "categoryId": "22",
                "defaultLanguage": "en",
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
            },
        },
    ).execute()

    print(f"✅ Video is now PUBLIC!")
    print(f"   https://youtube.com/shorts/{vid}")
    print(f"   Title: {state['title'][:60]}...")

    state["made_public_at"] = datetime.now(timezone.utc).isoformat()
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False))


def main():
    print("\n" + "═"*50)
    print("  📢 Make Public Script — Starting")
    print("═"*50 + "\n")

    state = load_state()
    print(f"Video ID  : {state['video_id']}")
    print(f"Uploaded  : {state.get('uploaded_at','?')}")

    make_public(state)

    print("\n" + "═"*50)
    print("  ✅ Done! Check your YouTube channel.")
    print("═"*50 + "\n")


if __name__ == "__main__":
    main()