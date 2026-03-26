"""OAuth2 credential management for the Gmail API."""

import json
import webbrowser
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/gmail.compose"]

CONFIG_DIR = Path.home() / ".draftmachine"
CREDS_FILE = CONFIG_DIR / "creds.json"
CLIENT_SECRET_FILE = CONFIG_DIR / "client_secret.json"

SETUP_INSTRUCTIONS = """\
DraftMachine needs a Google Cloud OAuth credential to access Gmail.

Steps to create one (takes ~5 minutes):
  1. Go to https://console.cloud.google.com/
  2. Create a new project (or select an existing one)
  3. Enable the Gmail API:
       APIs & Services → Enable APIs → search "Gmail API" → Enable
  4. Create an OAuth credential:
       APIs & Services → Credentials → + Create Credentials → OAuth client ID
       Application type: Desktop app
       Name: DraftMachine (or anything you like)
  5. Download the JSON file (click the download icon)
  6. Move it to: {path}

Then run: draftmachine setup
"""


def get_client_secret_path() -> Path:
    return CLIENT_SECRET_FILE


def run_oauth_flow(headless: bool = False) -> Credentials:
    """Run the full OAuth consent flow and return credentials.

    Args:
        headless: If True, print the auth URL and prompt the user to paste
                  back the redirect URL instead of opening a browser.
                  Falls back to headless mode automatically if no browser
                  is available.
    """
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET_FILE), SCOPES)

    if not headless:
        try:
            creds = flow.run_local_server(port=0)
            _save_credentials(creds)
            return creds
        except webbrowser.Error:
            print(
                "\nNo browser detected — switching to manual auth mode.\n"
            )
            headless = True

    # Headless / manual paste-back flow
    creds = _run_manual_auth_flow(flow)
    _save_credentials(creds)
    return creds


def _run_manual_auth_flow(flow: InstalledAppFlow) -> Credentials:
    """Headless OAuth: print auth URL, prompt user to paste back the redirect URL."""
    flow.redirect_uri = "http://localhost"
    auth_url, _ = flow.authorization_url(prompt="consent")

    print("\nOpen this URL in a browser (any device will work):\n")
    print(f"  {auth_url}\n")
    print(
        "After you approve, your browser will try to open http://localhost/...\n"
        "and show a 'connection refused' or 'site can't be reached' error — that's expected.\n"
        "Copy the full URL from your browser's address bar and paste it below:\n"
    )
    redirect_url = input("Redirect URL: ").strip()

    parsed = urlparse(redirect_url)
    params = parse_qs(parsed.query)
    code = params.get("code", [None])[0]

    if not code:
        raise ValueError(
            "Could not find an authorization code in that URL.\n"
            "Make sure you copied the complete URL from the address bar."
        )

    flow.fetch_token(code=code)
    return flow.credentials


def load_credentials(headless: bool = False) -> Credentials:
    """Load cached credentials, refreshing if expired. Runs OAuth flow if missing.

    Args:
        headless: Passed to run_oauth_flow if a new auth flow is needed.
    """
    if not CLIENT_SECRET_FILE.exists():
        raise FileNotFoundError(
            f"client_secret.json not found at {CLIENT_SECRET_FILE}\n\n"
            + SETUP_INSTRUCTIONS.format(path=CLIENT_SECRET_FILE)
        )

    creds = None

    if CREDS_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(CREDS_FILE), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            _save_credentials(creds)
            return creds
        except Exception:
            # Refresh failed — fall through to full OAuth flow
            creds = None

    # Full OAuth consent flow
    return run_oauth_flow(headless=headless)


def _save_credentials(creds: Credentials) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CREDS_FILE.write_text(creds.to_json())


def validate_client_secret(path: Path) -> bool:
    """Return True if the file looks like a valid OAuth Desktop App credential."""
    try:
        data = json.loads(path.read_text())
        return "installed" in data and "client_id" in data["installed"]
    except Exception:
        return False
