# Workday Login Strategy

## Key Difference: Per-Company Accounts

Workday is NOT a single login. Each company runs its own Workday instance
with separate candidate accounts. The user may have different credentials
for each company.

## Login Flow

1. **Identify the company instance**:
   - URL pattern: `<company>.wd<N>.myworkdayjobs.com/en-US/<section>`
   - Extract company slug from URL for profile naming

2. **Check session**: Navigate to the Workday job page
   - If application form loads → session valid
   - If "Sign In" or "Create Account" appears → need auth

3. **New account creation** (first time per company):
   - Click "Create Account"
   - Fill email, password (ask user for password choice)
   - Workday sends a verification email
   - Use Gmail OTP client: `client.search_otp_email(platform="workday")`
   - Enter verification code or click verification link
   - Complete account setup (name, etc.)

4. **Returning user**:
   - Alert user to enter their Workday credentials for this company
   - Handle "Forgot Password" if needed

## Session Persistence

- Profile path: `~/.applibot-agent/browser-profiles/workday-<company-slug>/`
- One browser profile per company instance
- Sessions may expire after 15-30 minutes of inactivity

## Workday-Specific Quirks

| Quirk | Handling |
|:------|:---------|
| onChange doesn't fire on synthetic value set | Type real keystrokes (focus, select-all, type) |
| Yes/No dropdown option order varies | Use type-ahead selection by text, never by position |
| Date pickers reject typed input | Use the date picker widget, clicking through month/year |
| "Add Another" for experience | Click button to expand, then fill the new section |
| Session timeout mid-fill | Re-login, navigate back to the saved application |

## Account Creation Email Verification

The Gmail OTP client handles Workday verification emails:
```python
result = client.search_otp_email(platform="workday", max_retries=5, retry_interval=15)
```

Workday emails come from `@myworkday.com` or `@myworkdayjobs.com` domains.
The client verifies DMARC alignment before extracting the code.
