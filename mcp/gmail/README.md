# Gmail MCP Integration

## Overview

Native Gmail OAuth integration for reading OTP and verification emails
during platform authentication flows. Uses `gmail.readonly` scope only —
the agent never sends, deletes, or modifies emails.

## Setup Instructions

### 1. Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the **Gmail API**:
   ```
   APIs & Services → Library → Search "Gmail API" → Enable
   ```

### 2. OAuth 2.0 Credentials

1. Go to **APIs & Services → Credentials**
2. Click **Create Credentials → OAuth Client ID**
3. Choose **Desktop App** as the application type
4. Name it `applibot-agent-gmail`
5. Download the JSON credentials file
6. Save it to `~/.applibot-agent/gmail-oauth-client.json`

### 3. Initial Authorization

Run the setup script:
```bash
bash mcp/gmail/setup.sh
```

This will:
1. Open a browser window for Google OAuth consent
2. Request `gmail.readonly` scope only
3. Store the refresh token at `~/.applibot-agent/gmail-creds.json`

### 4. Configuration

Add Gmail credentials to your environment (`.env` or shell):
```bash
export GMAIL_OAUTH_CLIENT_ID="your-client-id"
export GMAIL_OAUTH_CLIENT_SECRET="your-client-secret"
export GMAIL_OAUTH_REFRESH_TOKEN="your-refresh-token"
```

Or in `config/config.yaml`:
```yaml
gmail:
  client_id: ""
  client_secret: ""
  refresh_token: ""
  scope: "https://www.googleapis.com/auth/gmail.readonly"
  creds_path: "~/.applibot-agent/gmail-creds.json"
```

## Security Constraints

- **Read-only scope**: Only `gmail.readonly` — cannot send, delete, or modify emails
- **OTP searches restricted to last 5 minutes**: `newer_than:5m` query filter
- **Sender domain validation**: Only reads emails from recognized platform domains
  (`@linkedin.com`, `@glassdoor.com`, `@myworkday.com`, `@indeed.com`, etc.)
- **DMARC verification**: Checks `Authentication-Results` header for `dmarc=pass`
  before trusting any email content — prevents spoofed OTP injection
- **Audit logging**: Every email access is logged (sender, subject, timestamp)
- **No credential storage in git**: All OAuth tokens live in `~/.applibot-agent/`
  (excluded via `.gitignore`)

## Architecture

```
platform-login skill
    │
    ▼ (OTP/2FA needed)
gmail_client.py
    │
    ├── get_access_token()     ← refresh token → short-lived access token
    ├── search_otp_emails()    ← query: subject:(verification OR code) newer_than:5m
    ├── verify_dmarc()         ← check Authentication-Results header
    ├── extract_otp_code()     ← regex: 4/6 digit codes, verification links
    └── save_processed_ids()   ← cursor to avoid re-reading same emails
```

Based on the native OAuth implementation in
[career-ops plugins/gmail/](https://github.com/career-ops-hq/career-ops/tree/main/plugins/gmail).
