# Phase 2: Multi-Platform — Implementation Plan

## Background & Context

Phase 1 delivered a working `fill-job-application` skill with the planner → executor → evaluator pipeline, validated on Indeed, Ashby, Proxify, and Google Forms. The field-answer cache (`field-answers.json`) already stores 18 verified answers from previous applications. Phase 2 extends the system from "works on one platform at a time" to "works across all major job platforms with shared intelligence."

### What Phase 1 Established

| Component | Status | Location |
|:----------|:-------|:---------|
| Applibot MCP server (32 tools) | ✅ Shipped | [`mcp/applibot/`](../mcp/applibot) |
| fill-job-application skill (Plan → Execute → Evaluate) | ✅ Shipped | [`.agents/skills/fill-job-application/`](../.agents/skills/fill-job-application) |
| CDP fallback for React-controlled forms | ✅ Shipped | [`scripts/cdp_utils.js`](../.agents/skills/fill-job-application/scripts/cdp_utils.js) |
| Field-answer cache (18 entries) | ✅ Active | [`cache/field-answers.json`](../.agents/skills/fill-job-application/cache/field-answers.json) |
| Platform-specific notes (Indeed, Ashby, Proxify, Google Forms) | ✅ In SKILL.md | [SKILL.md](../.agents/skills/fill-job-application/SKILL.md) |

### Phase 2 Deliverables

1. **`platform-login` skill** — Authentication handling for LinkedIn, Glassdoor, Workday
2. **Gmail MCP integration** — OTP and verification email handling
3. **`form-pattern-recognizer` skill** — Schema matching and cross-application answer reuse
4. **Support for 5+ major ATS platforms** — Greenhouse, Lever, Ashby, Workday, BambooHR (+ existing Indeed)
5. **Cross-application memory persistence** — Bidirectional sync between local cache and Applibot cloud

---

## User Review Required

> [!IMPORTANT]
> **Platform credential storage**: The plan stores platform credentials (LinkedIn, Glassdoor) in `config/config.yaml` alongside the existing Applibot token. Credentials are used only as a fallback when persistent browser sessions expire. Is this acceptable, or should credentials be stored in a separate secrets file or OS keychain?

> [!WARNING]
> **LinkedIn/Glassdoor TOS risk**: Automated login carries account-ban risk. The plan uses a human-first-login approach (user logs in manually once, agent reuses the session). The agent never auto-creates accounts or performs mass actions. Login automation is a last-resort fallback, not the default path.

> [!IMPORTANT]
> **Gmail OAuth scope**: The plan uses `gmail.readonly` scope only. The agent searches for recent OTP/verification emails and reads their body text. It never sends, deletes, or modifies emails. The OAuth consent screen will show "Read your email messages" which may alarm users. Should we add a pre-flight explanation message?

---

## Open Questions

> [!IMPORTANT]
> **Q1: Cloud sync for field answers?** The current `field-answers.json` is local-only. Phase 2 adds `applibot_save_memory` as a write-back path. Should verified field answers be pushed to Applibot cloud memories automatically, or should this be opt-in per answer?

> [!IMPORTANT]
> **Q2: Workday instance isolation.** Each company has its own Workday instance (`company.myworkdayjobs.com`), and each requires a separate account. Should the `platform-login` skill create separate browser profiles per Workday instance, or share a single "workday" profile and handle re-auth per instance?

> [!NOTE]
> **Q3: Form schema storage granularity.** Should form schemas be stored per-company (e.g., `greenhouse-google-swe.json`) or per-ATS-template (e.g., `greenhouse-v2-standard.json`)? Per-ATS-template gives better reuse but loses company-specific custom fields.

---

## Proposed Changes

### Component 1: `platform-login` Skill

**Summary**: A new skill that detects the job platform from the URL, checks for existing browser sessions, and handles authentication. It supports three tiers: session-reuse (preferred), credential-based login (fallback), and OTP/2FA (via Gmail MCP).

#### [NEW] `.agents/skills/platform-login/SKILL.md`

Main skill file with YAML frontmatter:
```yaml
name: platform-login
description: >-
  Authenticate to job platforms (LinkedIn, Glassdoor, Workday, Greenhouse, Lever)
  before filling applications. Detects the platform from the URL, checks for
  existing browser sessions, handles login flows including OTP/2FA via Gmail MCP,
  and stores sessions for reuse. Use this skill when a job application page
  requires authentication before the form is accessible.
```

**Key behaviors:**
- **Platform detection**: Match URL against known patterns:
  | Platform | URL Pattern | Auth Type |
  |:---------|:-----------|:----------|
  | LinkedIn | `linkedin.com/*` | Session cookies → LinkedIn login → OTP/2FA |
  | Glassdoor | `glassdoor.com/*`, `glassdoor.co.in/*` | Session cookies → Google/Email login |
  | Workday | `*.myworkdayjobs.com/*` | Per-instance account creation → email verification |
  | Greenhouse | `boards.greenhouse.io/*` | Usually no login required (public forms) |
  | Lever | `jobs.lever.co/*` | Usually no login required (public forms) |
  | Ashby | `jobs.ashbyhq.com/*` | Usually no login required (public forms) |
  | BambooHR | `*.bamboohr.com/careers/*` | Sometimes requires account creation |
  | Indeed | `indeed.com/*`, `smartapply.indeed.com/*` | Session cookies → Indeed login |

- **Three-tier auth strategy**:
  1. **Session Reuse** (zero-cost): Check if persistent browser profile has valid session cookies. Navigate to the page and verify login state from the accessibility snapshot (look for profile avatar, "Sign Out" link, or user name).
  2. **Credential Login** (fallback): If session expired, read credentials from `config/config.yaml` under `platforms.<name>.email` and `platforms.<name>.password`. Fill the login form using standard Playwright or CDP. Handle "Remember me" / "Stay signed in" checkboxes.
  3. **OTP/2FA** (when required): If the platform triggers email verification or 2FA, invoke the Gmail MCP to search for the OTP email, extract the code, and enter it. For TOTP (authenticator app), pause and ask the user.

- **CAPTCHA handling**: If any login step shows a CAPTCHA, pause immediately and alert the user. Never retry automatically. Present the browser to the user for manual CAPTCHA completion, then resume.

- **Session storage**: Use Playwright persistent browser contexts with `user_data_dir` at `~/.applibot-agent/browser-profiles/<platform>/`. One profile per platform (except Workday, which gets per-instance profiles).

#### [NEW] `.agents/skills/platform-login/strategies/`

Platform-specific strategy files:

- `linkedin.md` — LinkedIn login flow (email/password → checkpoint → OTP via email or SMS → session persistence). Notes on LinkedIn's anti-bot detection, rate limiting, and the importance of human-level pacing.
- `glassdoor.md` — Glassdoor login (email/password or Google SSO). Notes on Glassdoor's redirect-to-ATS behavior.
- `workday.md` — Workday per-instance authentication. "Create Account" flow with email verification via Gmail MCP. Notes on Workday's SSO and the inability to use a single account across instances.
- `indeed.md` — Indeed login flow with session management.

#### [MODIFY] [`config/config.yaml`](../config/config.yaml)

Add platform credentials section:
```yaml
platforms:
  linkedin:
    email: ""
    password: ""
    profile_dir: "~/.applibot-agent/browser-profiles/linkedin"
  glassdoor:
    email: ""
    password: ""
    profile_dir: "~/.applibot-agent/browser-profiles/glassdoor"
  workday:
    email: ""
    profile_dir: "~/.applibot-agent/browser-profiles/workday"
  indeed:
    email: ""
    password: ""
    profile_dir: "~/.applibot-agent/browser-profiles/indeed"
```

#### [MODIFY] [AGENTS.md](../AGENTS.md)

Add rule 11:
```
11. **Platform Authentication**:
    - Always attempt session reuse before credential login.
    - Never store passwords in plaintext in committed files (config.yaml is gitignored).
    - If CAPTCHA appears during login, pause and alert user immediately.
    - Workday instances require separate accounts per company — track in browser profiles.
```

#### [MODIFY] [`.agents/skills/fill-job-application/SKILL.md`](../.agents/skills/fill-job-application/SKILL.md)

Update Step 1 ("Navigate to the Job Page") to reference the `platform-login` skill:
```
If the page requires login, invoke the `platform-login` skill to handle
authentication before proceeding to the planner phase.
```

---

### Component 2: Gmail MCP Integration

**Summary**: Integrate a Gmail MCP server for reading OTP and verification emails. The agent uses `gmail.readonly` scope only and is restricted to searching for recent emails matching OTP patterns.

#### [NEW] `mcp/gmail/README.md`

Documentation for Gmail MCP setup:
- Google Cloud Project setup instructions
- OAuth 2.0 credential creation (Desktop app type)
- Scope configuration (`gmail.readonly` only)
- Token storage at `~/.applibot-agent/gmail-creds.json`
- Security audit requirements

#### [NEW] `mcp/gmail/setup.sh`

Automated setup script:
```bash
#!/bin/bash
# 1. Check for gcloud CLI
# 2. Enable Gmail API
# 3. Create OAuth credentials
# 4. Run initial auth flow
# 5. Store refresh token
```

#### [MODIFY] MCP server configuration

Add Gmail MCP to the agent's MCP server list. Use the community `@shinzolabs/gmail-mcp` package (most mature, supports `gmail.readonly` scope):
```json
{
  "gmail": {
    "command": "npx",
    "args": ["-y", "@shinzolabs/gmail-mcp@latest"],
    "env": {
      "GMAIL_OAUTH_CREDENTIALS": "~/.applibot-agent/gmail-creds.json",
      "GMAIL_OAUTH_SCOPE": "https://www.googleapis.com/auth/gmail.readonly"
    }
  }
}
```

#### [NEW] `.agents/skills/platform-login/otp-handler.md`

OTP extraction instructions for the platform-login skill:

**OTP search strategy:**
1. Call `gmail_search_emails` with query: `subject:(verification OR code OR OTP OR confirm) newer_than:5m`
2. Filter results by sender domain matching the current platform (e.g., `@linkedin.com`, `@glassdoor.com`, `@myworkday.com`)
3. Extract OTP code using regex patterns:
   - 6-digit numeric: `\b\d{6}\b`
   - 4-digit numeric: `\b\d{4}\b`
   - Alphanumeric: `\b[A-Z0-9]{6,8}\b`
   - Verification link: `href="https://...verify..."`
4. If no email found within 30 seconds, retry search up to 3 times with 10-second intervals
5. If still no email, alert the user

**Security constraints:**
- Only search emails from the last 5 minutes
- Only read emails from recognized platform sender domains
- Log every email access (sender, subject, timestamp) for audit
- Never read email body beyond extracting the OTP code or verification link

---

### Component 3: `form-pattern-recognizer` Skill

**Summary**: A new skill that normalizes form structures into reusable schemas, compares new forms against known schemas, and proposes answer reuse. This is the intelligence layer that makes the Nth application faster than the first.

#### [NEW] `.agents/skills/form-pattern-recognizer/SKILL.md`

```yaml
name: form-pattern-recognizer
description: >-
  Recognize and match form patterns across job applications. After each
  successful fill, stores a normalized form schema. When encountering a
  new form, compares against known schemas to propose answer reuse.
  Tracks which platforms use which ATS and builds a local knowledge base
  of form patterns. Use this skill when the planner wants to check for
  known form patterns before calling Applibot.
```

**Key behaviors:**

1. **Schema extraction** (post-fill):
   - After a successful fill (evaluator passes), extract a normalized form schema
   - Schema captures: field labels (normalized), field types, required/optional, section groupings, platform/ATS identifier
   - Strip company-specific content (job title, company name) from labels
   - Store in `cache/form-schemas/<ats>-<hash>.json`

2. **Schema matching** (pre-fill):
   - When the planner inventories a new form, compute similarity against stored schemas
   - Similarity metric: Jaccard index on normalized field labels + field type agreement
   - If similarity > 80%, propose reusing the previous fill plan's answer sources
   - Present match confidence to the planner

3. **Field canonicalization**:
   - Map platform-specific labels to canonical field names:
     | Variant Labels | Canonical Name |
     |:--------------|:---------------|
     | "First Name", "Given Name", "First name *" | `first_name` |
     | "Phone", "Phone Number", "Mobile Number", "Contact Number" | `phone_number` |
     | "Are you authorized to work in...", "Work Authorization", "Do you require sponsorship..." | `work_authorization` |
     | "Years of experience", "Total experience", "How many years..." | `total_experience` |
   - Use fuzzy string matching (Levenshtein distance < 0.3) as fallback

4. **ATS fingerprinting**:
   - Detect the ATS platform from URL patterns and DOM structure
   - Store ATS → company mappings for analytics
   - Track which ATS versions have stable vs. changing form layouts

#### [NEW] `.agents/skills/form-pattern-recognizer/schemas/`

Directory for schema definitions:

- `canonical-fields.json` — Master list of canonical field names with known label variants
- `ats-fingerprints.json` — URL patterns and DOM markers for ATS detection

#### [NEW] `.agents/skills/form-pattern-recognizer/scripts/schema-matcher.py`

Python utility for schema comparison:
```python
"""
Schema matching utility for form-pattern-recognizer.

Functions:
- normalize_label(label: str) -> str: Normalize a field label to canonical form
- extract_schema(fill_plan: dict) -> dict: Extract a normalized schema from a fill plan
- compute_similarity(schema_a: dict, schema_b: dict) -> float: Jaccard similarity
- find_best_match(new_schema: dict, known_schemas: list[dict]) -> tuple[dict, float]
"""
```

#### [MODIFY] [`.agents/skills/fill-job-application/planner/instructions.md`](../.agents/skills/fill-job-application/planner/instructions.md)

Insert a new step between Step 4 (Identify Skippable Fields) and Step 5 (Check Local Cache):

```markdown
### 4.5 Check for Known Form Patterns

Before hitting the local cache or Applibot, check if this form matches a
known schema:

1. Read the `form-pattern-recognizer` skill instructions
2. Call the schema matcher with the current field inventory
3. If a match is found with >80% similarity:
   - Propose reusing previous answers for matching fields
   - Mark these fields with `source: "schema_match"`
   - Only send non-matching fields to the cache/Applibot pipeline
4. If no match, proceed normally
```

#### [MODIFY] [`.agents/skills/fill-job-application/evaluator/instructions.md`](../.agents/skills/fill-job-application/evaluator/instructions.md)

Add a new Step 6.5 after "Cache Successful Answers":

```markdown
### 6.5 Store Form Schema

After caching successful answers, extract and store the form schema for
future pattern recognition:

1. Read the `form-pattern-recognizer` skill instructions
2. Extract a normalized schema from the fill plan + evaluation results
3. Store in `cache/form-schemas/<ats>-<company>-<timestamp>.json`
4. Update the ATS fingerprint database
```

---

### Component 4: Support for 5+ Major ATS Platforms

**Summary**: Extend the executor and planner with platform-specific handling for Greenhouse, Lever, Ashby (deepened), Workday, and BambooHR. The existing Indeed, Ashby, Proxify, and Google Forms notes are preserved and enhanced.

#### Supported Platform Matrix (Phase 2 target)

| # | Platform | URL Pattern | Auth Required | Form Type | Key Challenge |
|:--|:---------|:-----------|:-------------|:----------|:-------------|
| 1 | Indeed | `indeed.com/*`, `smartapply.indeed.com/*` | ✅ Session | Multi-page React | CDP fallback required |
| 2 | Greenhouse | `boards.greenhouse.io/*`, `job-boards.greenhouse.io/*` | ❌ Public | Single-page, iframes | Resume parsing, custom questions |
| 3 | Lever | `jobs.lever.co/*` | ❌ Public | Single-page | File uploads, location autocomplete |
| 4 | Ashby | `jobs.ashbyhq.com/*` | ❌ Public | Single-page React | Controlled inputs, location combobox |
| 5 | Workday | `*.myworkdayjobs.com/*` | ✅ Per-instance | Multi-page wizard | Account creation, complex sections |
| 6 | BambooHR | `*.bamboohr.com/careers/*` | ❌/✅ Varies | Single-page | Simpler forms, custom fields |

#### [MODIFY] [`.agents/skills/fill-job-application/SKILL.md`](../.agents/skills/fill-job-application/SKILL.md)

Expand the "Universal ATS & Platform Notes" section with detailed entries for each new platform:

**Greenhouse ATS (`boards.greenhouse.io`)**:
- **Form structure**: Typically single-page with sections for personal info, resume/cover letter upload, custom questions, EEO/OFCCP voluntary fields
- **Resume upload**: Accepts `.pdf`, `.doc`, `.docx`. Uses a standard file input
- **Custom questions**: Employer-defined, appear below the standard fields. High-value fields for Applibot
- **Location**: Often uses Google Places autocomplete. Type prefix, wait for suggestions, click match
- **Iframes**: Some Greenhouse embeds use iframes. Check for `iframe[src*="greenhouse"]` and switch context
- **No login required**: Applications are public. Email is collected in the form itself

**Lever ATS (`jobs.lever.co`)**:
- **Form structure**: Clean single-page form. Personal info → resume → cover letter → custom questions → optional links (LinkedIn, GitHub, portfolio)
- **Resume**: File upload (PDF preferred). Lever also parses the resume to pre-fill fields
- **Cover letter**: Textarea or file upload (varies by company configuration)
- **Custom questions**: Appear in a "Additional information" section. Can include dropdowns, text, multi-select
- **No login required**: Public forms

**Workday ATS (`*.myworkdayjobs.com`)**:
- **Form structure**: Multi-step wizard. Typical flow: Sign In/Create Account → My Information → My Experience → Application Questions → Voluntary Disclosures → Review
- **Account required**: Each company's Workday instance requires a separate account. The `platform-login` skill handles account creation with email verification via Gmail MCP
- **Complex sections**: Work Experience and Education sections are repeatable with "Add Another" buttons. Each entry has multiple sub-fields (title, company, start/end date, description)
- **Autosave**: Workday auto-saves progress. If interrupted, the agent can resume from where it left off
- **Custom dropdowns**: Workday uses custom dropdown components (not native `<select>`). Must click the trigger, wait for the listbox, and click the option
- **Source tracking**: Workday tracks "How Did You Hear About Us?" as a required dropdown with company-specific options

**BambooHR ATS (`*.bamboohr.com/careers`)**:
- **Form structure**: Simpler single-page form. Usually just personal info + resume + a few custom questions
- **Auth**: Some companies require account creation, most allow direct application
- **Resume**: Standard file upload
- **Custom questions**: Fewer than enterprise ATS platforms. Often just 2-3 screening questions

#### [NEW] `.agents/skills/fill-job-application/references/platform-quirks.md`

A consolidated reference document for executor-level platform quirks:

| Platform | Quirk | Handling |
|:---------|:------|:---------|
| Greenhouse | Google Places autocomplete for location | Type prefix → wait for listbox → click suggestion |
| Greenhouse | Iframe-embedded forms | Detect iframe, switch context |
| Lever | Resume parsing auto-fills fields | Check for pre-filled values before overwriting |
| Lever | Cover letter can be file or textarea | Detect input type from DOM |
| Workday | Custom dropdown components | Click trigger → wait for listbox → click option |
| Workday | Date fields use custom date picker | Navigate month/year → click day |
| Workday | "Add Another" for experience/education | Count resume entries, click add N times |
| Ashby | React controlled inputs | Prototype setter + synthetic events |
| Ashby | Location combobox | Type prefix → wait for `div[role="option"]` → click |
| BambooHR | Simpler native HTML forms | Standard Playwright fill usually works |
| Indeed | React + custom event system | CDP fallback via `cdp_utils.js` |

---

### Component 5: Cross-Application Memory Persistence

**Summary**: Evolve the current flat `field-answers.json` cache into a structured, bidirectional persistence layer that syncs between local cache and Applibot cloud memories. This enables answer reuse across machines and provides a feedback loop for improving Applibot's memory system.

#### [MODIFY] [`.agents/skills/fill-job-application/references/cache-schema.md`](../.agents/skills/fill-job-application/references/cache-schema.md)

Extend the cache schema with new fields for cross-application tracking:

```json
{
  "<normalized_key>": {
    "field_label": "Original Field Label Text",
    "canonical_name": "first_name",
    "value": "The answer value",
    "source": "applibot | ask_user | manual | cache | memory | schema_match",
    "last_used": "2026-08-27T18:30:00Z",
    "use_count": 5,
    "verified": true,
    "platforms_used": ["indeed", "greenhouse", "ashby"],
    "synced_to_cloud": false,
    "cloud_memory_id": null,
    "reusable": true,
    "category": "personal | professional | compensation | screening | preference"
  }
}
```

New fields:
- `canonical_name` — Maps to `form-pattern-recognizer`'s canonical field vocabulary
- `platforms_used` — Tracks which platforms this answer was verified on
- `synced_to_cloud` — Whether this answer has been pushed to Applibot memories
- `cloud_memory_id` — Applibot memory SHA256 ID if synced
- `reusable` — Whether this answer is safe to reuse across applications (false for JD-specific answers)
- `category` — Semantic category for grouping and analytics

#### [NEW] `.agents/skills/fill-job-application/scripts/memory-sync.md`

Instructions for the memory sync workflow:

**Local → Cloud sync (post-evaluation):**
1. After the evaluator caches successful answers, check each new entry
2. For entries where `reusable: true` and `use_count >= 2` and `synced_to_cloud: false`:
   - Format the answer as a memory string: `"<canonical_name>: <value>"`
   - Call `applibot_save_memory` with `format: true`
   - Store the returned memory ID in `cloud_memory_id`
   - Set `synced_to_cloud: true`
3. This ensures only battle-tested, multi-use answers get promoted to cloud

**Cloud → Local sync (pre-planning):**
1. During the planner's Step 5.5 (Pre-Fetch from Memory), results from `applibot_search_memories` are already being used
2. Extend this: if a memory search returns a result that doesn't exist in local cache, write it to cache with `source: "memory"`
3. This bootstraps the local cache for new machines or fresh installs

**Conflict resolution:**
- If local cache value differs from cloud memory value, prefer the more recently verified local value
- Log the conflict for user review
- Do not auto-overwrite cloud memories (they may have been manually edited)

#### [MODIFY] [`.agents/skills/fill-job-application/evaluator/instructions.md`](../.agents/skills/fill-job-application/evaluator/instructions.md)

Extend Step 6 (Cache Successful Answers) to include cloud sync:

```markdown
### 6.1 Sync Eligible Answers to Cloud

After updating the local cache, check for answers eligible for cloud sync:

1. Filter cache entries where:
   - `reusable: true`
   - `use_count >= 2` (used in at least 2 applications)
   - `synced_to_cloud: false`
   - `category` is one of: personal, professional, compensation, screening
2. For each eligible entry:
   - Call `applibot_save_memory` with the formatted answer text
   - Update `synced_to_cloud: true` and `cloud_memory_id` in cache
3. Report to user: "Synced N answers to Applibot cloud for cross-device reuse"
```

#### [MODIFY] [`.agents/skills/fill-job-application/planner/instructions.md`](../.agents/skills/fill-job-application/planner/instructions.md)

Extend Step 5.5 to write back cloud results to local cache:

```markdown
### 5.6 Bootstrap Local Cache from Cloud

After searching Applibot memories (Step 5.5), write any new results back
to the local cache:

1. For each memory search result not already in `field-answers.json`:
   - Normalize the field label to a cache key
   - Create a cache entry with `source: "memory"` and `synced_to_cloud: true`
2. This ensures the local cache is always at least as complete as cloud
```

---

## AGENTS.md Rule Additions

#### [MODIFY] [AGENTS.md](../AGENTS.md)

Add three new rules:

```markdown
11. **Platform Authentication**:
    - Always attempt session reuse (persistent browser profile) before credential login.
    - Never store passwords in plaintext in committed files (config.yaml is gitignored).
    - If CAPTCHA appears during login, pause and alert user immediately.
    - Workday instances require separate accounts per company.

12. **Gmail MCP Security**:
    - Gmail MCP uses `gmail.readonly` scope only — never sends or modifies emails.
    - OTP email searches are restricted to the last 5 minutes and known sender domains.
    - Every email access is logged (sender, subject, timestamp) for audit.
    - If no OTP email is found after 3 retries, alert the user.

13. **Cross-Application Memory Sync**:
    - Only answers with `use_count >= 2` and `reusable: true` are synced to Applibot cloud.
    - Local cache is authoritative for fresh answers; cloud is authoritative for manually edited memories.
    - Never overwrite cloud memories automatically — conflicts are logged for user review.
```

---

## File Summary

### New Files

| File | Purpose |
|:-----|:--------|
| `.agents/skills/platform-login/SKILL.md` | Main platform-login skill definition |
| `.agents/skills/platform-login/strategies/linkedin.md` | LinkedIn-specific login strategy |
| `.agents/skills/platform-login/strategies/glassdoor.md` | Glassdoor-specific login strategy |
| `.agents/skills/platform-login/strategies/workday.md` | Workday per-instance auth strategy |
| `.agents/skills/platform-login/strategies/indeed.md` | Indeed login strategy |
| `.agents/skills/platform-login/otp-handler.md` | OTP extraction via Gmail MCP |
| `mcp/gmail/README.md` | Gmail MCP setup documentation |
| `mcp/gmail/setup.sh` | Automated Gmail MCP setup script |
| `.agents/skills/form-pattern-recognizer/SKILL.md` | Main form-pattern-recognizer skill definition |
| `.agents/skills/form-pattern-recognizer/schemas/canonical-fields.json` | Canonical field name mappings |
| `.agents/skills/form-pattern-recognizer/schemas/ats-fingerprints.json` | ATS detection patterns |
| `.agents/skills/form-pattern-recognizer/scripts/schema-matcher.py` | Schema comparison utility |
| `.agents/skills/fill-job-application/references/platform-quirks.md` | Consolidated platform quirks reference |
| `.agents/skills/fill-job-application/scripts/memory-sync.md` | Memory sync workflow instructions |

### Modified Files

| File | Change |
|:-----|:-------|
| [`config/config.yaml`](../config/config.yaml) | Add `platforms` section with credential placeholders |
| [`AGENTS.md`](../AGENTS.md) | Add rules 11 (Platform Auth), 12 (Gmail Security), 13 (Memory Sync) |
| [`.agents/skills/fill-job-application/SKILL.md`](../.agents/skills/fill-job-application/SKILL.md) | Add platform-login reference, expand ATS platform notes |
| [`.agents/skills/fill-job-application/planner/instructions.md`](../.agents/skills/fill-job-application/planner/instructions.md) | Add Step 4.5 (schema matching) and Step 5.6 (cache bootstrap) |
| [`.agents/skills/fill-job-application/evaluator/instructions.md`](../.agents/skills/fill-job-application/evaluator/instructions.md) | Add Step 6.1 (cloud sync) and Step 6.5 (schema storage) |
| [`.agents/skills/fill-job-application/references/cache-schema.md`](../.agents/skills/fill-job-application/references/cache-schema.md) | Extend schema with cross-app fields |
| [`.gitignore`](../.gitignore) | Add browser-profiles, gmail-creds exclusions |

---

## Implementation Order

The five components have dependencies that dictate implementation order:

```mermaid
graph LR
    A["1. Gmail MCP<br/>Integration"] --> B["2. platform-login<br/>Skill"]
    C["3. form-pattern-<br/>recognizer Skill"] --> D["4. Cross-App<br/>Memory Persistence"]
    B --> E["5. ATS Platform<br/>Support"]
    D --> E
    
    style A fill:#4a9eff,color:#fff
    style B fill:#4a9eff,color:#fff
    style C fill:#50c878,color:#fff
    style D fill:#50c878,color:#fff
    style E fill:#ff6b6b,color:#fff
```

**Recommended sequence:**

1. **Gmail MCP Integration** (no dependencies, needed by platform-login)
2. **`form-pattern-recognizer` skill** (no dependencies, can develop in parallel with #1)
3. **`platform-login` skill** (depends on Gmail MCP for OTP)
4. **Cross-application memory persistence** (depends on form-pattern-recognizer for canonical names)
5. **ATS platform support** (depends on all above; the integration testing phase)

**Estimated effort**: Each component is 1-2 working sessions. Total: ~5-8 sessions.

---

## Verification Plan

### Automated Tests

- Extend existing test suite (`tests/test_mcp_server.py`) with Gmail MCP integration tests (mock Gmail API responses)
- Schema matcher unit tests: test normalization, Jaccard similarity, canonical field mapping
- Cache schema migration test: verify old `field-answers.json` format upgrades to new schema without data loss

### Manual Verification

**Per-platform smoke test** (one application each, with user watching headful browser):

| # | Platform | Test Case | What to Verify |
|:--|:---------|:----------|:---------------|
| 1 | Indeed | Apply to any job via Indeed SmartApply | Existing flow still works, session reuse |
| 2 | Greenhouse | Apply to a Greenhouse-hosted job | Public form fill, resume upload, custom questions |
| 3 | Lever | Apply to a Lever-hosted job | File upload, cover letter, location autocomplete |
| 4 | Ashby | Apply to an Ashby-hosted job | React controlled inputs, location combobox |
| 5 | Workday | Apply to a Workday-hosted job | Account creation, email verification, multi-step wizard |
| 6 | BambooHR | Apply to a BambooHR-hosted job | Simple form fill, custom questions |

**Cross-application test:**
1. Fill application on Greenhouse (cold start, no cache)
2. Fill application on Lever (verify schema matching proposes answer reuse)
3. Check `field-answers.json` has entries from both applications
4. Verify `synced_to_cloud: true` for entries with `use_count >= 2`
5. Delete local `field-answers.json`, verify cloud → local bootstrap on next application

**Login flow test:**
1. Test LinkedIn session reuse (manual login first, then automated session)
2. Test Workday account creation with Gmail OTP verification
3. Test CAPTCHA pause-and-alert behavior

---

## Borrowings from career-ops

> Analysis of [career-ops-hq/career-ops](https://github.com/career-ops-hq/career-ops) (cloned 2026-09-12). career-ops is a mature open-source job-search operations system focused on **discovery, evaluation, and tracking** — it intentionally avoids autonomous form filling. Its domain intelligence is the most battle-tested available and directly strengthens our Phase 2 components.

### 1. Bot Challenge & Anti-Detection Patterns → `platform-login` skill

**Source**: `liveness-core.mjs`, `liveness-browser.mjs`

Adopt the following into our `platform-login` skill and executor:

- **Bot challenge detection regexes** (`BOT_CHALLENGE_PATTERNS`): Cloudflare Turnstile ("just a moment", "checking your browser"), `cf-ray`, hCaptcha walls, "verify you are human". When any pattern matches the page body after navigation, the agent immediately pauses and alerts the user rather than retrying.
- **Headless evasion**: Use realistic desktop UA strings (`BROWSER_LIKE_USER_AGENT`), `locale: 'en-US'`, and jittered inter-request delays (`jitteredDelayMs` — random value in `[baseMs, 2*baseMs)`) to avoid WAF rate-limiting.
- **SSRF network guards** (`PRIVATE_HOST_PATTERNS`): Block navigation to loopback (`127.0.0.0/8`, `::1`, `0.0.0.0`), private ranges (`10.0.0.0/8`, `172.16-31.*`, `192.168.*`), and link-local (`169.254.*`, `fe80:`) addresses.

### 2. Native Gmail OAuth Client → Gmail MCP Integration

**Source**: `plugins/gmail/index.mjs`, `plugins/gmail/_helpers.mjs`

Replace the planned `@shinzolabs/gmail-mcp` third-party package with a native, zero-dependency OAuth implementation modeled on career-ops:

- **Direct REST client** (~100 lines): Exchange refresh token via `https://oauth2.googleapis.com/token`, then hit `https://gmail.googleapis.com/gmail/v1/users/me/messages` with paginated search queries. No npm dependency needed.
- **DMARC spoof check** (`isAuthenticEmail`): Before trusting an OTP email, verify the `Authentication-Results` header reports `dmarc=pass`. This prevents phishing emails from injecting fake verification codes.
- **Clean URL extraction**: Filter out tracking pixels, CDN images, unsubscribe links, and asset hosts when parsing email bodies for verification links.
- **Processed-message cursor**: Store processed message IDs in a local state file to avoid re-reading the same emails.

### 3. ATS Vendor Fingerprinting → `form-pattern-recognizer` skill

**Source**: `analyze-patterns.mjs` (`detectVendor`, `VENDOR_HOST_PATTERNS`)

Copy the exact host-matching patterns for our `ats-fingerprints.json`:

```javascript
// From career-ops analyze-patterns.mjs
{ id: 'greenhouse', test: (h) => /(^|\.)greenhouse\.io$/.test(h) },
{ id: 'lever',      test: (h) => h === 'jobs.lever.co' || h.endsWith('.lever.co') },
{ id: 'ashby',      test: (h) => h === 'jobs.ashbyhq.com' || h.endsWith('.ashbyhq.com') },
{ id: 'workday',    test: (h) => h.endsWith('.myworkdayjobs.com') || h.endsWith('.myworkdaysite.com') },
{ id: 'icims',      test: (h) => h.endsWith('.icims.com') },
```

Also adopt the "white-labeled ATS cannot be fingerprinted from URL" doctrine — SuccessFactors, UKG, Dayforce etc. must be identified by asking the user, not by guessing from the hostname.

### 4. Battle-Tested Platform Quirks → `references/platform-quirks.md`

**Source**: `modes/apply.md` (Known ATS Quirks section, Steps 5b–5d)

Merge these field-tested quirks into our executor reference:

| Platform | Quirk from career-ops | Action for our Executor |
|:---------|:---------------------|:-----------------------|
| **Lever** | hCaptcha intercepts programmatic clicks on checkboxes/radio buttons | Fill text/select/textarea only; list skipped checkboxes with recommended values for the user to tick manually |
| **Ashby** | Email-based candidate dedup per company — 2nd application silently merges | Before filling email, check if earlier application exists; suggest `user+tag@domain.com` alias |
| **Workday** | `onChange` doesn't fire on synthetic value set; Yes/No dropdown options swap order between questions | Type real keystrokes (focus → select-all → type); use type-ahead selection for dropdowns, not positional clicks |
| **Workable** | SPA re-renders invalidate element refs between fills | Re-query the DOM before each fill; never cache element handles across fields |
| **React-Select** | Component destroys/recreates internal DOM on every keystroke | Type character-by-character with ~100ms delays; re-snapshot after every selection |
| **Board → ATS redirect** | Branded career pages (Phenom, iCIMS, Radancy) redirect to different ATS on "Apply" click | After clicking Apply, re-fingerprint the destination URL before choosing fill tactics |
| **SuccessFactors** | Uploaded resume silently diverges from stored profile on re-upload | After submission, surface the "preview profile" step as a required check if available |
| **Large `<select>`** | Country/university dropdowns with 1000+ options flood agent context | Use `select_option` by value/label directly; never snapshot the full option list |

### 5. Knockout Pre-Scan & Legal Safeguards → Planner Instructions

**Source**: `modes/apply.md` Steps 5b, 5c, 5d; `templates/jurisdiction-prohibited-content.yml`; `templates/immigration-status-requirements.yml`

Add a new planner step (before generating answers) that scans for disqualifiers:

- **Step 5b (Knockout scan)**: Identify mandatory experience floors, degree requirements, work-auth/sponsorship filters, and salary floors. Cross-check against the user's resume. If a knockout mismatch is found, alert the user **before** spending tokens on answer generation.
- **Step 5c (Prohibited content warning)**: If the user's jurisdiction prohibits certain employer questions (e.g., salary history bans in California, "Canadian experience" requirements in Ontario), warn the user before answering. Never auto-skip or block — the user decides.
- **Step 5d (Immigration-status vs work-authorization)**: Distinguish between lawful authorization questions ("Are you authorized to work in X?") and unlawful status screening ("Are you a citizen or permanent resident?"). Warn on the latter.

### 6. Application Answer Persistence Format → Cache Schema

**Source**: `application-answers.mjs` (`normalizeApplicationAnswersSnapshot`)

Adopt the four-bucket answer normalization:
- `freeText` (label → answer, rendered as blockquotes)
- `selections` (label → selected value, rendered as compact lines)
- `fieldValues` (label → value, rendered as compact lines)
- `files` (label → path + version)

Plus the `needs_candidate_confirmation` flag contract: legal, demographic, work-auth, visa, salary, disability, veteran, and self-identification fields are **never** auto-answered without explicit user confirmation.

### 7. Anti-Hallucination Fact Verification (Future Phase)

**Source**: `verify-cv-facts.mjs`

A 1,274-line AST-level verifier that checks generated text against the user's source CV. It catches:
- Inflated metrics (e.g., "managed 45 staff" when source says 20)
- Fabricated tool names or direct-authorship claims
- Tool-prose padding words vs. genuine technical terms

Not in Phase 2 scope, but a strong candidate for our evaluator skill to adopt in Phase 3.

---

## Implementation Priority (Updated)

Incorporating the career-ops borrowings into the existing implementation order:

1. **Gmail MCP Integration** — Native OAuth client (based on career-ops `plugins/gmail/`) instead of third-party npm package
2. **`form-pattern-recognizer` skill** — Seed with career-ops ATS fingerprints and vendor detection patterns
3. **`platform-login` skill** — Include bot challenge detection, SSRF guards, and anti-detection patterns from career-ops
4. **Platform quirks reference** — Merge career-ops ATS quirks into `references/platform-quirks.md`
5. **Knockout pre-scan & legal checks** — Add Steps 5b/5c/5d to planner instructions
6. **Cross-application memory persistence** — Adopt career-ops answer normalization buckets
7. **ATS platform support** — Integration testing with the strengthened foundation
