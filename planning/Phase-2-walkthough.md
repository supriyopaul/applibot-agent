# Phase 2 Implementation Walkthrough

## Summary

Implemented all 7 components of the Phase 2 plan, incorporating battle-tested
patterns from [career-ops](https://github.com/career-ops-hq/career-ops). Total:
**18 files created/modified** across 3 new skills and multiple reference docs.

---

## Changes Made

### 1. Gmail MCP Integration — Native OAuth Client

| File | Action |
|:-----|:-------|
| [`mcp/gmail/README.md`](../mcp/gmail/README.md) | [NEW] Setup documentation |
| [`mcp/gmail/setup.sh`](../mcp/gmail/setup.sh) | [NEW] Interactive OAuth setup script |
| [`mcp/gmail/gmail_client.py`](../mcp/gmail/gmail_client.py) | [NEW] Zero-dependency OAuth2 Gmail client |

Key design decisions:
- **No third-party npm/pip packages** — direct REST calls via stdlib `urllib`
- **DMARC spoof check** (`is_authentic_email`) — fail-closed on missing/failing `dmarc=pass`
- **Processed-message cursor** at `~/.applibot-agent/gmail-otp-state.json` to avoid re-reading emails
- **Platform domain allowlist** — only reads from known ATS sender domains

---

### 2. `form-pattern-recognizer` Skill

| File | Action |
|:-----|:-------|
| [`SKILL.md`](../.agents/skills/form-pattern-recognizer/SKILL.md) | [NEW] Skill definition |
| [`schemas/ats-fingerprints.json`](../.agents/skills/form-pattern-recognizer/schemas/ats-fingerprints.json) | [NEW] ATS URL patterns (from career-ops) |
| [`schemas/canonical-fields.json`](../.agents/skills/form-pattern-recognizer/schemas/canonical-fields.json) | [NEW] 30+ canonical field definitions with variants |
| [`scripts/schema_matcher.py`](../.agents/skills/form-pattern-recognizer/scripts/schema_matcher.py) | [NEW] Schema comparison utility |

Key capabilities:
- **ATS fingerprinting** via URL patterns (Greenhouse, Lever, Ashby, Workday, iCIMS, Indeed, BambooHR)
- **Canonical field normalization** with exact + fuzzy Levenshtein matching
- **Jaccard similarity** with type-agreement bonus for schema matching
- **Self-tests pass** ✅

---

### 3. `platform-login` Skill

| File | Action |
|:-----|:-------|
| [`SKILL.md`](../.agents/skills/platform-login/SKILL.md) | [NEW] Skill definition with session management, bot detection, SSRF guards |
| [`strategies/linkedin.md`](../.agents/skills/platform-login/strategies/linkedin.md) | [NEW] LinkedIn login strategy |
| [`strategies/glassdoor.md`](../.agents/skills/platform-login/strategies/glassdoor.md) | [NEW] Glassdoor login strategy |
| [`strategies/workday.md`](../.agents/skills/platform-login/strategies/workday.md) | [NEW] Workday per-company login strategy |
| [`strategies/indeed.md`](../.agents/skills/platform-login/strategies/indeed.md) | [NEW] Indeed SmartApply login strategy |

Career-ops borrowings in this skill:
- Bot challenge detection patterns (Cloudflare Turnstile, hCaptcha, "verify you are human")
- SSRF network guards (private/loopback IP blocking)
- Anti-detection posture (jittered delays, realistic UA, locale matching)

---

### 4. Platform Quirks Reference

| File | Action |
|:-----|:-------|
| [`references/platform-quirks.md`](../.agents/skills/fill-job-application/references/platform-quirks.md) | [NEW] Comprehensive quirks for 8 ATS platforms |

Covers: Greenhouse, Lever, Ashby, Workday, Workable, Indeed, BambooHR,
React-Select components, Board→ATS redirects, SuccessFactors, large `<select>` elements.

---

### 5. Knockout Pre-Scan & Legal Checks

| File | Action |
|:-----|:-------|
| [`planner/instructions.md`](../.agents/skills/fill-job-application/planner/instructions.md) | [MODIFIED] Added Steps 4.5a/4.5b/4.5c |

Three new planner steps:
- **4.5a Knockout Pre-Scan** — experience floors, degree reqs, work-auth, location, salary
- **4.5b Prohibited Content Warning** — salary history bans, "Canadian experience", GDPR
- **4.5c Confirmation-Required Fields** — `needs_confirmation: true` contract

---

### 6. Cross-Application Memory Persistence

| File | Action |
|:-----|:-------|
| [`references/cache-schema.md`](../.agents/skills/fill-job-application/references/cache-schema.md) | [MODIFIED] Extended with cross-app fields, four-bucket model, cloud sync |
| [`planner/instructions.md`](../.agents/skills/fill-job-application/planner/instructions.md) | [MODIFIED] Added Step 3.5 (schema matching) |
| [`evaluator/instructions.md`](../.agents/skills/fill-job-application/evaluator/instructions.md) | [MODIFIED] Added Steps 6.5 (schema extraction) + 6.6 (cloud sync) |

New cache fields: `canonical_name`, `category`, `needs_confirmation`, `platform_first_seen`, `synced_to_cloud`

---

### 7. Config & Rule Updates

| File | Action |
|:-----|:-------|
| [`AGENTS.md`](../AGENTS.md) | [MODIFIED] Added rules 11 (Platform Auth), 12 (Gmail Security), 13 (Memory Sync) |
| [`config/config.yaml`](../config/config.yaml) | [MODIFIED] Added `gmail:` section |
| [`.gitignore`](../.gitignore) | [MODIFIED] Added Gmail credential exclusions |
| [`SKILL.md`](../.agents/skills/fill-job-application/SKILL.md) | [MODIFIED] Added Step 0, prerequisites, skill references |
| [`Phase2-implementation-plan.md`](../planning/Phase2-implementation-plan.md) | [MODIFIED] Added Borrowings from career-ops section |

---

## Testing

| Test | Result |
|:-----|:-------|
| `schema_matcher.py --test` | ✅ All self-tests passed |
| `normalize_label("First Name")` → `first_name` | ✅ |
| `detect_ats("https://boards.greenhouse.io/acme")` → `greenhouse` | ✅ |
| `compute_similarity()` on 80% overlap schemas | ✅ Returns ~0.8+ |

---

## What's Left for Testing

The implementation is complete as skills/instructions/utilities. To validate
end-to-end, the following manual tests should be run per the Verification
Plan in the Phase 2 doc:

1. **Gmail setup**: Run `bash mcp/gmail/setup.sh` and `python3 mcp/gmail/gmail_client.py --test`
2. **Platform login smoke test**: Test LinkedIn/Indeed session reuse with the `platform-login` skill
3. **Form fill with schema matching**: Apply to two similar Greenhouse jobs and verify schema reuse
4. **Knockout pre-scan**: Apply to a job with experience requirements above the user's level and verify the warning appears
5. **Cross-app cache sync**: Verify `field-answers.json` syncs to Applibot memories after 2+ uses
