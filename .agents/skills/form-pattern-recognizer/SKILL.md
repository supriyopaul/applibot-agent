---
name: form-pattern-recognizer
description: >-
  Recognize and match form patterns across job applications. After each
  successful fill, stores a normalized form schema. When encountering a
  new form, compares against known schemas to propose answer reuse.
  Tracks which platforms use which ATS and builds a local knowledge base
  of form patterns. Use this skill when the planner wants to check for
  known form patterns before calling Applibot.
---

# Form Pattern Recognizer

Provides intelligence for cross-application form reuse. Two main flows:

1. **Pre-fill (schema matching)**: Before generating answers, check if the
   current form matches a known schema. If >80% similarity, propose reusing
   previous answers for matching fields.
2. **Post-fill (schema extraction)**: After a successful evaluation, extract
   and store a normalized schema for future pattern recognition.

## Schema Extraction (Post-Fill)

After the evaluator confirms a successful fill:

1. Extract a normalized form schema from the fill plan and evaluation results
2. Schema captures:
   - Field labels (normalized to canonical names)
   - Field types (`text`, `select`, `radio`, `checkbox`, `file`, etc.)
   - Required/optional status
   - Section groupings
   - Platform/ATS identifier
3. Strip company-specific content (job title, company name) from labels
4. Store in `cache/form-schemas/<ats>-<hash>.json`

### Schema Format

```json
{
  "ats": "greenhouse",
  "ats_version": "v2",
  "url_pattern": "boards.greenhouse.io",
  "extracted_at": "2026-09-12T10:00:00Z",
  "from_company": "Acme Corp",
  "fields": [
    {
      "canonical_name": "first_name",
      "original_label": "First Name",
      "type": "text",
      "required": true,
      "section": "Personal Information"
    },
    {
      "canonical_name": "phone_number",
      "original_label": "Phone Number",
      "type": "tel",
      "required": true,
      "section": "Personal Information"
    },
    {
      "canonical_name": "resume_upload",
      "original_label": "Resume/CV",
      "type": "file",
      "required": true,
      "section": "Application Materials"
    }
  ],
  "field_count": 15,
  "custom_question_count": 3
}
```

## Schema Matching (Pre-Fill)

When the planner inventories a new form:

1. Load all schemas from `cache/form-schemas/`
2. Normalize the current form's fields to canonical names (see `schemas/canonical-fields.json`)
3. Compute Jaccard similarity against each stored schema:
   - Intersection = canonical names present in both
   - Union = canonical names present in either
   - Similarity = |intersection| / |union|
4. Also weight field type agreement (+10% bonus for matching types)
5. If best match > 80% similarity:
   - Report: "This form matches <ats>-<company> schema (X% similarity)"
   - Propose reusing previous answers for matching fields
   - Mark reused fields with `source: "schema_match"`
   - Only send non-matching fields to cache/Applibot pipeline
6. If no match > 80%, proceed with normal planner flow

## ATS Fingerprinting

Detect the ATS platform from URL patterns and DOM structure.

### URL-Based Detection

See `schemas/ats-fingerprints.json` for the complete pattern list.

Quick reference:
| ATS | URL Fingerprint |
|:----|:---------------|
| Greenhouse | `*.greenhouse.io` |
| Lever | `jobs.lever.co`, `*.lever.co` |
| Ashby | `jobs.ashbyhq.com`, `*.ashbyhq.com` |
| Workday | `*.myworkdayjobs.com`, `*.myworkdaysite.com` |
| iCIMS | `*.icims.com` |
| Indeed | `indeed.com`, `smartapply.indeed.com` |
| BambooHR | `*.bamboohr.com` |

### White-Labeled ATS (Cannot Fingerprint from URL)

The following ATS platforms use the employer's own domain and cannot be
detected from the URL alone:
- SuccessFactors
- UKG
- Dayforce
- Taleo (some instances)
- Custom career portals (Phenom, Radancy, etc.)

For these, ask the user or check DOM markers (if available in the snapshot).

## Field Canonicalization

Map platform-specific labels to canonical field names using
`schemas/canonical-fields.json`. Uses exact match first, then fuzzy
string matching (normalized Levenshtein distance < 0.3) as fallback.

Common mappings:

| Canonical Name | Known Variants |
|:--------------|:---------------|
| `first_name` | "First Name", "Given Name", "First name *", "Vorname" |
| `last_name` | "Last Name", "Family Name", "Surname", "Nachname" |
| `email` | "Email", "Email Address", "E-mail", "Your Email" |
| `phone_number` | "Phone", "Phone Number", "Mobile Number", "Contact Number", "Telefon" |
| `resume_upload` | "Resume", "Resume/CV", "Upload Resume", "Attach CV" |
| `cover_letter` | "Cover Letter", "Cover letter (optional)", "Anschreiben" |
| `work_authorization` | "Are you authorized to work in...", "Work Authorization", "Do you require sponsorship..." |
| `total_experience` | "Years of experience", "Total experience", "How many years..." |
| `current_company` | "Current Company", "Current Employer", "Present Company" |
| `current_title` | "Current Title", "Current Job Title", "Present Designation" |
| `linkedin_url` | "LinkedIn", "LinkedIn Profile", "LinkedIn URL" |
| `salary_expectation` | "Expected Salary", "Salary Expectation", "Desired Compensation" |
| `location` | "Location", "City", "Where are you located?", "Current Location" |

## Utility Script

`scripts/schema-matcher.py` provides programmatic access:

```python
from schema_matcher import normalize_label, extract_schema, compute_similarity, find_best_match

# Normalize a field label to its canonical form
canonical = normalize_label("First Name *")  # → "first_name"

# Extract a schema from a completed fill plan
schema = extract_schema(fill_plan, evaluation_results)

# Compare two schemas
similarity = compute_similarity(schema_a, schema_b)  # → 0.85

# Find the best match among known schemas
best_schema, score = find_best_match(new_schema, known_schemas)
```
