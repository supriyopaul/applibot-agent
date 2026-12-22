---
name: fill-job-application
description: >-
  Automate filling a job application form end-to-end using Applibot MCP and
  Playwright MCP. Use this skill whenever the user wants to apply to a job,
  fill a job application, fill an application form, auto-fill a career page,
  or asks you to help with a job posting URL (Indeed, Greenhouse, Lever,
  Workday, LinkedIn, etc.). This skill handles the full pipeline: planning
  what to fill, executing the fill, and verifying the result. It NEVER submits
  the application — the user always reviews and clicks Submit.
---

# Fill Job Application

Orchestrates the complete job application fill pipeline using three phases:
**Plan → Execute → Evaluate**. Each phase has its own detailed instructions
in a subfolder.

## Prerequisites

Before starting, confirm the following:

1. **Applibot MCP is connected** — the agent has access to `applibot_*` tools
2. **Playwright MCP is connected** — the agent has access to browser automation tools (`browser_snapshot`, `browser_click`, `browser_fill`, etc.)
3. **The job application page is open** in the Playwright-controlled headful browser
4. **The user has provided or confirmed the job URL**
5. **Gmail MCP is configured** (only needed if the platform requires OTP/2FA)
   — see `mcp/gmail/README.md` for setup

If any prerequisite is missing, inform the user and help them set it up before
proceeding.

### Related Skills & References

- **[`platform-login`](../platform-login/SKILL.md)** — handles authentication
  for platforms that require login (LinkedIn, Glassdoor, Workday, Indeed)
- **[`form-pattern-recognizer`](../form-pattern-recognizer/SKILL.md)** — ATS
  fingerprinting, schema matching, and canonical field normalization
- **[Platform Quirks Reference](references/platform-quirks.md)** — battle-tested
  workarounds for each ATS platform (Greenhouse, Lever, Ashby, Workday, etc.)

---

## Pipeline Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                    FILL JOB APPLICATION PIPELINE                    │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  Phase 1: PLAN          Phase 2: EXECUTE        Phase 3: EVALUATE   │
│  ┌───────────────┐      ┌───────────────┐      ┌───────────────┐   │
│  │ • Expand       │      │ • Run expand  │      │ • Snapshot     │   │
│  │   sections     │      │   actions     │      │   filled form  │   │
│  │ • Inventory    │─────▶│ • Fill fields │─────▶│ • Compare vs   │   │
│  │   all fields   │      │   top-to-bot  │      │   plan         │   │
│  │ • Fetch answers│      │ • Handle all  │      │ • Detect       │   │
│  │   from Applibot│      │   field types │      │   errors       │   │
│  │ • Build plan   │      │ • NEVER SUBMIT│      │ • Cache answers│   │
│  └───────────────┘      └───────────────┘      └───────────────┘   │
│         │                                              │            │
│         ▼                                              ▼            │
│   fill_plan.json                              audit_report + cache  │
│                                                                     │
│  ⚠️  SAFETY: Agent NEVER clicks Submit/Apply/Send Application       │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## How to Run the Pipeline

### Step 0: Login & ATS Detection

Before navigating to the application form:

1. **Fingerprint the ATS** from the job URL using `detect_ats()` from
   `form-pattern-recognizer/scripts/schema_matcher.py`
2. **Check if login is required**: Consult the
   [platform-login SKILL.md](../platform-login/SKILL.md) and the ATS
   fingerprint's `auth_required` field
3. **If login required**: Follow the `platform-login` skill instructions
   for the target platform (session reuse → guided login → OTP handling)
4. **Read platform quirks**: Load the relevant section of
   [`references/platform-quirks.md`](references/platform-quirks.md) for
   the detected ATS — the executor will need these during filling

### Step 1: Navigate to the Job Page


Open the job application URL in the Playwright browser. If the page requires
login, help the user log in first (or use saved session cookies if available).

For Indeed.com specifically:
- Navigate to the job posting URL
- Click the "Apply now" or "Apply on company site" button to reach the actual form
- If "Apply on Indeed" — the form is on Indeed itself
- If external — follow the redirect to the company's ATS

### Step 2: Run the Planner

Read and follow the instructions in [`planner/instructions.md`](planner/instructions.md).

The planner will:
- Expand all form sections
- Inventory every field
- Fetch answers from Applibot and local cache
- Produce a structured fill plan

**Pause after planning**: Present the fill plan summary to the user. Ask if they
want to modify any answers or skip any fields before proceeding.

### Step 3: Run the Executor

Read and follow the instructions in [`executor/instructions.md`](executor/instructions.md).

The executor will fill every field according to the plan.

### Step 4: Run the Evaluator

Read and follow the instructions in [`evaluator/instructions.md`](evaluator/instructions.md).

The evaluator will verify the fill quality and present the audit report.

### Step 5: User Handoff

Tell the user:
> **"The application form has been filled and verified. Please review all fields
> in the browser and click Submit when you're satisfied."**

---

## Key Rules (from AGENTS.md)

1. **NEVER auto-submit** — the agent must never click Submit, Apply Now (final step), or any equivalent button
2. **One-shot planning** — batch all field lookups into a single call: `applibot_form_fill_structured` (server mode) or `applibot_render_form_fill_structured` (when `disable_server_generation: true`)
3. **Skip optional noise** — mark non-strengthening optional fields as skippable
4. **Token budget** — target < 50K tokens for the entire pipeline
5. **Error recovery** — if CAPTCHA or anti-bot appears, pause and alert the user

## Cache Location

All cached data lives in this skill's `cache/` subdirectory:
- `cache/field-answers.json` — known field→answer mappings
- `cache/form-schemas/` — platform-specific form structures (future use)

See [`references/cache-schema.md`](references/cache-schema.md) for schema details.

## Indeed.com Platform Notes

Indeed has two application flows:
1. **"Apply on Indeed"** — multi-step form hosted on Indeed itself
2. **"Apply on company site"** — redirects to the employer's ATS (Greenhouse, Lever, Workday, etc.)

### Indeed Multi-Page State Machine

Indeed SmartApply forms have multiple pages/modules. The agent must detect
the current page type, plan it, fill it, advance, and repeat. **NEVER skip
pages or try to plan all pages at once** — field IDs change between pages.

```
┌──────────────────────────────────────────────────────────────┐
│                  Indeed SmartApply Flow                       │
│                                                              │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐ │
│  │ Contact  │──▶│ Resume   │──▶│Questions │──▶│  Cover   │ │
│  │  Info    │   │ Upload   │   │(Screener)│   │  Letter  │ │
│  └──────────┘   └──────────┘   └──────────┘   └──────────┘ │
│       │              │              │              │         │
│       └──────────────┴──────────────┴──────────────┘         │
│                            │                                 │
│                            ▼                                 │
│                     ┌──────────┐                             │
│                     │  Review  │  ← STOP HERE                │
│                     │  Page    │  ← NEVER click Submit       │
│                     └──────────┘                             │
└──────────────────────────────────────────────────────────────┘
```

### Page Detection by URL Pattern

| URL Pattern | Page Type | Action |
|:------------|:----------|:-------|
| `/form/contact-info` | Contact Info | Plan & fill name, email, phone, location |
| `/form/resume` | Resume Upload | Upload PDF from Applibot |
| `/form/questions-module` | Screening Questions | Plan fields → fetch answers → fill via CDP |
| `/form/cover-letter` | Cover Letter | Generate via `applibot_render_cover_letter` (local mode) or `applibot_generate_cover_letter` (server mode) → fill via CDP |
| `/form/review` | Review Page | **STOP. Do NOT click Submit.** |
| `/form/post-apply` | Post-Submit | Already submitted — inform user |

### Page Loop Protocol

For each page in the Indeed flow:

1. **Detect** — Use `cdp.getPageState()` or browser snapshot to read the current URL
2. **Classify** — Match URL against the patterns above
3. **Plan** — Run the planner for the current page's fields only
4. **Fill** — Run the executor (using CDP fallback for SmartApply)
5. **Advance** — Click "Continue" using `cdp.clickContinue()` (blocks Submit)
6. **Wait** — `cdp.sleep(2000)` for page transition
7. **Re-detect** — Check the new URL to determine the next page type
8. **Repeat** — Go to step 3 until the Review page is reached

### Key Indeed Behaviors

- **Standard Playwright tools DO NOT WORK** on `smartapply.indeed.com`.
  Always use CDP fallback (`scripts/cdp_utils.js`). See executor Section 5.5.
- Resume upload is typically the first or second step — use Applibot's PDF download
- Indeed pre-fills contact info from the user's Indeed profile — verify before overwriting
- Screening questions are employer-defined and high-value — always send to Applibot
- The cover letter module offers "Write" / "Don't include" — select "Write" and
  generate via `applibot_render_cover_letter` (local mode) or `applibot_generate_cover_letter` (server mode)
- The Review page shows all submitted data — use it for the evaluator's final audit
- Indeed forms often have "Additional Questions" pages (may span multiple URL sub-paths
  like `/questions/1`, `/questions/2`)

---

## Universal ATS & Platform Notes

### Ashby ATS (`jobs.ashbyhq.com`)
- **React Controlled Inputs**: Modifying input values directly fails without prototype property setters. Always dispatch synthetic events (`input`, `change`, `blur`).
- **Location Dropdown Autocomplete**: Simply setting the text string is insufficient. Type the prefix, wait for the suggestion listbox (`div[role="option"]`), and click the matching suggestion item.
- **Cover Letters**: Ashby accepts cover letters as file uploads. Generate a clean HTML cover letter adhering to `/humanizer`, convert to PDF via CDP `Page.printToPDF`, and upload via `DOM.setFileInputFiles`.

### Proxify & Multi-Step Wizards (`proxify.io`)
- Multi-step wizards reveal fields progressively. Fill the current step, click "Continue" / "Next step" (never final Submit), wait for DOM transition, and inventory the new step.
- Handle custom styled radios and country code dropdowns via direct click on the option/label element.

### Google Forms (`forms.gle`)
- Uses specialized DOM structures (`div[role="radiogroup"]`, `div[role="radio"]`, `textarea.exportTextarea`, `input.exportInput`).
- Multi-page forms use "Next" buttons (`span.appsMaterialWizButtonPaperbuttonContent`).

### Direct Email ATS Applications (Workable, etc.)
- When a job portal is geo-restricted or specifies direct email application (e.g. `*@jobs.workablemail.com`), do not attempt to force web submission.
- Prepare an application email package for user review:
  1. Professional subject line with Job Title and Candidate Name.
  2. Humanized email body covering core qualifications and enthusiasm.
  3. Tailored cover letter (PDF or text).
  4. Path to verified `resume.pdf`.
  5. Present all assets to the user for final sending.

