"""
Run this script ONCE on your local PC to get your YouTube refresh token.
Steps:
  1. pip install google-auth-oauthlib
  2. Place client_secrets.json (downloaded from Google Cloud Console) in this folder
  3. python scripts/get_token.py
  4. Login with your YouTube channel Google account in the browser
  5. Copy the 3 printed values into GitHub Secrets
"""

import json
import sys
from pathlib import Path

try:
    from google_auth_oauthlib.flow import InstalledAppFlow
except ImportError:
    print("ERROR: Run: pip install google-auth-oauthlib")
    sys.exit(1)

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]

CLIENT_SECRETS = Path("client_secrets.json")


def main():
    if not CLIENT_SECRETS.exists():
        print("ERROR: client_secrets.json not found!")
        print("Download it from: Google Cloud Console > Credentials > OAuth 2.0 > Download JSON")
        sys.exit(1)

    print("\nBrowser will open — login with your YouTube channel Google account")
    print("If you see 'App not verified' — click Advanced > Go to app (unsafe)\n")

    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS), SCOPES)
    creds = flow.run_local_server(port=0, open_browser=True)

    print("\n" + "=" * 65)
    print("SUCCESS! Save these 3 values as GitHub Repository Secrets:")
    print("=" * 65)
    print(f"\nYT_CLIENT_ID     = {creds.client_id}")
    print(f"YT_CLIENT_SECRET = {creds.client_secret}")
    print(f"YT_REFRESH_TOKEN = {creds.refresh_token}")
    print("\nGitHub path: Settings > Secrets and variables > Actions > New secret")
    print("=" * 65 + "\n")

    with open("tokens_backup.json", "w") as f:
        json.dump({
            "YT_CLIENT_ID": creds.client_id,
            "YT_CLIENT_SECRET": creds.client_secret,
            "YT_REFRESH_TOKEN": creds.refresh_token,
        }, f, indent=2)
    print("Backup saved to tokens_backup.json (DO NOT commit this to GitHub!)")


if __name__ == "__main__":
    main()