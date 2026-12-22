# Application Planner — Phase 1

The planner reads the job application form, inventories every field, fetches
answers from Applibot and local cache, and produces a structured fill plan.
The planner NEVER modifies the form — it only reads.

---

## Step-by-Step Instructions

### 0.5. Fast-Path Schema Check (Optimization)

Before doing any expensive DOM inventory or LLM planning, check if this form matches a known schema stored locally in `.agents/skills/fill-job-application/cache/form-schemas/`:

1. Identify the ATS platform using `detect_ats()` from `schema_matcher.py` based on the URL.
2. If a cached schema exists for this ATS (e.g. `workday-<hash>.json`), and its structure matches the current visible fields (you can do a quick visual check or small DOM scan):
3. **Bypass steps 1-5 of the planner**. Instead, deterministically map the fields in the matched schema directly to the answers in `cache/field-answers.json`.
4. Instruct the executor to use the **Fast Execution** mode (injecting a single Javascript snippet) to instantly complete the form.

If no schema is found, or if it's a new ATS, proceed with the standard step-by-step planning below.

### 1. Capture the Job Description

Before touching the form, extract the job description text. You will need it
for Applibot's context-aware answer generation.

**How:**
- If the job posting page is still accessible (separate tab or URL), take a
  snapshot and extract the full JD text (title, company, requirements, etc.)
- If only the application form is visible, check if there's a job summary
  section on the form page itself
- Store the complete JD text — you'll pass it to `applibot_form_fill_structured` later
- **CRITICAL**: Never trim, truncate, or summarize the JD text when passing to Applibot MCP tools (`applibot_render_match_details`, `applibot_form_fill_structured`, `applibot_render_form_fill_structured`). Retain 100% of the verbatim text from the listing.

**Fallback:** If no JD text can be extracted, proceed without it. Applibot
will use the user's resume and memories to generate best-effort answers.

### 2. Expand All Collapsed Sections

Many application forms hide sections behind "Show more", "Add another
experience", collapsible accordions, or multi-step wizards.

**How:**
1. Take an accessibility snapshot of the current page
2. Look for interactive elements that expand content:
   - Buttons containing: "Add", "Show more", "More options", "Additional",
     "Add another", "+", "Expand"
   - Collapsed accordion/disclosure widgets (`aria-expanded="false"`)
   - "Next" / "Continue" buttons for multi-step forms
3. Click each expand trigger and wait for the DOM to update
4. Take a new snapshot after each expansion to see newly revealed fields
5. Repeat until no more expandable sections remain

**For multi-step forms (common on Indeed):**
- Do NOT click "Next" yet during planning. Instead, plan the current page's
  fields first, then instruct the executor to fill the current page and
  advance. The planner will be re-invoked for each subsequent page.

**Dynamic Section Expansion (work experience, education, etc.):**
1. **Never leave empty**: Repeatable sections (Work Experience, Education) MUST NEVER be skipped or left empty as "No Response", even when a resume PDF file is attached.
2. Count how many repeatable section instances are already visible.
3. Check the user's resume to determine how many entries they have:
   - Call `applibot_get_resume` (use cached version if available)
   - Extract all timeline entries where `type == 'experience'` (and `type == 'education'`)
   - Count total entries ($N$).
4. Calculate: `additions_needed = resume_entries - visible_sections`.
5. If `additions_needed > 0`, record expand actions in the plan to click "Add Another" $additions\_needed$ times before filling fields.
6. Order entries in reverse chronological order (current position first) with full job title, company, location, dates, and detailed role descriptions.

### 3. Inventory All Form Fields

Take a single comprehensive accessibility snapshot and extract every form
field into a structured inventory.

**For each field, capture:**

| Property    | How to Determine                                                   |
|:------------|:-------------------------------------------------------------------|
| `ref`       | The Playwright element ref from the snapshot (e.g., `ref="e45"`)   |
| `label`     | The visible label text, `aria-label`, or placeholder text          |
| `type`      | Input type: `text`, `textarea`, `select`, `radio`, `checkbox`, `file`, `date`, `number`, `tel`, `email` |
| `required`  | `aria-required="true"`, `required` attribute, or "*" in label      |
| `options`   | For select/radio/checkbox: list all available option labels         |
| `value`     | Current value if pre-filled (from user's profile, autofill, etc.)  |
| `context`   | Help text, placeholder, description near the field                 |
| `section`   | Logical group (e.g., "Contact Info", "Work Experience #1")         |

**Tips:**
- Use the accessibility tree (snapshot mode), not screenshots
- Group fields by their containing section/fieldset
- For radio groups, capture all options as a single field entry
- Note fields that are already pre-filled — you may be able to skip them

### 3.5. Schema Matching & ATS Fingerprinting

Before identifying skippable fields, check if this form matches a known
schema from previous applications:

1. **ATS Fingerprinting**: Determine the ATS platform from the current URL.
   Use `detect_ats()` from `form-pattern-recognizer/scripts/schema_matcher.py`
   or check `form-pattern-recognizer/schemas/ats-fingerprints.json` manually.

2. **Schema Match Check**: Normalize the inventoried fields to canonical
   names using `normalize_label()` and compare against stored schemas in
   `cache/form-schemas/`:
   - If a schema with >80% Jaccard similarity is found, note the matching
     fields and propose reusing cached answers for them
   - Mark reused fields with `source: "schema_match"`
   - Only send non-matching fields through the normal cache/Applibot pipeline

3. **Platform quirks lookup**: After identifying the ATS, read the
   relevant section of [`references/platform-quirks.md`](../references/platform-quirks.md)
   for platform-specific fill tactics the executor will need.

4. **Store ATS identifier** in the fill plan metadata (`platform` field)
   for the evaluator's schema extraction step.

**Example match output:**
```
📋 Schema Match: 87% similar to greenhouse-a3b2c1 (Acme Corp)
   12 of 14 fields match. Proposing answer reuse for matching fields.
   2 new custom questions will be sent to Applibot.
```

### 4. Identify Skippable Fields

Mark optional fields that do NOT strengthen the application:

**Always skippable (mark `skippable: true`):**
- "How did you hear about us?" / referral source
- Demographic/diversity surveys (gender, race, ethnicity, veteran status)
- Voluntary self-identification sections (disability, EEO)
- Newsletter/marketing opt-in checkboxes
- "Additional comments" (unless the user has specific notes)
- Social media profile links (unless already in memories)

**Never skippable:**
- Required fields (regardless of how trivial)
- Resume/cover letter upload
- Contact information (even if optional — it's valuable)
- Screening questions (visa status, work authorization, etc.)
- Salary expectations (the user may want to fill this strategically)

**Judgment call — ask the user if unsure:**
- "Years of experience with [technology]"
- "Are you willing to relocate?"
- "Preferred start date"

For each skippable field, include a `skip_reason` explaining why.

### 4.5a. Knockout Pre-Scan (Career-Ops Step 5b)

Before spending tokens on answer generation, scan the inventoried fields for
dealbreaker mismatches against the user's resume:

1. **Experience floors**: If a field or label says "Minimum X years of
   experience" and the user's resume shows fewer years, flag it.
2. **Degree requirements**: If a mandatory field asks for a specific degree
   (e.g., "PhD required") and the user doesn't hold one, flag it.
3. **Work authorization/sponsorship**: If the form asks "Do you require visa
   sponsorship?" and the answer would disqualify, flag it.
4. **Location restrictions**: "Must be located in [specific city/state]" when
   the user is elsewhere.
5. **Salary floors**: "Minimum salary: $X" when the user's expectation is
   below the floor.

**If any knockouts found:**
```
⚠️ Potential Knockout Detected
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
This application may have disqualifying requirements:

  1. ❌ "Minimum 8 years of Python experience" — Your resume shows ~5 years
  2. ❌ "Must be located in San Francisco Bay Area" — Your location: Austin, TX

Do you want to proceed anyway, or skip this application?
```

**Always let the user decide.** Never auto-skip an application based on
knockout analysis alone — the user may have context the agent doesn't.

### 4.5b. Prohibited Content Warning (Career-Ops Step 5c)

Scan form fields for questions that may be prohibited in the user's
jurisdiction:

| Jurisdiction | Prohibited Question Types |
|:-------------|:------------------------|
| California, USA | Salary history ("What is your current salary?") |
| New York City, USA | Salary history |
| Ontario, Canada | "Canadian experience" requirements |
| EU (GDPR) | Disability status, ethnicity (unless voluntary EEO) |

**If prohibited questions found:**
```
⚠️ Potentially Prohibited Question
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
The field "What is your current salary?" may be prohibited in your
jurisdiction (California salary history ban).

You can choose to:
  1. Skip this field (leave blank)
  2. Answer anyway (your choice)
  3. Enter "Prefer not to disclose"
```

### 4.5c. Confirmation-Required Fields Flag

The following field categories are NEVER auto-answered without explicit
user review and confirmation (the `needs_candidate_confirmation` contract):

- Work authorization / visa / sponsorship status
- Salary expectations and current compensation
- Disability self-identification
- Veteran status
- Gender / ethnicity / demographic data
- Background check consent
- Drug test consent
- Non-compete acknowledgments
- Relocation willingness (when involves significant move)

For these fields:
1. Set `source: "ask_user"` in the fill plan
2. Include the Applibot-suggested answer as `suggested_value`
3. Mark with `needs_confirmation: true`
4. Present all of them together in the plan summary for user review

### 5. Check Local Cache for Known Answers

Before calling Applibot, check if answers already exist in the local cache:

**How:**
1. Read `cache/field-answers.json` (relative to this skill's directory)
2. For each inventoried field, check if a matching `field_label` exists in cache
3. Match by normalized label (lowercase, stripped of punctuation and whitespace)
4. If a cached answer exists and is less than 30 days old, use it
5. Mark these fields with `source: "cache"` in the plan

**Cache miss → Applibot:**
Fields not found in cache (and not skippable) are sent to Applibot.

### 5.5. Pre-Fetch Compensation, Personal Details & Technology Seniority from Memory

Before calling Applibot's batch endpoint, proactively search the user's
Applibot memories for common compensation, personal details, and granular
skill seniority that employers frequently ask about in screening questions:

**How:**
1. Call `applibot_search_memories` with each of these keywords:
   - `"CTC"`, `"salary"`, `"compensation"`
   - `"notice period"`
   - `"expected CTC"`, `"expected salary"`
   - `"UAN"`, `"PF"`, `"EPFO"`
   - `"Technology Seniority"`, `"Years of Experience"`
2. For each result found, extract the key-value pair and add it to the
   field-answers cache (if not already present).
3. **Technology Experience & Seniority:**
   When the form asks "How many years of experience with [Technology]?" or
   "Rate your proficiency in [Skill] (Beginner/Intermediate/Advanced/Expert)",
   check the `"Technology Seniority & Years of Experience Breakdown"` memory.
   This memory contains verified, granular years of experience and proficiency
   ratings for all core technologies (Python, FastAPI, Docker, LangChain, etc.).
4. Match memory results to inventoried fields by fuzzy label matching.
5. Mark matched fields with `source: "memory"` in the plan.

**Why this matters:**
In the absence of this step, Applibot may generate generic answers like
"Competitive" or "As per industry standards" for salary fields, or have to
extrapolate technology years from general resume dates.

**Fallback:** If `applibot_search_memories` returns no results for a
compensation field, mark it as `source: "ask_user"` so the user is prompted
before the form is filled — NOT mid-fill.

### 6. Batch-Fetch Answers from Applibot

Collect all non-cached, non-skippable fields and generate answers in a single batch call.

**How:**
- **Local mode** (`disable_server_generation: true`): Call `applibot_render_form_fill_structured` with fields and `job_description`. This returns a fully assembled prompt containing the user's resume, memories, and JD context. Process the prompt with your own LLM to produce the `{field_name: answer}` JSON object.
- **Server mode** (`disable_server_generation: false`): Call `applibot_form_fill_structured` with fields and `job_description`. The Applibot backend LLM generates and returns the `{field_name: answer}` mappings directly.

Input structure:
```json
{
  "fields": [
    {
      "field_name": "First Name",
      "field_type": "text",
      "required": true
    },
    {
      "field_name": "Are you authorized to work in the US?",
      "field_type": "radio",
      "options": ["Yes", "No"],
      "required": true,
      "context": "Work authorization screening question"
    }
  ],
  "job_description": "<extracted JD text>",
  "response_format": "json"
}
```

**Important:** Include the full `job_description` for context-aware answers.
This is especially valuable for questions like "Why do you want to work here?"
or "Describe relevant experience."

**Handle response:**
- The result produces `{field_name: answer}` mappings
- For select/radio fields, verify the answer matches one of the available options
- If an answer doesn't match any option, find the closest match or mark as `source: "ask_user"`
- Mark successfully answered fields with `source: "applibot"` (or `source: "local_llm"`)

*Note:* In server mode, `applibot_form_fill_structured` handles production endpoint fallbacks internally
(automatically routing to `POST /form-fill/` if `/form-fill/structured` is unavailable).

### 7. Humanize Generated Text (Humanizer Standard)

Before placing any generated answer into the fill plan, apply the `/humanizer` standards:
1. **Em Dash / En Dash Ban:** Never include em dashes (`—`) or en dashes (`–`). Use commas, colons, or parentheses.
2. **AI Vocabulary Scrub:** Strip overused terms (*crucial, delve, pivotal, tapestry, testament, underscore, foster, vibrant, landscape, fundamentally, bolster*).
3. **Format Naturally:** Convert bolded bullet lists (`- **Topic:** ...`) into authentic, flowing paragraph prose with conversational transitions.
4. **Preserve Facts:** Retain 100% of real numbers, metrics, systems, and technologies from resume and memories without hallucinating new claims.

### 8. Handle Resume & Cover Letter Upload Fields

If the form has file upload fields:

1. **Resume Upload:**
   - Note the field in the plan with `type: "file"`.
   - Set `value` to `cache/resume.pdf` (relative to this skill directory).
   - The executor downloads the resume PDF before uploading if not already cached.
2. **Cover Letter Upload:**
   - If the ATS accepts cover letters via file upload instead of textarea (e.g. Ashby, Lever),
     set `value` to `cache/cover_letter_<company>.pdf`.
   - The executor will render the humanized cover letter text to a clean PDF and upload it.

### 9. Flag Fields That Need User Input

For fields where neither cache, Applibot, nor skip logic applies:

- Mark with `source: "ask_user"`
- Include the field label, type, options (if any), and any context
- Common "ask user" fields: salary expectations (if not in memory), specific date preferences,
  open-ended "anything else" questions

### 10. Produce the Fill Plan

Assemble the final `fill_plan.json` with this structure:

```json
{
  "metadata": {
    "job_url": "https://indeed.com/...",
    "job_title": "Software Engineer",
    "company": "Acme Corp",
    "platform": "indeed",
    "planned_at": "2026-08-27T18:00:00Z",
    "total_fields": 15,
    "cached_fields": 4,
    "applibot_fields": 8,
    "skipped_fields": 2,
    "ask_user_fields": 1
  },
  "expand_actions": [
    {
      "section": "Work Experience",
      "action": "click",
      "ref": "e23",
      "count": 2,
      "reason": "Resume has 3 entries, 1 section already visible"
    }
  ],
  "fields": [
    {
      "ref": "e12",
      "label": "First Name",
      "type": "text",
      "required": true,
      "skippable": false,
      "value": "Alex",
      "source": "cache",
      "section": "Contact Information"
    },
    {
      "ref": "e45",
      "label": "How did you hear about us?",
      "type": "select",
      "required": false,
      "skippable": true,
      "skip_reason": "Optional referral field, does not strengthen application",
      "value": null,
      "source": "skip",
      "section": "Additional Info"
    },
    {
      "ref": "e67",
      "label": "Expected Salary",
      "type": "text",
      "required": false,
      "skippable": false,
      "value": null,
      "source": "ask_user",
      "reason": "Strategic field — user should decide",
      "section": "Compensation"
    }
  ]
}
```

### 11. Present Plan to User for Review

After producing the plan, present a summary to the user:

```
📋 Application Plan Summary
━━━━━━━━━━━━━━━━━━━━━━━━━━
Job:     Software Engineer @ Acme Corp
Platform: Indeed

Fields:  15 total
  ✅ 4 from cache (previously answered)
  🤖 8 from Applibot (AI-generated)
  ⏭️  2 skipped (optional/non-relevant)
  ❓ 1 needs your input

Fields needing your input:
  • Expected Salary (text) — Strategic field, please provide a value

Expand actions:
  • Add 2 more Work Experience sections

Shall I proceed with filling the form?
```

**Wait for user confirmation before handing off to the executor.**

If the user wants to change any answers, update the plan accordingly.

---

## Indeed-Specific Planning Notes

1. **Multi-page forms**: Indeed's "Apply on Indeed" flow has multiple pages.
   Plan one page at a time. After the executor fills a page, advance to the
   next page and re-run the planner for the new fields.

2. **Pre-filled fields**: Indeed often pre-fills contact info from the user's
   Indeed profile. Check field values in the snapshot — if already filled
   correctly, mark them with `source: "prefilled"` and `skippable: true`.

3. **Screening questions**: Indeed's "Additional Questions" section contains
   employer-defined screening questions. These are high-value fields — always
   send them to `applibot_form_fill_structured` for contextual answers.

4. **Resume upload**: Indeed typically asks for a resume upload early. The
   executor will handle downloading the PDF from Applibot and uploading it.

5. **"Review your application" page**: The final page is a summary/review.
   The planner should recognize this and NOT generate any fill actions for it.
   Instead, signal to the pipeline that we've reached the review stage.
