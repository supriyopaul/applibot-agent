#!/bin/bash
# Gmail MCP Setup Script for applibot-agent
# Sets up OAuth credentials for gmail.readonly access
set -euo pipefail

CREDS_DIR="$HOME/.applibot-agent"
CREDS_FILE="$CREDS_DIR/gmail-creds.json"
CLIENT_FILE="$CREDS_DIR/gmail-oauth-client.json"

echo "=== Gmail MCP Setup for applibot-agent ==="
echo ""

# 1. Check prerequisites
if ! command -v python3 &> /dev/null; then
    echo "❌ python3 is required. Install it first."
    exit 1
fi

# 2. Create credentials directory
mkdir -p "$CREDS_DIR"

# 3. Check for OAuth client credentials
if [ ! -f "$CLIENT_FILE" ]; then
    echo "📋 OAuth client credentials not found."
    echo ""
    echo "Please complete these steps first:"
    echo "  1. Go to https://console.cloud.google.com/"
    echo "  2. Create a project or select an existing one"
    echo "  3. Enable the Gmail API (APIs & Services → Library → Gmail API)"
    echo "  4. Create OAuth credentials (APIs & Services → Credentials → Create → OAuth Client ID → Desktop App)"
    echo "  5. Download the JSON credentials file"
    echo "  6. Save it to: $CLIENT_FILE"
    echo ""
    read -p "Press Enter once the file is in place..."
fi

if [ ! -f "$CLIENT_FILE" ]; then
    echo "❌ Client credentials file not found at $CLIENT_FILE"
    exit 1
fi

# 4. Extract client ID and secret
CLIENT_ID=$(python3 -c "import json; d=json.load(open('$CLIENT_FILE')); k=list(d.keys())[0]; print(d[k]['client_id'])")
CLIENT_SECRET=$(python3 -c "import json; d=json.load(open('$CLIENT_FILE')); k=list(d.keys())[0]; print(d[k]['client_secret'])")

echo "✅ Client ID: ${CLIENT_ID:0:20}..."

# 5. Run OAuth flow for gmail.readonly scope
SCOPE="https://www.googleapis.com/auth/gmail.readonly"

echo ""
echo "Opening browser for Google OAuth consent..."
echo "Scope: gmail.readonly (read-only access to email)"
echo ""

# Generate the authorization URL
AUTH_URL="https://accounts.google.com/o/oauth2/v2/auth?client_id=${CLIENT_ID}&redirect_uri=urn:ietf:wg:oauth:2.0:oob&response_type=code&scope=${SCOPE}&access_type=offline&prompt=consent"

# Try to open browser
if command -v open &> /dev/null; then
    open "$AUTH_URL"
elif command -v xdg-open &> /dev/null; then
    xdg-open "$AUTH_URL"
else
    echo "Please open this URL in your browser:"
    echo "$AUTH_URL"
fi

echo ""
read -p "Paste the authorization code here: " AUTH_CODE

if [ -z "$AUTH_CODE" ]; then
    echo "❌ No authorization code provided."
    exit 1
fi

# 6. Exchange code for refresh token
echo ""
echo "Exchanging authorization code for refresh token..."

RESPONSE=$(curl -s -X POST "https://oauth2.googleapis.com/token" \
    -H "Content-Type: application/x-www-form-urlencoded" \
    -d "client_id=${CLIENT_ID}&client_secret=${CLIENT_SECRET}&code=${AUTH_CODE}&grant_type=authorization_code&redirect_uri=urn:ietf:wg:oauth:2.0:oob")

REFRESH_TOKEN=$(echo "$RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin).get('refresh_token',''))")

if [ -z "$REFRESH_TOKEN" ]; then
    echo "❌ Failed to get refresh token. Response:"
    echo "$RESPONSE"
    exit 1
fi

# 7. Save credentials
cat > "$CREDS_FILE" << EOF
{
  "client_id": "$CLIENT_ID",
  "client_secret": "$CLIENT_SECRET",
  "refresh_token": "$REFRESH_TOKEN",
  "scope": "$SCOPE"
}
EOF

chmod 600 "$CREDS_FILE"

echo ""
echo "✅ Gmail credentials saved to $CREDS_FILE"
echo ""
echo "Next steps:"
echo "  1. The platform-login skill will use these credentials automatically"
echo "  2. To test: python3 mcp/gmail/gmail_client.py --test"
echo ""
echo "Security notes:"
echo "  - Only gmail.readonly scope was requested"
echo "  - Credentials are stored in $CREDS_DIR (not in the project)"
echo "  - The agent can only READ emails, never send or modify them"
