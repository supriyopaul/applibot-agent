# LinkedIn Login Strategy

## Login Flow

1. **Check session**: Navigate to `https://www.linkedin.com/feed/`
   - If feed loads → session valid, proceed to job URL
   - If redirected to login page → need login

2. **Guided login** (user types credentials):
   - Navigate to `https://www.linkedin.com/login`
   - Alert the user: "Please enter your LinkedIn credentials in the browser"
   - Wait for the user to type email and password
   - DO NOT type credentials programmatically

3. **Security checkpoint handling**:
   - LinkedIn may show "Let's do a quick security check"
   - If CAPTCHA appears → pause and alert user
   - If phone/email verification → use Gmail OTP extraction
   - If "Is this you?" prompt → ask user to confirm

4. **Post-login**: Verify by checking for the LinkedIn feed or profile icon

## Session Persistence

- Profile path: `~/.applibot-agent/browser-profiles/linkedin/`
- LinkedIn sessions typically last 1-7 days
- Avoid multiple rapid logins from different IPs (triggers security review)

## Anti-Detection Notes

- LinkedIn actively detects automation tools
- Use realistic scroll patterns and mouse movements
- Never navigate at speeds faster than human browsing
- Avoid opening more than 2-3 LinkedIn tabs simultaneously

## Common Issues

| Issue | Solution |
|:------|:---------|
| "Unusual activity detected" | Pause for 1-2 hours, then retry with user login |
| CAPTCHA on every login | Clear browser profile, use a fresh session |
| "Session expired" mid-application | Re-login, then navigate back to the application form |
| Two-factor prompt | Extract OTP via Gmail client (`platform="linkedin"`) |
