"""
Gmail client for OTP/verification email reading during platform authentication.

Native OAuth2 implementation using Gmail REST API directly (no third-party
MCP dependencies). Modeled on career-ops plugins/gmail/ approach.

Security:
- gmail.readonly scope only -- never sends, deletes, or modifies emails
- DMARC spoof check on every email before trusting content
- OTP searches restricted to last 5 minutes
- Sender domain validation against known platform domains
- Processed-message cursor to avoid re-reading
"""

import json
import os
import re
import time
import logging
from pathlib import Path
from typing import Optional
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError

logger = logging.getLogger(__name__)

TOKEN_URL = "https://oauth2.googleapis.com/token"
GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"
CREDS_PATH = Path.home() / ".applibot-agent" / "gmail-creds.json"
STATE_PATH = Path.home() / ".applibot-agent" / "gmail-otp-state.json"

# Known platform sender domains for OTP/verification emails
PLATFORM_DOMAINS = {
    "linkedin": ["linkedin.com", "e.linkedin.com"],
    "glassdoor": ["glassdoor.com", "mail.glassdoor.com"],
    "workday": ["myworkday.com", "myworkdayjobs.com", "wd5.myworkdayjobs.com"],
    "indeed": ["indeed.com", "indeedmail.com", "m.indeed.com"],
    "greenhouse": ["greenhouse.io", "greenhouse-mail.io"],
    "lever": ["lever.co"],
    "ashby": ["ashbyhq.com"],
    "bamboohr": ["bamboohr.com"],
    "google": ["accounts.google.com", "google.com"],
}

# OTP extraction patterns (ordered by specificity)
OTP_PATTERNS = [
    # 6-digit numeric (most common)
    re.compile(r"\b(\d{6})\b"),
    # 4-digit numeric
    re.compile(r"\b(\d{4})\b"),
    # Alphanumeric codes (6-8 chars)
    re.compile(r"\b([A-Z0-9]{6,8})\b"),
]

# Verification link pattern
VERIFY_LINK_PATTERN = re.compile(
    r'https?://[^\s"\'<>]+(?:verify|confirm|activate|validate|token|code)[^\s"\'<>]*',
    re.IGNORECASE,
)


class GmailOTPClient:
    """Lightweight Gmail client for reading OTP/verification emails."""

    def __init__(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        refresh_token: Optional[str] = None,
        creds_path: Optional[Path] = None,
    ):
        self._access_token: Optional[str] = None
        self._token_expiry: float = 0

        # Load credentials from args, env, or file
        if client_id and client_secret and refresh_token:
            self.client_id = client_id
            self.client_secret = client_secret
            self.refresh_token = refresh_token
        elif os.environ.get("GMAIL_OAUTH_CLIENT_ID"):
            self.client_id = os.environ["GMAIL_OAUTH_CLIENT_ID"]
            self.client_secret = os.environ["GMAIL_OAUTH_CLIENT_SECRET"]
            self.refresh_token = os.environ["GMAIL_OAUTH_REFRESH_TOKEN"]
        else:
            path = creds_path or CREDS_PATH
            if not path.exists():
                raise FileNotFoundError(
                    f"Gmail credentials not found at {path}. "
                    "Run 'bash mcp/gmail/setup.sh' first."
                )
            creds = json.loads(path.read_text())
            self.client_id = creds["client_id"]
            self.client_secret = creds["client_secret"]
            self.refresh_token = creds["refresh_token"]

    def _get_access_token(self) -> str:
        """Exchange refresh token for a short-lived access token."""
        if self._access_token and time.time() < self._token_expiry:
            return self._access_token

        data = urlencode({
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": self.refresh_token,
            "grant_type": "refresh_token",
        }).encode()

        req = Request(TOKEN_URL, data=data, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")

        try:
            with urlopen(req) as resp:
                result = json.loads(resp.read())
        except HTTPError as e:
            body = e.read().decode()[:200]
            raise RuntimeError(
                f"Gmail token refresh failed: {e.code} {body}"
            ) from e

        if "access_token" not in result:
            raise RuntimeError("Gmail token refresh returned no access_token")

        self._access_token = result["access_token"]
        # Expire 60s early for safety
        self._token_expiry = time.time() + result.get("expires_in", 3600) - 60
        return self._access_token

    def _gmail_get(self, endpoint: str) -> dict:
        """Make an authenticated GET request to the Gmail API."""
        token = self._get_access_token()
        url = f"{GMAIL_API}/{endpoint}"
        req = Request(url, method="GET")
        req.add_header("Authorization", f"Bearer {token}")

        try:
            with urlopen(req) as resp:
                return json.loads(resp.read())
        except HTTPError as e:
            body = e.read().decode()[:200]
            raise RuntimeError(
                f"Gmail API error ({endpoint}): {e.code} {body}"
            ) from e

    @staticmethod
    def is_authentic_email(headers: list[dict]) -> bool:
        """
        DMARC alignment check (anti-spoof gate, fail-closed).

        Only emails whose Authentication-Results header reports dmarc=pass
        are trusted. Based on career-ops isAuthenticEmail().
        """
        if not headers:
            return False
        for h in headers:
            name = h.get("name", "").lower()
            value = h.get("value", "")
            if name == "authentication-results" and "dmarc=pass" in value.lower():
                return True
        return False

    @staticmethod
    def get_sender_domain(headers: list[dict]) -> Optional[str]:
        """Extract the sender domain from email headers."""
        for h in headers:
            if h.get("name", "").lower() == "from":
                match = re.search(r"@([\w.-]+)", h.get("value", ""))
                if match:
                    return match.group(1).lower()
        return None

    @staticmethod
    def is_known_platform_domain(
        domain: str, platform: Optional[str] = None
    ) -> bool:
        """Check if a sender domain belongs to a known platform."""
        if not domain:
            return False
        if platform and platform in PLATFORM_DOMAINS:
            return any(domain.endswith(d) for d in PLATFORM_DOMAINS[platform])
        # Check all platforms
        return any(
            domain.endswith(d)
            for domains in PLATFORM_DOMAINS.values()
            for d in domains
        )

    @staticmethod
    def extract_otp_code(body: str) -> Optional[str]:
        """
        Extract OTP/verification code from email body text.

        Tries patterns in order of specificity: 6-digit, 4-digit, alphanumeric.
        """
        if not body:
            return None
        for pattern in OTP_PATTERNS:
            match = pattern.search(body)
            if match:
                return match.group(1)
        return None

    @staticmethod
    def extract_verification_link(body: str) -> Optional[str]:
        """Extract a verification/confirmation link from email body."""
        if not body:
            return None
        match = VERIFY_LINK_PATTERN.search(body)
        return match.group(0) if match else None

    @staticmethod
    def _decode_body(payload: dict) -> str:
        """Recursively decode the email body from Gmail message payload."""
        import base64

        body_data = payload.get("body", {}).get("data", "")
        if body_data:
            return base64.urlsafe_b64decode(body_data).decode("utf-8", errors="replace")

        parts = payload.get("parts", [])
        for part in parts:
            mime = part.get("mimeType", "")
            if mime == "text/plain":
                data = part.get("body", {}).get("data", "")
                if data:
                    return base64.urlsafe_b64decode(data).decode(
                        "utf-8", errors="replace"
                    )
        # Fallback: try HTML parts
        for part in parts:
            mime = part.get("mimeType", "")
            if mime == "text/html":
                data = part.get("body", {}).get("data", "")
                if data:
                    return base64.urlsafe_b64decode(data).decode(
                        "utf-8", errors="replace"
                    )
            # Recurse into multipart
            if part.get("parts"):
                result = GmailOTPClient._decode_body(part)
                if result:
                    return result
        return ""

    def _load_processed_ids(self) -> set:
        """Load previously processed message IDs to avoid re-reading."""
        if not STATE_PATH.exists():
            return set()
        try:
            state = json.loads(STATE_PATH.read_text())
            return set(state.get("processed_message_ids", []))
        except (json.JSONDecodeError, KeyError):
            return set()

    def _save_processed_ids(self, ids: set) -> None:
        """Persist processed message IDs."""
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        STATE_PATH.write_text(
            json.dumps({"processed_message_ids": sorted(ids)}, indent=2)
        )

    def search_otp_email(
        self,
        platform: Optional[str] = None,
        max_retries: int = 3,
        retry_interval: int = 10,
    ) -> dict:
        """
        Search for a recent OTP/verification email from a platform.

        Args:
            platform: Platform name (e.g., "linkedin", "workday") to filter
                      sender domain. If None, searches all known platforms.
            max_retries: Number of retry attempts if no email found.
            retry_interval: Seconds between retries.

        Returns:
            dict with keys: otp_code, verification_link, subject, sender,
                           timestamp, message_id
        """
        query = "subject:(verification OR code OR OTP OR confirm) newer_than:5m"

        processed_ids = self._load_processed_ids()

        for attempt in range(max_retries):
            if attempt > 0:
                logger.info(
                    "OTP email not found, retrying in %ds (attempt %d/%d)...",
                    retry_interval,
                    attempt + 1,
                    max_retries,
                )
                time.sleep(retry_interval)

            # Search messages
            search_url = f"messages?q={query}"
            data = self._gmail_get(search_url)
            messages = data.get("messages", [])

            for msg_meta in messages:
                msg_id = msg_meta["id"]
                if msg_id in processed_ids:
                    continue

                # Fetch full message
                try:
                    msg = self._gmail_get(f"messages/{msg_id}?format=full")
                except RuntimeError:
                    logger.warning("Failed to fetch message %s, skipping", msg_id)
                    continue

                headers = msg.get("payload", {}).get("headers", [])

                # DMARC check (fail-closed: skip unauthenticated emails)
                if not self.is_authentic_email(headers):
                    logger.warning(
                        "Skipping unauthenticated email (DMARC fail): %s",
                        next(
                            (
                                h["value"]
                                for h in headers
                                if h["name"].lower() == "subject"
                            ),
                            "unknown",
                        ),
                    )
                    processed_ids.add(msg_id)
                    continue

                # Sender domain check
                sender_domain = self.get_sender_domain(headers)
                if not self.is_known_platform_domain(sender_domain, platform):
                    processed_ids.add(msg_id)
                    continue

                # Extract body and OTP
                body = self._decode_body(msg.get("payload", {}))
                otp_code = self.extract_otp_code(body)
                verify_link = self.extract_verification_link(body)

                if otp_code or verify_link:
                    subject = next(
                        (
                            h["value"]
                            for h in headers
                            if h["name"].lower() == "subject"
                        ),
                        "",
                    )
                    sender = next(
                        (
                            h["value"]
                            for h in headers
                            if h["name"].lower() == "from"
                        ),
                        "",
                    )
                    timestamp = next(
                        (
                            h["value"]
                            for h in headers
                            if h["name"].lower() == "date"
                        ),
                        "",
                    )

                    # Audit log
                    logger.info(
                        "OTP email accessed: sender=%s, subject=%s, time=%s",
                        sender,
                        subject,
                        timestamp,
                    )

                    processed_ids.add(msg_id)
                    self._save_processed_ids(processed_ids)

                    return {
                        "otp_code": otp_code,
                        "verification_link": verify_link,
                        "subject": subject,
                        "sender": sender,
                        "timestamp": timestamp,
                        "message_id": msg_id,
                    }

                processed_ids.add(msg_id)

        self._save_processed_ids(processed_ids)
        return {
            "otp_code": None,
            "verification_link": None,
            "subject": None,
            "sender": None,
            "timestamp": None,
            "message_id": None,
            "error": f"No OTP email found after {max_retries} attempts",
        }


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO)

    if "--test" in sys.argv:
        print("Testing Gmail OTP client...")
        try:
            client = GmailOTPClient()
            token = client._get_access_token()
            print(f"✅ Access token obtained: {token[:20]}...")
            result = client.search_otp_email(max_retries=1, retry_interval=1)
            if result.get("otp_code"):
                print(f"✅ Found OTP: {result['otp_code']} from {result['sender']}")
            elif result.get("error"):
                print(f"ℹ️  {result['error']} (this is normal if no OTP was expected)")
            else:
                print("ℹ️  No OTP emails found (this is normal if no OTP was expected)")
        except Exception as e:
            print(f"❌ Error: {e}")
            sys.exit(1)
    else:
        print("Usage: python3 gmail_client.py --test")
