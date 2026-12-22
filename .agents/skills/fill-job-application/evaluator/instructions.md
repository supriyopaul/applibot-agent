# Fill Evaluator — Phase 3

The evaluator runs after the executor finishes. It verifies that the form was
filled correctly, detects validation errors, and caches successful answers
for future reuse. The evaluator is READ-ONLY — it never modifies the form.

---

## Step-by-Step Instructions

### 1. Take Post-Fill Snapshot

Capture the complete state of the filled form:

1. Scroll through the entire form from top to bottom to ensure all lazy-loaded
   content is visible
2. Take a comprehensive accessibility snapshot of the full page
3. Note the current page URL (important for multi-page forms)

### 2. Build Field Status Report

For each field in the fill plan, determine its current status:

| Check | How to Verify | Status |
|:------|:-------------|:-------|
| **Populated** | Field has a non-empty value in the snapshot | `filled` / `empty` |
| **Correct value** | Current value matches the planned value | `match` / `mismatch` |
| **Validation error** | `aria-invalid="true"`, visible error message near field, red border styling | `error` / `ok` |
| **Skipped (intentional)** | Field was marked `skippable: true` in plan | `skipped` |
| **Pre-filled (untouched)** | Field was marked `source: "prefilled"` | `prefilled` |

**For each field, record:**
```json
{
  "label": "First Name",
  "ref": "e12",
  "planned_value": "Alex",
  "actual_value": "Alex",
  "status": "pass",
  "notes": null
}
```

**Status values:**
- `pass` — filled correctly, no validation errors
- `fail` — value is wrong, empty (when required), or has validation error
- `warn` — minor issue (e.g., value differs but is acceptable, optional field left empty)
- `skipped` — intentionally skipped per plan
- `prefilled` — pre-filled by the platform, not modified

### 3. Detect Validation Errors

Scan the entire form for signs of validation failures:

**Check for:**
1. **ARIA invalid markers**: Elements with `aria-invalid="true"`
2. **Error message elements**: Elements with `role="alert"`, error-related
   class names, or text containing "required", "invalid", "error", "please enter"
3. **Required field indicators**: Required fields (`aria-required="true"`) that
   have empty values
4. **Form-level error banners**: Messages at the top/bottom of the form
   indicating submission would fail

**For each error found:**
```json
{
  "label": "Phone Number",
  "ref": "e34",
  "error_type": "validation",
  "error_message": "Please enter a valid phone number",
  "suggestion": "Phone format may need country code. Try '+91 XXXXXXXXXX'"
}
```

### 4. Calculate Fill Metrics

Compute aggregate statistics:

```json
{
  "total_fields": 15,
  "filled_count": 12,
  "match_count": 11,
  "mismatch_count": 1,
  "error_count": 1,
  "skipped_count": 2,
  "prefilled_count": 3,
  "ask_user_count": 0,
  "fill_rate": "80.0%",
  "accuracy_rate": "91.7%"
}
```

**Fill rate** = `filled_count / (total_fields - skipped_count - prefilled_count)` × 100
**Accuracy rate** = `match_count / filled_count` × 100

### 5. Generate Audit Report

Present the evaluation results to the user in a clear format:

```
✅ Application Fill Audit Report
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Job:      Software Engineer @ Acme Corp
Platform: Indeed
Time:     2026-08-27 18:30:00 IST

📊 Summary
  Total fields:    15
  ✅ Filled OK:     11 (91.7% accuracy)
  ⚠️  Mismatched:    1
  ❌ Errors:        1
  ⏭️  Skipped:      2
  📝 Pre-filled:    3

🔍 Issues Found:
  1. ❌ Phone Number — "Please enter a valid phone number"
     → Suggestion: Add country code (+91)
  2. ⚠️  Years of Experience — Planned "5" but field shows "5 years"
     → Acceptable variation, no action needed

📋 Field Details:
  ✅ First Name: "Alex" — pass
  ✅ Last Name: "Mercer" — pass
  ✅ Email: "alex.mercer@example.com" — pass
  ❌ Phone Number: "" — VALIDATION ERROR
  ✅ Resume: resume.pdf uploaded — pass
  ⏭️  How did you hear about us?: skipped
  ...

🎯 Fill Rate: 80.0% | Accuracy: 91.7%

⚠️  1 issue requires attention before submission.
   Please fix the Phone Number field and review the form.
```

### 6. Cache Successful Answers

After evaluation, update the local answer cache with verified answers:

**Only cache fields that:**
- Have `status: "pass"` (filled correctly, no validation errors)
- Have `source: "applibot"` or `source: "ask_user"` (don't re-cache cached values)
- Are reusable across applications (personal info, standard answers)

**Do NOT cache:**
- Job-specific answers (e.g., "Why do you want to work at Acme?")
- Highly contextual answers that vary per application
- Failed or mismatched values

**Cache entry format** (write to `cache/field-answers.json`):
```json
{
  "first_name": {
    "field_label": "First Name",
    "value": "Alex",
    "source": "applibot",
    "last_used": "2026-08-27T18:30:00Z",
    "use_count": 1,
    "verified": true
  },
  "work_authorization": {
    "field_label": "Are you authorized to work in India?",
    "value": "Yes",
    "source": "applibot",
    "last_used": "2026-08-27T18:30:00Z",
    "use_count": 3,
    "verified": true
  }
}
```

**Cache key**: Normalized field label (lowercase, spaces to underscores,
strip special characters).

**Cache entry additions** (new in Phase 2):
- `canonical_name`: Set using `normalize_label()` from `form-pattern-recognizer`
- `category`: One of `fieldValue`, `selection`, `freeText`, `file`
- `needs_confirmation`: `true` for work-auth, salary, demographic fields
- `platform_first_seen`: ATS platform identifier from the fill plan

**Updating existing entries:**
- If the key already exists, update `last_used` and increment `use_count`
- If the value has changed, update `value` and reset `use_count` to 1
- If the file doesn't exist yet, create it with the first entries

### 6.5. Extract & Store Form Schema

After caching answers, extract a normalized form schema for the
`form-pattern-recognizer` skill:

1. Use `extract_schema()` from `form-pattern-recognizer/scripts/schema_matcher.py`
   with the fill plan and evaluation results
2. Save the schema via `save_schema()` to `cache/form-schemas/<ats>-<hash>.json`
3. This enables future schema matching for similar forms on the same ATS

### 6.6. Cloud Sync (Cross-Device Persistence)

Sync high-confidence answers to Applibot memories for cross-device reuse:

1. Filter cache entries where `use_count >= 2` AND `verified: true`
   AND `synced_to_cloud: false`
2. For each qualifying entry, call `applibot_save_memory` with:
   - Content: `"Form field '{field_label}': {value}"`
   - Tags: `["form-cache", canonical_name, platform_first_seen]`
3. Set `synced_to_cloud: true` after successful save
4. Log the sync count in the audit report

**Cloud bootstrap (first-time setup):**
If `cache/field-answers.json` doesn't exist when the planner starts:
1. Call `applibot_search_memories` with tag `"form-cache"`
2. Populate `field-answers.json` with the returned entries
3. This enables cross-device answer persistence without manual file copying

### 7. Suggest Corrections

For any failed or mismatched fields, suggest specific corrections:

| Issue | Suggestion |
|:------|:-----------|
| Empty required field | "Fill [field name] with [suggested value]" |
| Validation error | "The current format may be wrong. Try [alternative format]" |
| Value mismatch | "Expected [planned], got [actual]. This may be OK if the form reformatted the input." |
| Dropdown mismatch | "The closest option was selected. Verify [selected option] is correct." |

### 8. Final User Handoff

End with a clear message to the user:

**If all fields pass:**
> ✅ **All fields filled successfully!** Please review the form in your
> browser and click Submit when you're satisfied.

**If there are issues:**
> ⚠️ **Form filled with [N] issue(s).** Please review the flagged fields
> above, make corrections in the browser, and then click Submit.

**If critical errors (>3 failures or required fields empty):**
> ❌ **Multiple fill issues detected.** Please review the audit report
> carefully. You may want to manually correct the flagged fields before
> submitting.

---

## Indeed-Specific Evaluation Notes

1. **Multi-page evaluation**: For multi-step Indeed forms, the evaluator runs
   after each page is filled. The final comprehensive report is generated on
   the "Review" page where all answers are summarized.

2. **Indeed's review page**: Indeed shows a summary of all entered data on the
   final review page. Use this page for the most accurate evaluation — it
   shows exactly what will be submitted.

3. **Indeed field reformatting**: Indeed may reformat some values (e.g., phone
   numbers, dates). A mismatch between planned and actual values is OK if
   the semantic meaning is the same. Mark these as `warn`, not `fail`.

4. **Indeed profile data**: If Indeed pre-filled fields from the user's Indeed
   profile, these should be marked `prefilled` and checked for accuracy
   against the Applibot data. If they differ, flag for user review.
