# AGENTS.md — Applibot Agent Rules & Guidelines

## Core Principles

1. **Safety First — Never Auto-Submit Forms**:
   - The agent MUST NEVER click final "Submit Application", "Apply Now" (final step), or equivalent submission buttons.
   - The agent's final state must always be: form completely filled, validated, and awaiting user review in the headful browser.

2. **One-Shot Planning over Observe-Act Loops**:
   - Always expand collapsed form sections first.
   - Inventory all fields in one pass.
   - Batch-fetch answers using `applibot_form_fill_structured` (or `applibot_render_form_fill_structured` when `disable_server_generation: true`) rather than one LLM call per field.
   - Target token consumption: **< 50K tokens per complete application**.

3. **Skippable Field Intelligence**:
   - The planner skill must identify non-mandatory/optional fields (e.g. "How did you hear about us?", optional surveys) that do not strengthen the application and mark them as `skippable: true`.

4. **Dynamic Section Expansion & Full Experience Filling**:
   - Repeatable sections (Work Experience, Education) MUST NEVER be left empty or skipped as "No Response", even when resume file upload is provided.
   - Query Applibot resume (`applibot_get_resume`), extract all timeline entries where `type == 'experience'`, and count total entries ($N$).
   - If visible sections < $N$, trigger "Add Another" ($N - 1$) times upfront to expand all blocks before starting field-by-field filling.
   - Fill all entries in reverse chronological order (current role first) with complete job titles, company names, locations, start/end dates, and detailed role descriptions in one pass.

5. **Tool Naming & MCP Conventions**:
   - All Applibot tools are prefixed with `applibot_`.
   - When `disable_server_generation: true`, use `applibot_render_*` tools (e.g. `applibot_render_form_fill_structured`, `applibot_render_cover_letter`) instead of server-side generate tools.
     Render tools return assembled **prompts** (not final text) that the agent's own LLM processes.
   - Read-only resources are available under `applibot://resume/latest` and `applibot://memories/summary`.

6. **Error Recovery**:
   - If an Applibot endpoint returns 401, guide the user to check their `APPLIBOT_TOKEN`.
   - If a job site shows an unexpected anti-bot verification or CAPTCHA, pause and alert the user rather than hammering retry loops.

7. **Skill Pipeline Order**:
   - Always run the fill-job-application pipeline in this sequence: `planner` → (user review of plan) → `executor` → `evaluator`
   - The planner produces the fill plan, the executor fills the form, the evaluator verifies and caches results.
   - Never skip the user review step between planning and execution.

8. **Local Cache**:
   - Field answer cache lives at `.agents/skills/fill-job-application/cache/field-answers.json`
   - The planner reads from cache; the evaluator writes to cache after verification.
   - Cache is advisory — Applibot is always the authoritative source for JD-specific answers.
   - Resume PDFs are downloaded to `.agents/skills/fill-job-application/cache/resume.pdf`.

9. **Humanized Writing by Default**:
   - All generated application answers, scenario responses, and cover letters must follow `/humanizer` rules out of the box: zero em dashes (`—`) or en dashes (`–`), active voice, natural paragraphs instead of bold inline lists (`- **Topic:** ...`), and complete elimination of AI jargon (*crucial, delve, pivotal, tapestry, testament, underscore, foster, vibrant, landscape, fundamentally*), while preserving 100% of real technical facts, metrics, and systems.

10. **Controlled React Input Automation**:
    - Modern ATS forms (Workday, Ashby, Lever, Proxify) use React/Vue controlled components. In headful automation, set values using prototype property setters (`Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set` or `HTMLTextAreaElement.prototype`) with `_valueTracker.setValue()` followed by `input`, `change`, and `blur` events with `composed: true`, or use CDP `Input.insertText` after focusing the field to ensure framework state synchronizes correctly.
    - Attach files via CDP `DOM.setFileInputFiles`.
    - When deleting repeatable blocks (Work Experience, Education), always query `Delete` buttons strictly within the parent container and delete in descending order (highest index first) to prevent sibling card re-indexing corruption.

11. **Platform Authentication & Anti-Detection**:
    - Use the `platform-login` skill for any job site that requires authentication (LinkedIn, Glassdoor, Workday, Indeed).
    - Persist browser sessions via `~/.applibot-agent/browser-profiles/<platform>/` to avoid repeated logins.
    - Before and after every navigation, scan page body for bot challenge patterns (Cloudflare Turnstile, hCaptcha, "verify you are human"). If detected, pause and alert the user immediately. Never retry or attempt to solve challenges programmatically.
    - Apply anti-detection posture: realistic UA string, jittered delays (`random(baseMs, 2*baseMs)`), locale/timezone matching, realistic viewport.
    - Block navigation to private/loopback addresses (127.0.0.0/8, 10.0.0.0/8, 172.16-31.*, 192.168.*, 169.254.*, fe80::) to prevent SSRF via crafted job URLs.

12. **Gmail Security for OTP Extraction**:
    - The Gmail integration uses `gmail.readonly` scope only. The agent can never send, delete, or modify emails.
    - Before trusting any OTP email, verify the `Authentication-Results` header reports `dmarc=pass` (fail-closed). Emails without DMARC alignment are silently skipped.
    - Only read emails from recognized platform sender domains (see `mcp/gmail/gmail_client.py` PLATFORM_DOMAINS).
    - Log every email access (sender, subject, timestamp) for audit trail.
    - OTP searches are restricted to emails received in the last 5 minutes (`newer_than:5m`).

13. **Cross-Application Memory Sync**:
    - After each successful evaluation, extract a normalized form schema via `form-pattern-recognizer` and store it in `cache/form-schemas/` for future pattern matching.
    - Cache entries with `use_count >= 2` and `verified: true` are synced to Applibot memories (cloud backup). On a fresh install, bootstrap local cache from cloud memories.
    - Fields marked `needs_confirmation: true` (work-auth, salary, demographic, legal consent) are NEVER auto-filled without explicit user review, even when cached.
    - The `form-pattern-recognizer` skill normalizes field labels to canonical names for cross-platform answer reuse.

14. **Full Context Preservation (Never Trim or Truncate JDs)**:
    - When capturing Job Descriptions for Applibot MCP tools (`applibot_render_match_details`, `applibot_form_fill_structured`, `applibot_render_form_fill_structured`, `applibot_render_cover_letter`, etc.), always capture and transmit the complete, untruncated verbatim text as it appears in the listing.
    - Never summarize, trim, or pass artificial placeholders to MCP endpoints, as detailed requirements, specific tech stacks, and domain qualifications are strictly necessary for high-fidelity evaluation and context-aware answer generation.


