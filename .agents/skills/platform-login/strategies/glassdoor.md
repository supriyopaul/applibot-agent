# Glassdoor Login Strategy

## Login Flow

1. **Check session**: Navigate to `https://www.glassdoor.com/member/home`
   - If member page loads → session valid
   - If redirected to login → need login

2. **Login options** (in order of preference):
   a. **Google SSO**: Click "Continue with Google" if available. Preferred
      because it avoids Glassdoor-specific CAPTCHA triggers.
   b. **Email + Password**: Alert user to enter credentials manually.

3. **Post-login**: Verify by checking for the Glassdoor member dashboard

## Session Persistence

- Profile path: `~/.applibot-agent/browser-profiles/glassdoor/`
- Sessions typically last several days
- Glassdoor is less aggressive than LinkedIn on automation detection

## Common Issues

| Issue | Solution |
|:------|:---------|
| CAPTCHA on login | Let user solve manually; Google SSO often bypasses this |
| "Complete your profile" interstitial | Dismiss or ask user to complete |
| Geo-restrictions | Some Glassdoor pages are region-locked; switch to the user's regional site |
