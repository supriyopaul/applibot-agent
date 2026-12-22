# Platform Quirks Reference

Battle-tested quirks and workarounds for each ATS platform. The executor
MUST consult this reference before filling any form. Quirks are sourced
from first-party testing and from career-ops's accumulated field data.

---

## Greenhouse (`*.greenhouse.io`)

| Quirk | Solution |
|:------|:---------|
| Google Places autocomplete on location fields | Type the location prefix, wait for the Places dropdown, and click the matching suggestion |
| Resume parsing auto-fills some fields | Check pre-filled values before overwriting; mark as `prefilled` if correct |
| Custom questions vary by company | Always send custom questions to Applibot for context-aware answers |
| iFrame embeds on employer sites | Check for iframes; if form is inside `<iframe src="*greenhouse.io*">`, switch into the iframe context |
| Some forms split into "Basic Info" + "Custom Questions" tabs | Click through all tabs during section expansion |

## Lever (`jobs.lever.co`)

| Quirk | Solution |
|:------|:---------|
| **hCaptcha intercepts checkbox/radio clicks** | Fill text, select, and textarea fields only. List skipped checkboxes/radios with recommended values for the user to click manually |
| Resume upload triggers field auto-population | After uploading resume, re-snapshot the form to detect auto-filled values |
| Location field uses Google Places autocomplete | Type prefix, wait 500ms for dropdown, click matching suggestion |
| Cover letter is a textarea (not file upload) | Generate humanized cover letter text and fill directly |

## Ashby (`jobs.ashbyhq.com`)

| Quirk | Solution |
|:------|:---------|
| **Email-based candidate dedup** per company | Before filling email, check if the user has previously applied to this company. If yes, suggest `user+companyname@domain.com` alias to avoid silent merge with previous application |
| React controlled inputs | Use prototype property setters + synthetic events (`input`, `change`, `blur`) |
| Location dropdown combobox | Type the prefix, wait for `div[role="option"]` suggestions, click the matching option |
| Cover letter as file upload only | Generate HTML, convert to PDF via CDP `Page.printToPDF`, upload via `DOM.setFileInputFiles` |
| Custom fields use dynamic component rendering | After filling one field, the form may reveal additional conditional fields; re-snapshot after each fill |

## Workday (`*.myworkdayjobs.com`)

| Quirk | Solution |
|:------|:---------|
| **`onChange` doesn't fire on synthetic value set** | Use real keystrokes: `focus → Ctrl+A → type`. Never use `element.value = "..."` |
| **Yes/No dropdown option order varies** between questions | Always use type-ahead selection by matching text content, never positional (e.g., "first option") |
| Multi-step wizard with session state | Fill one step at a time; the "Continue" button saves progress server-side |
| Date spinbuttons (`role="spinbutton"`) | Focus the Month input and type all digits consecutively (e.g., `032024` for March 2024) or send `ArrowUp` increments. Do not rely on calendar popups |
| **"Add Another" sections (experience, education)** | Never leave empty even when resume PDF is uploaded (Review page flags as "No Response"). Check Applibot resume, count $N$ experiences, click "Add Another" $(N - 1)$ times upfront, and fill all entries with full descriptions |
| Search-select inputs (`data-uxi-widget-type="selectinput"`) | For Field of Study/Skills: focus, type search query, dispatch Enter key, wait for suggestion popup, and click matching option |
| Profile section vs Application section | Some Workday instances have a profile builder that pre-populates application fields; fill the profile first if prompted |
| Large country/state dropdowns (1000+ options) | Use `select_option` by label directly; never snapshot the full option list |
| **Repeatable section deletions share identical "Delete" buttons** | Never search `button:has-text("Delete")` document-wide. Deleting mutates React state and re-indexes sibling cards, accidentally deleting Work Experience when deleting Education. Always scope query strictly to the target container (e.g. `educationContainer.querySelectorAll('button')`) and delete in descending order (highest index first) |
| **Textarea fields (`Role Description`) drop value on navigation** | Plain `.value = ...` does not sync React reconciler. Use `HTMLTextAreaElement.prototype` setter with `composed: true` and `_valueTracker.setValue()`, or focus and use CDP `Input.insertText` |
| **Unicode diacritics in international dropdowns** | Workday uses transliterated Unicode characters (e.g., `Karnātaka` with `ā` for Karnataka). Normalize search strings via `.normalize("NFD").replace(/[\u0300-\u036f]/g, "")` before matching |
| **Interrupted session recovery (`VPS|...` error code)** | If session drops or shows `Something went wrong`, navigating to `/apply` fails. Navigate to `https://<tenant>.myworkdayjobs.com/en-US/<company>/userHome` (Candidate Home), click three-dots action menu (`[data-automation-id="actionMenuTarget"]`), and select `Continue Application` to resume draft without data loss |

## Workable (`*.workable.com`)

| Quirk | Solution |
|:------|:---------|
| **SPA re-renders invalidate element refs** | Re-query the DOM before each fill action; never cache element handles across fields |
| Conditional field visibility | Some fields appear only after selecting certain options in previous fields |
| Phone number format validation | Include country code (e.g., `+91`) |

## Indeed (`indeed.com`, `smartapply.indeed.com`)

| Quirk | Solution |
|:------|:---------|
| Standard Playwright tools DO NOT WORK on SmartApply | Use CDP fallback (`scripts/cdp_utils.js`) for all input within SmartApply |
| Multi-page wizard | Fill one page at a time; use URL-based page detection (see SKILL.md) |
| Pre-fills from Indeed profile | Check pre-filled values; mark correct ones as `prefilled` |
| Resume upload is early in the flow | Download from Applibot cache first; upload via CDP |
| Cover letter "Write" vs "Don't include" | Select "Write" and generate via `applibot_render_cover_letter` |
| Additional Questions may span multiple pages | `/questions/1`, `/questions/2`, etc. -- re-invoke planner for each |

## BambooHR (`*.bamboohr.com`)

| Quirk | Solution |
|:------|:---------|
| Simpler native HTML forms | Standard Playwright `fill()` works reliably |
| Custom questions in separate sections | Expand all sections before inventory |
| Date format varies by region | Check the placeholder or existing values for the expected format (MM/DD/YYYY vs DD/MM/YYYY) |

## React-Select Components (cross-platform)

Found on Ashby, Lever, some custom ATS portals:

| Quirk | Solution |
|:------|:---------|
| **Component destroys/recreates internal DOM on every keystroke** | Type character-by-character with ~100ms delays between keystrokes |
| Stale handles after option selection | Re-snapshot the DOM after every selection |
| Clear button resets the field | Avoid clicking the clear (×) button; select a new value directly |
| Multi-select variants | For each value: type prefix, wait for dropdown, click option, repeat |

## Board → ATS Redirects

Branded career pages (Phenom, iCIMS, Radancy) often redirect to a
different ATS when the user clicks "Apply". After clicking Apply:

1. Wait for navigation to complete
2. Re-fingerprint the destination URL using `detect_ats()` from
   `form-pattern-recognizer`
3. Select the correct fill tactics for the actual ATS, not the
   career page platform

## SuccessFactors (White-Labeled)

| Quirk | Solution |
|:------|:---------|
| Cannot detect from URL | Ask the user to confirm the ATS platform |
| Uploaded resume silently diverges from stored profile on re-upload | After upload, check if a "preview profile" step is available and surface it for user review |
| Multi-step profile builder | Fill each profile section before proceeding to the application |

## Large `<select>` Elements

Country, university, and job-category dropdowns with 1000+ options:

| Quirk | Solution |
|:------|:---------|
| Snapshotting floods agent context | Use `select_option` by value or label directly; never take a full accessibility snapshot of option lists with >50 entries |
| Type-ahead search if available | Type the first few characters to filter, then select from the shortened list |
| If neither works | Use `evaluate` to set `.value` and dispatch `change` event directly |
