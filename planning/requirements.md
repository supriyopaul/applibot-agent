# Applibot Agent — Requirements Document

## 1. Executive Summary

### Problem Statement
Job seekers spend 30-60 minutes per application filling repetitive forms, re-entering the same information, logging into multiple platforms, and customizing the same materials. Existing tools (like Applibot's chrome extension) still require manual copy-paste. There is no end-to-end agentic system that can **navigate to a job URL, log in, read the form, fetch the right data, fill it, and submit** — all while the user watches.

### Proposed Solution
**applibot-agent** is an agentic system that combines:
- **Applibot's RAG backend** (resume, memories, content generation) exposed as an MCP server
- **Browser automation** via Playwright MCP in headful mode (user can watch)
- **Email access** via Gmail MCP (for OTP/verification flows)
- **A set of purpose-built skills** that evolve over time to handle different job platforms

The agent plans the entire application fill in one shot, executes it, and evaluates the result — requesting human input only when absolutely necessary.

### Success Criteria
- Agent fills 80%+ of fields without human intervention on supported platforms
- End-to-end fill time under 3 minutes for a standard application
- Token consumption < 50K tokens per application (planning + execution + verification)
- Reuses profile data across applications with zero re-entry
- Works with LinkedIn, Glassdoor, Workday, Greenhouse, Lever, and direct company portals

---

## 2. User Experience & Functionality

### User Personas

| Persona | Description | Key Need |
|:---|:---|:---|
| **Active Job Seeker** | Applying to 10+ jobs/week | Speed and accuracy; wants to watch, not intervene |
| **Passive Browser** | Found one interesting role, wants quick apply | Minimal setup, one-shot fill |
| **Applibot Power User** | Already uses applibot.io for resume/cover letters | Seamless integration with existing data |
| **Agent Developer** | Building/improving skills for the system | Clear APIs, good logs, skill creation tooling |

### User Stories

#### Core Flow
- **US-1**: As a job seeker, I want to give the agent a job URL and have it fill the entire application so I don't have to do it manually.
- **US-2**: As a user, I want to watch the agent work in a headful browser so I can see what it's doing and intervene if needed.
- **US-3**: As a user, I want the agent to ask me for input only for fields it truly can't answer (salary expectations, specific preferences) rather than interrupting constantly.
- **US-4**: As a user, I want the agent to plan all field fills upfront, expand all form sections, then execute in one shot — not field-by-field with LLM calls.

#### Platform Handling
- **US-5**: As a user, if I give a LinkedIn/Glassdoor job URL, the agent should handle login (using my saved session/cookies) before proceeding.
- **US-6**: As a user, if the application requires signing up with email + OTP, the agent should read my email to get the OTP and complete signup.
- **US-7**: As a user, the agent should recognise when it's on a known platform (Workday, Greenhouse, Lever) and apply optimized strategies.

#### Data & Memory
- **US-8**: As a user, I want the agent to remember my answers from previous applications so it can reuse them automatically.
- **US-9**: As a user, all my data should come from Applibot (resume, memories) without having to enter it again.
- **US-10**: As a user, I want the agent to learn which answers work best for me over time.

#### Applibot Improvement
- **US-11**: As the Applibot maintainer, I want the agent to identify gaps in Applibot's capabilities and recommend issues, features, and improvements.
- **US-12**: As an agent developer, I want detailed logs and traces for every application attempt so I can debug and improve the skills.

### Non-Goals (v1)
- Bulk/mass application submission (automated spray-and-pray)
- Mobile browser support
- Resume/cover letter generation (handled by existing Applibot)
- Job search and discovery (agent only fills, doesn't find jobs)

---

## 3. System Architecture

### High-Level Architecture

```mermaid
graph TB
    subgraph "User's Machine"
        AGENT["🤖 Agent Runtime<br/>(Antigravity / Claude Code)"]
        BROWSER["🌐 Headful Browser<br/>(Playwright)"]
        USER["👤 User<br/>(watches browser)"]
    end

    subgraph "MCP Servers"
        APPLIBOT_MCP["📋 Applibot MCP<br/>(resume, memories, form-fill)"]
        PLAYWRIGHT_MCP["🎭 Playwright MCP<br/>(browser automation)"]
        GMAIL_MCP["📧 Gmail MCP<br/>(OTP, verification)"]
    end

    subgraph "Skills"
        SKILL_FILL["🔧 form-fill<br/>(platform-specific)"]
        SKILL_LOGIN["🔑 platform-login<br/>(session management)"]
        SKILL_PLAN["📝 application-planner<br/>(one-shot planning)"]
        SKILL_EVAL["✅ fill-evaluator<br/>(verification)"]
        SKILL_FEEDBACK["💡 applibot-feedback<br/>(improvement recs)"]
    end

    subgraph "External"
        APPLIBOT_API["Applibot Backend<br/>(applibot.io / localhost)"]
        GMAIL_API["Gmail API"]
        JOB_SITE["Job Application Site"]
    end

    AGENT --> APPLIBOT_MCP
    AGENT --> PLAYWRIGHT_MCP
    AGENT --> GMAIL_MCP
    AGENT --> SKILL_FILL
    AGENT --> SKILL_LOGIN
    AGENT --> SKILL_PLAN
    AGENT --> SKILL_EVAL
    AGENT --> SKILL_FEEDBACK

    APPLIBOT_MCP --> APPLIBOT_API
    PLAYWRIGHT_MCP --> BROWSER
    GMAIL_MCP --> GMAIL_API
    BROWSER --> JOB_SITE
    USER -.->|watches| BROWSER
```

### Execution Pipeline

```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant P as Planner Skill
    participant B as Browser (Playwright MCP)
    participant AB as Applibot MCP
    participant G as Gmail MCP
    participant E as Evaluator Skill

    U->>A: "Fill this job: <URL>"
    A->>B: Navigate to URL
    B-->>A: Page snapshot

    alt Platform requires login
        A->>B: Check login state
        B-->>A: Not logged in
        A->>B: Login flow (cookies / credential)
        opt OTP required
            A->>G: Search for OTP email
            G-->>A: OTP code
            A->>B: Enter OTP
        end
    end

    A->>P: Plan application fill
    P->>B: Snapshot all form fields (expand sections)
    B-->>P: Complete field inventory
    P->>AB: Get resume, memories, form-fill answers
    AB-->>P: User data + generated answers
    P->>AB: Check application history for similar forms
    AB-->>P: Previous answers for matching fields
    P-->>A: Fill plan (field → value mapping)

    Note over A,U: Agent asks user for<br/>ambiguous fields only

    A->>B: Execute fill plan (batch)
    B-->>A: Fill complete

    A->>E: Evaluate filled form
    E->>B: Screenshot + snapshot
    E-->>A: Evaluation report
    A-->>U: "Application filled. Review and submit."
```

---

## 4. Component Specifications

### 4.1 Applibot MCP Server `[NEW]`

An MCP server that wraps the Applibot REST API, exposing its capabilities as MCP tools. The MCP server lives in its own top-level directory (`mcp/applibot/`) to keep it cleanly separated from agent skills and config.

#### Complete Toolset (32 Tools)

All tools follow the standard `{service}_{action}_{resource}` naming convention with the `applibot_` prefix to prevent collisions with other MCP servers (like Playwright and Gmail). Every tool includes FastMCP annotations (`readOnlyHint`, `destructiveHint`, `idempotentHint`) and supports dual output formats (`json` and `markdown`).

##### 1. Resume Management
| Tool Name | Status | Description | Maps to Endpoint |
|:---|:---|:---|:---|
| `applibot_get_resume` | ✅ Active | Fetch user's latest or specific resume text | `GET /resumes/latest`, `GET /resumes/{id}` |
| `applibot_list_resumes` | ✅ Active | List all stored resumes with IDs and metadata | `GET /resumes/` |
| `applibot_upload_resume` | ✅ Active | Upload new resume text or update current active resume | `POST /resumes/` |
| `applibot_delete_resume` | ✅ Active | Delete a resume by its numeric ID | `DELETE /resumes/{resume_id}` |
| `applibot_get_resume_status` | ✅ Active | Check if user has uploaded a valid resume | `GET /user/resume-status` |

##### 2. Memory Management
| Tool Name | Status | Description | Maps to Endpoint |
|:---|:---|:---|:---|
| `applibot_list_memories` | ✅ Active | List all stored memories with pagination | `GET /memories/` |
| `applibot_search_memories` | ✅ Active | Semantic MMR search across user memories | `GET /memories/search` |
| `applibot_save_memory` | ✅ Active | Store a new memory item (with optional LLM formatting) | `POST /memories/` |
| `applibot_format_memory` | ✅ Active | Clean, normalize, and format unformatted memory text with LLM | `POST /memories/format` |
| `applibot_delete_memory` | ✅ Active | Delete a stored memory item by its SHA256 ID | `DELETE /memories/{info_id}` |
| `applibot_bulk_create_memories` | ✅ Active | Import a batch list of memories simultaneously | `POST /memories/bulk` |
| `applibot_export_memories` | ✅ Active | Export all user memories in JSON, CSV, or Text format | `GET /memories/export` |

##### 3. Application & Content Generation
| Tool Name | Status | Description | Maps to Endpoint |
|:---|:---|:---|:---|
| `applibot_form_fill_structured` | ✅ Active | Batch structured field-to-answer mapping (local counterpart: `applibot_render_form_fill_structured`) | `POST /form-fill/structured` |
| `applibot_form_fill` | ❌ **Deleted** | Legacy unstructured Q&A form fill (removed) | `POST /form-fill/` |
| `applibot_match_details` | ✅ Active | Analyze resume vs job description fit and keywords | `POST /match-details/` |
| `applibot_generate_cover_letter` | ✅ Active | Generate tailored cover letter text | `POST /cover-letter/` |
| `applibot_generate_eoi` | ✅ Active | Generate Expression of Interest / cold outreach letter | `POST /expression-of-interest/` |
| `applibot_generate_ats_resume` | ✅ Active | Generate ATS-optimized resume markdown tailored to JD | `POST /ats-resume/` |
| `applibot_generate_dm_reply` | ✅ Active | Generate professional reply to recruiter/hiring manager LinkedIn DM | `POST /dm-reply/` |
| `applibot_ask` | ✅ Active | Natural language Q&A against stored user profile | `POST /ask/` |
| `applibot_extract_meta` | ✅ Active | Extract structured metadata from a job description | `POST /extract-meta/` |

##### 4. User Profile & API Key Management
| Tool Name | Status | Description | Maps to Endpoint |
|:---|:---|:---|:---|
| `applibot_validate_token` | ✅ Active | Validate configured JWT authentication token | `GET /validate-token` |
| `applibot_get_user_details` | ✅ Active | Fetch user account details, subscription status, and usage credits | `GET /user/details` |
| `applibot_get_api_key` | ✅ Active | Check if user has configured custom OpenAI BYOK API key | `GET /user/api-key` |
| `applibot_update_api_key` | ✅ Active | Set/update custom OpenAI API key | `PATCH /user/api-key` |
| `applibot_delete_api_key` | ✅ Active | Remove custom OpenAI API key | `DELETE /user/api-key` |

##### 5. History, Analytics & Feedback
| Tool Name | Status | Description | Maps to Endpoint |
|:---|:---|:---|:---|
| `applibot_get_history` | ✅ Active | Fetch past generation records with pagination & action filtering | `GET /history/` |
| `applibot_get_history_detail` | ✅ Active | Fetch complete record for a specific generation by ID | `GET /history/{generation_id}` |
| `applibot_get_history_analytics` | ✅ Active | Aggregate analytics over past generations | `GET /history/analytics` |
| `applibot_set_history_favorite` | ✅ Active | Toggle favorite bookmark flag on a generation | `PATCH /history/{generation_id}/favorite` |
| `applibot_submit_history_feedback` | ✅ Active | Submit rating and comment feedback on generation output | `POST /history/{generation_id}/feedback` |
| `applibot_delete_history` | ✅ Active | Delete single record or bulk delete list of IDs | `DELETE /history/{id}`, `POST /history/bulk-delete` |

#### MCP Resources to Expose

In addition to tools, the MCP server registers fast read-only resources:
- `applibot://resume/latest` — Instant access to the latest resume markdown
- `applibot://memories/summary` — Quick index of stored user memories

> [!WARNING]
> **Deprecated endpoints**: `form_fill` (unstructured) is marked for deprecation. The old endpoint accepts raw text and returns raw text. The newer `form_fill_structured` endpoint accepts a list of `{field_name, field_type, options?, context?}` objects and returns `{field_name: answer}` mappings. Both are exposed in the MCP during the transition period — new skills should exclusively use `form_fill_structured`.

#### Configuration

The MCP connects to the **hosted** `applibot.io` backend by default. A local instance can be configured for development.

```yaml
# mcp-config for applibot
applibot:
  command: "python"
  args: ["-m", "applibot_mcp", "--config", "config.yaml"]
  env:
    APPLIBOT_URL: "https://applibot.io"
    APPLIBOT_TOKEN: "<user-jwt-token>"
```

#### Token Efficiency
- Resume and memories should be cached locally after first fetch
- `form_fill_structured` tool should accept batch questions, not one-at-a-time
- Tool responses should be compact (no verbose wrappers)

---

### 4.2 Browser Automation (Playwright MCP)

Use the official `@playwright/mcp` in **headful mode** so the user can watch.

#### Configuration
```json
{
  "mcpServers": {
    "playwright": {
      "command": "npx",
      "args": ["@playwright/mcp@latest", "--headless=false"]
    }
  }
}
```

#### Key Capabilities Needed
- **Snapshot mode** (primary): Read accessibility tree, 200-400 tokens per snapshot
- **Vision mode** (fallback): For CAPTCHAs, non-standard UIs
- **Persistent sessions**: Store cookies/profiles in `~/.applibot-agent/browser-profiles/`
- **Form interaction**: Click, type, select dropdowns, upload files, check boxes
- **Section expansion**: Click "show more", "add another", expand collapsed sections before reading

#### Session Management Strategy
```
~/.applibot-agent/
├── browser-profiles/
│   ├── linkedin/        # Persistent browser context
│   ├── glassdoor/
│   └── default/
├── application-cache/
│   ├── workday-form-schema.json
│   ├── greenhouse-form-schema.json
│   └── field-answer-history.json
└── config.yaml
```

---

### 4.3 Gmail MCP (Email/OTP)

For applications that require email-based signup/verification.

#### Configuration
```json
{
  "mcpServers": {
    "gmail": {
      "command": "npx",
      "args": ["@anthropic/gmail-mcp@latest"],
      "env": {
        "GMAIL_OAUTH_CREDENTIALS": "~/.applibot-agent/gmail-creds.json"
      }
    }
  }
}
```

#### Required Capabilities
- `search_emails`: Search for recent OTP/verification emails by subject/sender
- `read_email`: Read email body to extract OTP codes
- Scoped to `gmail.readonly` — never sends emails

#### Security
- OAuth 2.0 with minimal scopes (`gmail.readonly`)
- Credentials stored locally, never transmitted
- Agent logs all email access for audit trail

---

### 4.4 Skills

Skills live in `.agents/skills/` and are the core intelligence of the system. They should be perfected over time using the skill-creator workflow.

#### Skill: `application-planner`
**Purpose**: Given a form snapshot, produce a complete fill plan before execution.

Key behaviors:
- Expand ALL collapsed sections first
- Inventory every field (label, type, required, current value, options)
- **Identify non-mandatory / skippable fields**: Determine which optional fields are not relevant to the specific job application and can be safely skipped. Fields like "How did you hear about us?", optional demographic surveys, or voluntary self-identification sections should be flagged as `skippable` with a reason.
- **Handle repeatable / expandable sections**: Some forms have "Add another" buttons for sections like work experience, education, certifications, or references. The planner must:
  1. Assess how many entries the user's data supports (e.g., 3 work experiences from resume)
  2. Determine the optimal number of additions (e.g., add 2 more sections if 3 entries exist and 1 section is already visible)
  3. Include the expansion actions in the fill plan *before* the field fill actions
- Match each field to a data source (resume, memory, history, or "ask user")
- Batch-fetch all answers from Applibot MCP in one call (using `form_fill_structured`)
- Produce a `fill_plan.json`:
  ```json
  {
    "expand_actions": [
      {
        "section": "Work Experience",
        "action": "click_add",
        "selector": "#add-work-experience",
        "count": 2,
        "reason": "Resume has 3 entries, 1 section already visible"
      }
    ],
    "fields": [
      {
        "selector": "#first-name",
        "label": "First Name",
        "type": "text",
        "required": true,
        "skippable": false,
        "value": "Alex",
        "source": "resume",
        "confidence": 0.99
      },
      {
        "selector": "#referral-source",
        "label": "How did you hear about us?",
        "type": "select",
        "required": false,
        "skippable": true,
        "skip_reason": "Optional field, not relevant to application strength",
        "value": null,
        "source": "skip",
        "confidence": 1.0
      },
      {
        "selector": "#salary-expectation",
        "label": "Expected Salary",
        "type": "text",
        "required": false,
        "skippable": false,
        "value": null,
        "source": "ask_user",
        "confidence": 0.0,
        "reason": "Not found in resume or memories"
      }
    ]
  }
  ```

#### Skill: `platform-login`
**Purpose**: Handle login/signup for various job platforms.

Key behaviors:
- Detect platform from URL (linkedin.com, glassdoor.com, myworkdayjobs.com, etc.)
- Check for existing session in browser profile
- If logged out, attempt login with stored credentials
- Handle 2FA/OTP by invoking Gmail MCP
- Handle CAPTCHAs: pause and ask user for help, or use vision mode
- Store session cookies after successful login

#### Skill: `form-fill-executor`
**Purpose**: Execute a fill plan produced by the planner.

Key behaviors:
- Execute fills in DOM order (top to bottom)
- Handle different field types: text, select/dropdown, radio, checkbox, file upload, date picker
- For file uploads: use resume PDF from Applibot
- After filling, scroll through the entire form to capture the final state
- Do NOT submit — always leave final submission to the user

#### Skill: `fill-evaluator`
**Purpose**: Verify the quality of a filled form.

Key behaviors:
- Take a snapshot after filling
- Compare filled values against the plan
- Check for validation errors (red borders, error messages)
- Check for unfilled required fields
- Produce an evaluation report with pass/fail per field
- Suggest corrections

#### Skill: `applibot-feedback`
**Purpose**: Identify improvements for the Applibot product itself.

Key behaviors:
- Track which form questions Applibot couldn't answer
- Track which memory types are most requested but missing
- Track API pain points (slow responses, missing fields, awkward schemas)
- Produce monthly improvement reports
- Suggest new memory templates for common form patterns
- File GitHub issues with concrete reproduction steps

#### Skill: `form-pattern-recognizer`
**Purpose**: Recognize similar forms across applications and reuse data.

Key behaviors:
- After each successful fill, store a normalized form schema
- When encountering a new form, compare against known schemas
- If similarity > 80%, propose reusing previous answers
- Track which platforms use which ATS (Workday, Greenhouse, Lever, etc.)
- Build a local knowledge base of form patterns

---

## 5. Token Efficiency Strategy

The system must be aggressive about token conservation:

| Strategy | Savings |
|:---|:---|
| **Snapshot mode** over vision mode | ~10x fewer tokens per page read |
| **Batch field planning** (one LLM call for all fields) | ~5x vs field-by-field |
| **Cached resume/memories** (fetch once, reuse) | Eliminates redundant API calls |
| **Form schema reuse** (known platforms) | Skip full form analysis on repeat visits |
| **Compact tool responses** (no verbose JSON wrappers) | ~2x savings on MCP responses |
| **Plan-then-execute** (not observe-act loop per field) | ~3x fewer LLM roundtrips |

**Target budget**: < 50K tokens per application

---

## 6. Data Flow & Storage

### Application History
```
~/.applibot-agent/
├── history/
│   ├── 2026-08-08_linkedin_google-swe.json
│   ├── 2026-08-08_workday_meta-pm.json
│   └── ...
├── field-knowledge/
│   ├── common-fields.json         # "First Name" → "Alex"
│   ├── platform-specific.json     # Workday "Are you authorized..." → "Yes"
│   └── user-preferences.json      # Salary, relocation, visa status
└── form-schemas/
    ├── workday-v1.json
    ├── greenhouse-v2.json
    └── lever-v1.json
```

### Memory Lifecycle
1. **First application**: Agent fetches all data from Applibot, fills form, stores answers locally
2. **Second application**: Agent checks local history first, only calls Applibot for missing fields
3. **N-th application**: Most fields answered from local cache, Applibot called only for JD-specific content (cover letter, match analysis)

---

## 7. Relevant Tools & Dependencies

### Must-Have

| Tool | Purpose | Source |
|:---|:---|:---|
| **Playwright MCP** | Browser automation (headful) | `@playwright/mcp` (npm) |
| **Applibot MCP** | RAG data access | Custom (to build) |
| **Gmail MCP** | OTP/email verification | Community or custom |

### Evaluate & Consider

| Tool | Purpose | Why Consider |
|:---|:---|:---|
| **browser-use** | Python agent framework for browser | Full agent loop, popular for form filling |
| **Stagehand** | Resilient browser automation SDK | Natural language selectors, anti-breakage |
| **Skyvern** | AI form-filling agent | CAPTCHA handling, 2FA, visual reasoning |
| **Browserbase** | Cloud browser infrastructure | Scaling, persistent sessions, stealth |
| **obra/superpowers** | Battle-tested agent skills | TDD patterns, debugging workflows |

### GitHub Repos to Study

| Repo | Relevance |
|:---|:---|
| `browser-use/browser-use` | Agent patterns for form-filling |
| `Skyvern-AI/skyvern` | Form detection, CAPTCHA, 2FA handling |
| `browserbase/stagehand` | Resilient selectors, natural language DOM |
| `anthropics/skills` | Skill authoring patterns |
| `Dinesh-Satram/job_application_agent_SL` | LinkedIn Easy Apply agent |
| `anthropic-community/mcp` | MCP server patterns and reference implementations |

---

## 8. Risks & Mitigations

| Risk | Impact | Mitigation |
|:---|:---|:---|
| **Platform TOS violations** (LinkedIn, Glassdoor) | Account ban | Human-level pacing, headful browser, no mass automation |
| **CAPTCHAs blocking automation** | Failed applications | Human-in-the-loop fallback, vision mode |
| **Form layouts changing frequently** | Broken selectors | Accessibility-tree based filling (not CSS selectors) |
| **OTP email access too broad** | Security risk | `gmail.readonly` scope only, audit logging |
| **Token budget exceeded** | Slow, expensive fills | Batch planning, caching, schema reuse |
| **Anti-bot detection** | Blocked sessions | Persistent browser profiles, behavioral mimicry, residential setup |

---

## 9. Phased Rollout

### Phase 0: Foundation (Completed)
- [x] Repository setup with skills infrastructure
- [x] **Applibot MCP server** — wrap core API endpoints (in `mcp/applibot/`)
- [x] **Project skeleton** — config, directory structure, MCP wiring
- [x] **Config template** — create `config/config.template.yaml` with documented placeholders for Applibot token, platform credentials (LinkedIn, Glassdoor), and Gmail OAuth paths
- [x] **Automated & manual testing** — test suite passes all 6 tests, agent can call Applibot tools

### Phase 1: MVP (Single Platform)
- [ ] **application-planner** skill — plan fills from form snapshot
- [ ] **form-fill-executor** skill — execute fill plan in browser
- [ ] **fill-evaluator** skill — verify fill quality
- [ ] Pick one target platform (e.g., Greenhouse) and get end-to-end working
- [ ] Basic field answer caching

### Phase 2: Multi-Platform
- [ ] **platform-login** skill — handle auth for LinkedIn, Glassdoor, Workday
- [ ] **Gmail MCP integration** — OTP handling
- [ ] **form-pattern-recognizer** skill — schema matching and reuse
- [ ] Support 5+ ATS platforms
- [ ] Cross-application memory persistence

### Phase 3: Intelligence
- [ ] **applibot-feedback** skill — product improvement recommendations
- [ ] Smart field matching (salary negotiation context, visa preferences)
- [ ] Application success tracking
- [ ] Skill performance benchmarking and iteration

---

## 10. Open Questions

> [!NOTE]
> **Q1** ✅ **Resolved**: The Applibot MCP connects to the **hosted `applibot.io`** backend. A local instance can be configured for development by overriding `APPLIBOT_URL` in config.

> [!NOTE]
> **Q2** ✅ **Resolved**: Store platform credentials (LinkedIn, Glassdoor) in the **config file** (`config/config.template.yaml`). Persistent browser sessions are used as the primary mechanism, with stored credentials as fallback for re-login. A config template with documented placeholders is provided.

> [!NOTE]
> **Q3** ✅ **Resolved**: **Keep it simple and accept occasional failures.** No browser fingerprint stealth or user-agent spoofing. If a platform blocks automation, the agent logs it and notifies the user. Human-level pacing in headful mode is sufficient.

> [!NOTE]
> **Q4** ✅ **Resolved**: The MCP exposes **both** endpoints during the transition period:
> - `form_fill` (⚠️ deprecated) — accepts unstructured text, returns unstructured text
> - `form_fill_structured` (✅ preferred) — accepts `{field_name, field_type, options?, context?}`, returns `{field_name: answer}` mappings
>
> Old paths are marked as deprecated in the MCP tool table. New skills must use `form_fill_structured` exclusively.

> [!IMPORTANT]
> **Q5**: Should application history and field caches sync to Applibot's cloud, or stay purely local on the user's machine?

---

## 11. Repository Structure (Proposed)

```
applibot-agent/
├── .agents/
│   └── skills/
│       ├── application-planner/
│       │   └── SKILL.md
│       ├── form-fill-executor/
│       │   └── SKILL.md
│       ├── fill-evaluator/
│       │   └── SKILL.md
│       ├── platform-login/
│       │   └── SKILL.md
│       ├── form-pattern-recognizer/
│       │   └── SKILL.md
│       ├── applibot-feedback/
│       │   └── SKILL.md
│       ├── doc-coauthoring/        # (existing)
│       ├── find-skills/            # (existing)
│       ├── humanizer/              # (existing)
│       ├── prd/                    # (existing)
│       └── skill-creator/          # (existing)
├── mcp/                            # MCP servers (each in its own subfolder)
│   └── applibot/                   # Applibot MCP server
│       ├── __init__.py
│       ├── __main__.py
│       ├── server.py
│       ├── tools.py
│       └── config.py
├── planning/                       # This document lives here
│   └── requirements.md
├── config/
│   ├── mcp-servers.json            # MCP server configs
│   ├── config.template.yaml        # Config template with placeholders
│   └── agent-config.yaml           # Agent preferences
├── AGENTS.md                       # Project-level agent rules
└── README.md
```
