# Indeed Login Strategy

## Login Flow

1. **Check session**: Navigate to `https://www.indeed.com/`
   - If "My Jobs" or profile icon visible → session valid
   - If "Sign In" prominent → need login

2. **Guided login**:
   - Navigate to `https://secure.indeed.com/auth`
   - Alert user to enter credentials
   - Indeed may send a one-time verification email
   - Use Gmail OTP client: `client.search_otp_email(platform="indeed")`

3. **SmartApply context**: Indeed's SmartApply forms require an active
   Indeed session. Without login, SmartApply redirects to sign-in.

## Session Persistence

- Profile path: `~/.applibot-agent/browser-profiles/indeed/`
- Indeed sessions last several days
- SmartApply sessions may be shorter (refresh if stale)

## CDP Requirement

Indeed SmartApply forms use React controlled components that resist
standard Playwright `fill()`. All input within SmartApply must use CDP
fallbacks (see `scripts/cdp_utils.js` in the executor).

## Common Issues

| Issue | Solution |
|:------|:---------|
| "Confirm your identity" email loop | Use Gmail OTP client to extract verification link |
| SmartApply loads blank | Clear Indeed profile cache and re-login |
| "Resume is required" but file input hidden | Use CDP `DOM.setFileInputFiles` to attach resume |
| Country detection mismatch | Indeed redirects based on IP; use the correct regional domain |
