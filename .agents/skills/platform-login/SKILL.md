---
name: platform-login
description: >-
  Handle authentication for job platforms that require login before
  applying (LinkedIn, Glassdoor, Workday, Indeed). Manages session
  persistence via browser profiles, OTP/2FA via Gmail integration,
  bot challenge detection, and anti-detection posture. Use this skill
  whenever a job application requires logging in first.
---

# Platform Login

Handles authenticated sessions for job platforms. The agent reuses
persistent browser profiles to avoid repeated logins, falls back to
guided login when no session exists, and handles OTP/2FA automatically
via Gmail integration.

## Prerequisites

1. **Playwright MCP is connected** with a headful browser instance
2. **Gmail MCP is configured** (only needed for OTP/2FA flows)
   - Run `bash mcp/gmail/setup.sh` if not already done
   - See `mcp/gmail/README.md` for setup instructions
3. **Browser profiles directory** exists at `~/.applibot-agent/browser-profiles/`

---

## Session Strategy

```
                  ┌────────────────────────┐
                  │ Is platform login      │
                  │ required?              │
                  └────────┬───────────────┘
                           │
                    ┌──────┴──────┐
                    │ Check for   │
                    │ saved       │
                    │ session     │
                    └──────┬──────┘
                           │
              ┌────────────┴────────────┐
              │                         │
         Session exists           No session
              │                         │
              ▼                         ▼
     ┌────────────────┐       ┌────────────────┐
     │ Load profile   │       │ Guided login   │
     │ Verify session │       │ (user types    │
     │ still valid    │       │  credentials)  │
     └────────┬───────┘       └────────┬───────┘
              │                         │
              ▼                         ▼
     ┌────────────────┐       ┌────────────────┐
     │ Session valid? │       │ 2FA/OTP       │
     │                │       │ needed?       │
     └────────┬───────┘       └────────┬───────┘
       Yes    │    No                   │
              │    │             ┌──────┴──────┐
              │    └─────────────┤             │
              │                 Yes            No
              │                  │              │
              │         ┌───────┴───────┐      │
              │         │ Gmail OTP     │      │
              │         │ extraction    │      │
              │         └───────┬───────┘      │
              │                 │              │
              └─────────────────┴──────────────┘
                           │
                    ┌──────┴──────┐
                    │ Save/update │
                    │ browser     │
                    │ profile     │
                    └─────────────┘
```

## Bot Challenge Detection

Before and after every navigation, check the page body for bot
challenge patterns. If any match, pause and alert the user. Never
retry in a loop.

### Detection Patterns (from career-ops liveness-core.mjs)

| Pattern | Trigger |
|:--------|:--------|
| `"just a moment"` + `"checking your browser"` | Cloudflare Turnstile |
| `cf-ray` header or `<div class="cf-browser-verification">` | Cloudflare |
| `<iframe src="*hcaptcha.com*">` | hCaptcha |
| `"verify you are human"` (case-insensitive) | Generic CAPTCHA wall |
| `"access denied"` + `"automated"` | WAF block |
| `<div id="challenge-running">` | Cloudflare challenge page |

### Response Protocol

When a bot challenge is detected:

1. **Do NOT retry** or attempt to solve the challenge programmatically
2. **Pause** and alert the user with the challenge type
3. **Wait** for user to manually solve the challenge in the headful browser
4. **Resume** only after user confirms the challenge is cleared
5. **Re-verify** by checking if the challenge patterns are gone

```
⚠️ Bot challenge detected: Cloudflare Turnstile
   Please solve the challenge in the browser window.
   Say "done" when you've completed it, and I'll continue.
```

## Anti-Detection Posture

Apply these measures to all automated browser sessions:

- **User-Agent**: Use realistic desktop UA strings. Never expose headless
  identifiers. Recommended: Chrome latest on the user's actual OS.
- **Locale**: Set `locale: 'en-US'` (or user's actual locale)
- **Timezone**: Match the user's actual timezone
- **Viewport**: Use a realistic desktop viewport (e.g., 1440x900, 1920x1080)
- **Inter-action delays**: Add jittered delays between actions
  (`random(baseMs, 2*baseMs)` where `baseMs = 500ms` for typing,
  `1000ms` for navigation)
- **Mouse movement**: When possible, move the mouse to the target element
  before clicking

## SSRF Network Guards (from career-ops PRIVATE_HOST_PATTERNS)

Block navigation to private/internal addresses to prevent SSRF attacks
if a crafted job URL tries to redirect to internal services:

| Pattern | Description |
|:--------|:-----------|
| `127.0.0.0/8` | Loopback IPv4 |
| `::1` | Loopback IPv6 |
| `0.0.0.0` | All interfaces |
| `10.0.0.0/8` | Private Class A |
| `172.16.0.0/12` | Private Class B |
| `192.168.0.0/16` | Private Class C |
| `169.254.0.0/16` | Link-local IPv4 |
| `fe80::/10` | Link-local IPv6 |

Before navigating to any URL during the login flow, validate the
hostname does not resolve to any of these ranges.

---

## Platform-Specific Strategies

Each platform has its own login flow quirks. Follow the strategy
file for the target platform:

- [LinkedIn](strategies/linkedin.md)
- [Glassdoor](strategies/glassdoor.md)
- [Workday](strategies/workday.md)
- [Indeed](strategies/indeed.md)

### Quick Reference

| Platform | Auth Type | Session Persistence | 2FA/OTP | Notes |
|:---------|:----------|:-------------------|:--------|:------|
| LinkedIn | Email + Password | Cookie-based profile | SMS/Authenticator (Gmail for email OTP) | Use existing session first; avoid triggering security checkpoints |
| Glassdoor | Google SSO or Email + Password | Cookie-based profile | Rarely triggered | Google SSO preferred if available |
| Workday | Per-company account | Per-instance cookie | Email verification | Each company instance is a separate login |
| Indeed | Email + Password | Cookie-based profile | Email/SMS OTP | SmartApply requires active session |

---

## OTP/2FA Handling

When a platform requests OTP or verification:

### Step 1: Detect OTP Prompt

Look for:
- Input fields with `type="text"` and labels like "Verification code",
  "Enter code", "OTP", "Security code"
- Instructions mentioning "We sent a code to your email"
- Timer countdowns ("Code expires in...")

### Step 2: Wait and Extract

1. Wait 10 seconds for the email to arrive
2. Call the Gmail OTP client:
   ```python
   from mcp.gmail.gmail_client import GmailOTPClient
   client = GmailOTPClient()
   result = client.search_otp_email(platform="linkedin", max_retries=3)
   ```
3. The client returns `{ otp_code, verification_link, ... }`

### Step 3: Enter the Code

If `otp_code` is found:
1. Fill the OTP input field using Playwright
2. Click "Verify" / "Submit" / "Continue"

If `verification_link` is found:
1. Open the verification link in a new tab
2. Wait for the verification to complete
3. Return to the login flow

### Step 4: Handle Failures

If no OTP email found after retries:
```
⚠️ Could not find OTP email from LinkedIn.
   Options:
   1. Check your email manually and paste the code here
   2. Click "Resend code" and I'll search again
   3. Skip login and try a different authentication method
```

---

## Browser Profile Management

Persistent browser profiles avoid repeated logins.

### Profile Location

```
~/.applibot-agent/browser-profiles/
├── linkedin/
│   └── Default/          # Chromium profile directory
├── glassdoor/
│   └── Default/
├── workday-<company>/
│   └── Default/          # One profile per Workday instance
└── indeed/
    └── Default/
```

### Loading a Profile

When starting a Playwright browser for a platform that requires login:

1. Check if profile exists: `~/.applibot-agent/browser-profiles/<platform>/`
2. If exists, launch browser with `--user-data-dir=<profile_path>`
3. Navigate to the platform's login-check URL (e.g., LinkedIn feed)
4. If the session is active (no login form), proceed to the job URL
5. If the session is expired, proceed with guided login flow
6. After successful login, the profile is automatically updated

### Profile Hygiene

- Profiles should be excluded from git (already in `.gitignore`)
- Clear profiles if switching user accounts: `rm -rf ~/.applibot-agent/browser-profiles/<platform>/`
- Workday profiles are per-company: `workday-<company-slug>/`
