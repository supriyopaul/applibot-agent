# Applibot Agent — Research Notes

## Ecosystem Analysis

### Tools Evaluated

#### 1. Playwright MCP (`@playwright/mcp`)
- **Verdict**: ✅ Primary browser automation layer
- **Why**: Industry standard for AI-driven browser automation in 2026. Accessibility tree (snapshot mode) is hugely token-efficient (~200-400 tokens vs screenshots). Supports headful mode natively. Official support from Microsoft.
- **Key features**: Snapshot mode, vision fallback, persistent sessions, cookie management, file upload
- **Concern**: Shadow DOM support may need custom JS for some modern ATS platforms

#### 2. browser-use (`browser-use/browser-use`)
- **Verdict**: 🟡 Consider for agent loop patterns
- **Why**: Popular Python framework for building agents that browse. Good patterns for observe-plan-act loops. MIT licensed.
- **Trade-off**: Adds a Python dependency layer on top of Playwright. May be overkill if we're building skills directly.
- **Best use**: Study their agent loop patterns, especially for form filling

#### 3. Stagehand (`browserbase/stagehand`)
- **Verdict**: 🟡 Evaluate for resilient selector resolution
- **Why**: Uses natural language instead of CSS selectors — more resilient to layout changes. TypeScript SDK.
- **Trade-off**: Tied to Browserbase ecosystem. Extra cost if using cloud infra.
- **Best use**: Study their "act" and "extract" patterns for form interaction

#### 4. Skyvern (`Skyvern-AI/skyvern`)
- **Verdict**: 🟡 Study for CAPTCHA and 2FA handling
- **Why**: Has built-in CAPTCHA solving, 2FA/TOTP handling, multi-page form navigation. Uses vision + LLM.
- **Trade-off**: AGPL-3.0 license (viral). Heavy infrastructure requirements.
- **Best use**: Study their auth flow patterns, not use directly

#### 5. Gmail MCP
- **Verdict**: ✅ Required for OTP flows
- **Options**: Google's official remote MCP (Developer Preview), or community implementations
- **Security**: Must use OAuth 2.0 with `gmail.readonly` scope only
- **Concern**: Token persistence, security audit trail

#### 6. obra/superpowers
- **Verdict**: 🟡 Study for skill patterns
- **Why**: Battle-tested skill authoring patterns for coding agents. TDD workflows.
- **Best use**: Inspiration for skill structure and testing methodology

---

### Applibot API Surface (for MCP)

Current endpoints that matter most for the agent:

| Priority | Endpoint | What it does |
|:---|:---|:---|
| P0 | `POST /form-fill/` | Core: takes form text, returns Q&A pairs |
| P0 | `GET /resumes/latest` | Gets user's current resume |
| P0 | `GET /memories/search` | Semantic search across stored info |
| P0 | `GET /memories/` | List all memories |
| P1 | `POST /match-details/` | Analyse resume vs JD fit |
| P1 | `POST /cover-letter/` | Generate cover letter |
| P1 | `POST /ats-resume/` | Generate ATS resume |
| P1 | `POST /ask/` | Natural language Q&A from user data |
| P2 | `POST /memories/` | Store new memory |
| P2 | `POST /extract-meta/` | Extract metadata from JD |
| P2 | `GET /history/` | Past generations |

### Platform Detection Heuristics

| Platform | URL Pattern | ATS Type |
|:---|:---|:---|
| LinkedIn | `linkedin.com/jobs/*` | LinkedIn Easy Apply / external |
| Glassdoor | `glassdoor.com/job-listing/*` | Redirect to company ATS |
| Workday | `*.myworkdayjobs.com/*` | Workday |
| Greenhouse | `boards.greenhouse.io/*` | Greenhouse |
| Lever | `jobs.lever.co/*` | Lever |
| Ashby | `jobs.ashbyhq.com/*` | Ashby |
| BambooHR | `*.bamboohr.com/careers/*` | BambooHR |

### Token Budget Analysis

Estimated per-application token costs:

| Step | Tokens (est.) |
|:---|:---|
| Page navigation + snapshot | 400-800 |
| Form field inventory (expanded) | 2,000-5,000 |
| Applibot form-fill call | 3,000-8,000 |
| Fill plan generation | 2,000-4,000 |
| Fill execution (batch) | 500-1,000 |
| Verification snapshot | 400-800 |
| Evaluation | 1,000-2,000 |
| **Total** | **~10K-22K** |

The "plan everything, execute in batch" approach is significantly cheaper than the naive "read field, think, fill, repeat" loop which would cost 50-100K+ tokens.

---

### Key Architectural Decisions

1. **Snapshot mode first, vision fallback**: Accessibility tree is 10x cheaper and more reliable than screenshots
2. **Plan-then-execute, not observe-act loop**: One planning LLM call for all fields, then batch mechanical execution
3. **Local cache + Applibot cloud**: Profile data cached locally after first fetch, Applibot for JD-specific generation
4. **Persistent browser profiles per platform**: Avoid re-login on every run
5. **Human-in-the-loop for submission**: Agent fills but never clicks "Submit"
6. **Skills as the abstraction layer**: Each concern (login, fill, evaluate) is a separate skill that can be tested and improved independently
