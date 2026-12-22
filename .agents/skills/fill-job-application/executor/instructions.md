# Form Fill Executor — Phase 2

The executor takes a fill plan (produced by the planner) and mechanically
fills every field in the browser. It operates purely on the plan — it does
not make its own decisions about what values to enter.

---

## ⛔ CRITICAL SAFETY RULE

> **The executor MUST NEVER click any button whose text or purpose matches:**
> - "Submit Application"
> - "Submit"
> - "Apply"
> - "Apply Now" (when it's the final submission action)
> - "Send Application"
> - "Confirm and Submit"
> - "Complete Application"
> - Or any equivalent final-submission button
>
> **The executor's job ends when all fields are filled. The user reviews and
> submits manually.**

---

## Step-by-Step Instructions

### 0.5. Fast Execution Mode (Optimization)

If the planner explicitly instructed you to use the **Fast Execution** mode because of a schema match, bypass steps 1-5 below.

1. Do NOT type field-by-field or click iteratively.
2. Compile a single JavaScript snippet that iterates through all mapped fields from the plan.
3. For each field, the script should locate the input element in the DOM (e.g., using `document.querySelector` or XPath based on the schema mapping).
4. The script MUST use prototype property setters to update the value, bypassing React/framework synthetic event wrappers, and then dispatch standard DOM events (`input`, `change`, `blur`) to force the framework state to sync:
```javascript
const nativeInputValueSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
nativeInputValueSetter.call(inputElement, "desired value");
inputElement.dispatchEvent(new Event("input", { bubbles: true }));
inputElement.dispatchEvent(new Event("change", { bubbles: true }));
inputElement.dispatchEvent(new Event("blur", { bubbles: true }));
```
5. Use `browser_run_script` (or `page.evaluate()` via CDP) to inject and run this payload to instantly fill all text, dropdown, and radio fields on the current visible step.
6. Verify the fields visually/via snapshot. Wait for validation checks to pass.
7. Only resume normal execution (e.g., uploading files if JavaScript injection isn't sufficient for file inputs) or proceed to the next step.

If Fast Execution mode is NOT active, proceed with the standard step-by-step execution below.

### 1. Validate the Plan

Before executing, perform a quick sanity check:

- The plan has a `fields` array with at least one entry
- Each field entry has a `ref`, `label`, `type`, and `value` (or `skippable: true`)
- No field has `source: "ask_user"` without a resolved value (the planner
  should have resolved these with the user before handing off)

If validation fails, stop and report the issue. Do NOT attempt partial fills
with missing values.

### 2. Download Resume PDF (if needed)

If any field in the plan has `type: "file"` (resume/CV upload):

1. Use Applibot to get the resume content and download the PDF.
   - Check if the user has a resume PDF already saved at `cache/resume.pdf`
     (relative to this skill's directory)
   - If not, call `applibot_get_resume` to fetch the resume data
   - Save the resume as a PDF file at `cache/resume.pdf`
   - If Applibot provides a direct download URL, download it directly

2. Verify the file exists and is non-empty before proceeding.

### 3. Execute Expand Actions

If the plan includes `expand_actions`, execute them first:

```
For each expand action:
  1. Find the element by ref (e.g., ref="e23")
  2. Click it
  3. Wait for the DOM to update (wait for new elements to appear)
  4. If count > 1, repeat the click (with waits between each)
  5. Verify the expected number of new sections appeared
```

**Important:** After all expand actions are complete, take a fresh snapshot
to get updated element refs. The refs in the plan's `fields` array may have
changed after DOM expansion. Re-map fields to their new refs by matching
labels.

### 4. Fill Fields Top-to-Bottom

Process fields in the order they appear in the DOM (top to bottom), not in
the order they appear in the plan. This prevents scrolling conflicts and
ensures a natural fill sequence.

**How to determine DOM order:**
1. Take a snapshot of the current page
2. The snapshot lists elements in DOM order (top to bottom)
3. For each element in the snapshot, check if it matches a field in the plan
4. Fill matching fields in the order they appear in the snapshot

### 5. Type-Specific Fill Handlers

#### Text / Email / Tel / Number Fields
```
1. Click the field to focus it
2. Clear any existing content (select all → delete)
3. Type the planned value with natural pacing
```
Use `browser_fill` action with the field's ref. If the field has existing
content that needs replacing, use `browser_clear` first or triple-click to
select all before typing.

#### Textarea Fields
```
1. Click the field to focus it
2. Clear existing content
3. Type the planned value
```
Same as text, but be aware of character limits. If the form shows a character
counter, check that the value fits.

**Handling Controlled Components (React / Vue / Modern ATS):**
On platforms like Ashby, Lever, Greenhouse, and Proxify, simple DOM assignment (`el.value = val`) does not update the framework's internal state, leaving buttons disabled. Always use prototype property setters and synthetic events:
```javascript
const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
if (setter) setter.call(el, value);
else el.value = value;
el.dispatchEvent(new Event('input', { bubbles: true }));
el.dispatchEvent(new Event('change', { bubbles: true }));
el.dispatchEvent(new Event('blur', { bubbles: true }));
```

**File Attachments (Resume / Cover Letter):**
For file upload inputs, attach files using Playwright file chooser or CDP `DOM.setFileInputFiles` passing the absolute file path and the input's `objectId`.

#### Select / Dropdown Fields
```
1. Click the dropdown to open it
2. Find the option that best matches the planned value
3. Click the matching option
4. Verify the dropdown now shows the selected value
```
Use `browser_select_option` if available, or click-based selection:
- Try exact text match first
- If no exact match, try case-insensitive match
- If still no match, try partial/fuzzy match (contains)
- If no match found, log a warning and skip this field

**Custom dropdowns (non-native `<select>`):**
Some forms use custom dropdown components (div-based). For these:
1. Click the trigger element to open the dropdown
2. Wait for the options list to appear
3. Click the option with matching text
4. Wait for the dropdown to close

**Autocomplete / Location Suggestions (e.g. Ashby, Greenhouse):**
For comboboxes or location search inputs:
1. Focus and type the city/country prefix into the input field
2. Wait for the suggestion listbox (`[role="listbox"]` or `div[role="option"]`) to populate
3. Click the explicit matching suggestion item (e.g. `Bengaluru, Karnataka, India`)
4. Simply setting the text value without clicking the suggestion item will fail the ATS's internal validation and keep the submit button disabled.

#### Radio Button Fields
```
1. Find the radio button group
2. Identify the option matching the planned value
3. Click that option's radio button or label
4. Verify it's selected (aria-checked="true" or checked state)
```

#### Checkbox Fields
```
1. Find the checkbox element
2. If planned value is true/yes and checkbox is unchecked → click it
3. If planned value is false/no and checkbox is checked → click it
4. If planned value matches one of several checkbox options → click the matching one(s)
```

#### Date Fields
```
1. Click the date field
2. Try typing the date in the expected format (MM/DD/YYYY, YYYY-MM-DD, etc.)
3. If a date picker appears, navigate to the correct month/year and click the day
4. Verify the date is correctly displayed
```
Check the field's `placeholder` or `pattern` attribute for the expected format.

#### File Upload Fields
```
1. Locate the file input element (may be hidden behind a button)
2. Use Playwright's file chooser to upload the file:
   - Set up a file chooser handler
   - Click the upload button/area
   - Provide the file path (cache/resume.pdf)
3. Verify the filename appears after upload
```
Use the `browser_upload_file` or equivalent Playwright MCP action.

### 5.5. CDP Fallback for React-Protected Forms

Some platforms (notably Indeed SmartApply, some Greenhouse instances) use React's
synthetic event system which blocks standard Playwright `browser_fill` and
`browser_click` actions. When this happens, values appear to be set but React's
internal state doesn't update, so the form rejects the input on submission.

**When to use CDP fallback:**
- `browser_fill` appears to succeed but the field value resets or isn't recognised
- The form is on `smartapply.indeed.com` or a known React-controlled ATS
- Standard click on a radio/checkbox doesn't change its checked state

**How to use CDP fallback:**

The skill includes reusable CDP utilities at [`scripts/cdp_utils.js`](../scripts/cdp_utils.js).
Use these by running Node.js scripts via the command line:

```javascript
// Example: fill a text field on Indeed SmartApply
const cdp = require('../scripts/cdp_utils');

async function main() {
  const ws = await cdp.connect('smartapply.indeed.com');
  
  // Inspect form to discover field IDs
  const form = await cdp.inspectForm(ws);
  console.log(JSON.stringify(form, null, 2));
  
  // Fill text fields (React-aware: uses _valueTracker reset)
  await cdp.fillTextField(ws, 'text-question-input-_r_l_', '8');
  
  // Click radio buttons (via label association)
  await cdp.clickRadio(ws, 'single-select-question-_r_e_-3');
  
  // Fill textareas (cover letters, long answers)
  await cdp.fillTextarea(ws, 'textarea:not([name="g-recaptcha-response"])', 'Cover letter text...');
  
  // Navigate to next page (NEVER clicks Submit)
  await cdp.clickContinue(ws);
  
  ws.close();
}
main();
```

**Key CDP functions:**

| Function | Purpose |
|:---------|:--------|
| `cdp.connect(urlSubstring)` | Connect to the browser tab matching the URL |
| `cdp.inspectForm(ws)` | Discover all inputs, their IDs, labels, values |
| `cdp.fillTextField(ws, id, value)` | React-safe text input fill |
| `cdp.fillTextarea(ws, selector, value)` | React-safe textarea fill |
| `cdp.clickRadio(ws, inputId)` | Click radio/checkbox via label |
| `cdp.clickContinue(ws)` | Safely click Continue (blocks Submit) |
| `cdp.getPageState(ws)` | Get current URL, title, headings |

**Why this works when Playwright doesn't:**
React maintains an internal `_valueTracker` on controlled inputs. When you set
`.value` directly, React doesn't see the change. The `fillTextField` helper
resets the tracker and dispatches native `input`/`change` events with bubbling,
which React's reconciler picks up.

### 5.8. Cover Letter Fields

Some applications (especially Indeed) include a cover letter module. This
typically presents as:
1. A radio choice: "Write a cover letter" / "Don't include a cover letter"
2. A textarea that appears after selecting "Write a cover letter"

**How to handle cover letter fields:**

1. **Detect the cover letter module**: Look for radio options containing
   "cover letter" in their label text, or a textarea labelled "Cover letter"
2. **Select "Write a cover letter"**: Click the radio using CDP
   (`cdp.clickRadio(ws, radioInputId)`)
3. **Generate the cover letter**:
   - **Local mode** (`disable_server_generation: true`): Call `applibot_render_cover_letter` to get the
     assembled prompt, then process it with the agent's own LLM to generate the text.
   - **Server mode** (default): Call `applibot_generate_cover_letter` with:
     - `job_description`: the extracted JD text from the planner phase
     - Any relevant context from the plan metadata
4. **Fill the textarea**: Use `cdp.fillTextarea(ws, selectorOrId, coverLetterText)`
5. **Verify**: Check that the textarea value length > 0 after filling

**Example flow (local mode):**
```
1. cdp.clickRadio(ws, '_r_3t_-input')        // Select "Write a cover letter"
2. prompt = applibot_render_cover_letter({job_description: jdText})
3. coverLetter = <agent LLM processes the prompt>
4. cdp.fillTextarea(ws, 'textarea:not([name="g-recaptcha-response"])', coverLetter)
```

**Example flow (server mode):**
```
1. cdp.clickRadio(ws, '_r_3t_-input')        // Select "Write a cover letter"
2. coverLetter = applibot_generate_cover_letter({job_description: jdText})
3. cdp.fillTextarea(ws, 'textarea:not([name="g-recaptcha-response"])', coverLetter)
```

**Important:** All cover letters must adhere to `/humanizer` rules (zero em dashes, active voice, clean paragraphs)
regardless of which generation mode is used.

**Cover Letter File Upload (Ashby, Lever, Greenhouse):**
When the ATS requires a cover letter upload (`.pdf`) rather than a textarea:
1. Generate the humanized cover letter text via `applibot_render_cover_letter` (local mode) or `applibot_generate_cover_letter` (server mode) and polish per `/humanizer`.
2. Format into clean, professional HTML (using system typography, sensible margins, applicant contact header, date, recipient, body paragraphs, and sign-off).
3. Print HTML to PDF using Chrome CDP (`Page.printToPDF` with margins) and save to `cache/cover_letter_<company>.pdf`.
4. Upload the PDF to the cover letter file dropzone via CDP `DOM.setFileInputFiles` passing the input's `objectId` and absolute path.

### 6. Handle Skipped Fields

Fields marked `skippable: true` in the plan are left untouched. Do not
interact with them in any way.

### 7. Handle Pre-filled Fields

Fields marked `source: "prefilled"` are already correctly filled. Verify
their current value matches what's expected, but do not modify them.

### 8. Multi-Page Form Navigation

For multi-step forms (common on Indeed):

1. Fill all fields on the current page
2. When done, click the "Next" / "Continue" / "Save and continue" button
3. **BUT NEVER click "Submit" / "Apply" / "Submit Application"**
4. Wait for the next page to load
5. Signal back to the pipeline that a new page is ready for planning

**How to distinguish "Next" from "Submit":**
- "Next", "Continue", "Save and continue", "Next step" → Safe to click
- "Submit", "Apply", "Submit application", "Complete" → NEVER click
- If ambiguous, check if there are more steps indicated (progress bar, step counter)
- When in doubt, STOP and ask the user

### 9. Post-Fill Cleanup

After all fields are filled:

1. Scroll to the top of the form
2. Take a final snapshot for the evaluator
3. Report completion:
   - How many fields were filled
   - How many were skipped
   - Any fields that failed to fill (with reasons)

---

## Error Handling

| Error | Action |
|:------|:-------|
| Field ref not found in DOM | Try matching by label text instead. If still not found, log and skip. |
| `browser_fill` silently fails (React forms) | Switch to CDP fallback using `scripts/cdp_utils.js`. See Section 5.5. |
| Dropdown option not available | Log warning with available options. Skip the field. |
| File upload failed | Retry once. If still fails, log and inform user. |
| Page navigation triggered unexpectedly | Take a snapshot to assess. If on a new page, signal for re-planning. |
| CAPTCHA / anti-bot challenge appears | **STOP immediately.** Alert the user and wait for manual resolution. |
| Field is read-only / disabled | Skip it. Log that it couldn't be modified. |
| Typing triggers autocomplete dropdown | Wait for autocomplete, then either select the matching suggestion or press Escape to dismiss and continue typing. |
| Cover letter textarea won't accept input | Use CDP `fillTextarea()` with React _valueTracker reset. See Section 5.8. |

---

## Indeed-Specific Execution Notes

1. **Indeed's multi-page flow**: Indeed "Apply on Indeed" uses a step-based
   form. Typical sequence:
   - Page 1: Contact info + Resume upload
   - Page 2: Work experience
   - Page 3: Education
   - Page 4: Additional/screening questions
   - Page 5: Review → **STOP HERE**

2. **Resume upload on Indeed**: Indeed shows either "Upload resume" or
   "Build resume on Indeed". Use the upload option and provide the PDF from
   Applibot's download.

3. **Indeed autosave**: Indeed auto-saves progress. If the browser session
   was interrupted, some fields may already be filled from a previous attempt.

4. **Indeed's custom components**: Indeed uses React-controlled custom
   components. **Standard Playwright `browser_fill` DOES NOT WORK** on
   `smartapply.indeed.com`. Always use CDP fallback (Section 5.5) for Indeed
   SmartApply forms. Use `cdp.inspectForm()` to discover field IDs, then
   `cdp.fillTextField()` / `cdp.clickRadio()` to fill them.

5. **"Already applied" detection**: If Indeed shows "You've already applied",
   inform the user and stop — do not attempt to re-apply.

6. **Indeed cover letter module**: Indeed's cover letter page appears after
   screening questions. It offers "Write a cover letter" or "Don't include".
   Use CDP to select the radio, generate via `applibot_render_cover_letter` (local mode) or
   `applibot_generate_cover_letter` (server mode), and fill the textarea. See Section 5.8.
