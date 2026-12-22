# Cache Schema Reference

The fill-job-application skill uses a local cache to store verified
field→answer mappings for reuse across applications. All cache data lives
in the `cache/` subdirectory within this skill folder.

## Directory Layout

```
fill-job-application/
└── cache/
    ├── .gitkeep                    # Keeps the directory in git
    ├── field-answers.json          # Verified field→answer mappings
    ├── resume.pdf                  # Downloaded resume PDF (for uploads)
    └── form-schemas/               # Platform-specific form structures
        ├── .gitkeep
        ├── greenhouse-<hash>.json
        ├── lever-<hash>.json
        └── ...
```

## field-answers.json

A flat JSON object mapping normalized field keys to answer records.

### Key Format

Normalize the field label:
1. Convert to lowercase
2. Replace spaces with underscores
3. Remove special characters (punctuation, asterisks, etc.)
4. Collapse multiple underscores to single

Examples:
- `"First Name"` → `"first_name"`
- `"Are you authorized to work in India? *"` → `"are_you_authorized_to_work_in_india"`
- `"Phone Number"` → `"phone_number"`

### Entry Schema

```json
{
  "<normalized_key>": {
    "field_label": "Original Field Label Text",
    "canonical_name": "first_name",
    "value": "The answer value",
    "source": "applibot | ask_user | manual | cache | schema_match",
    "category": "freeText | selection | fieldValue | file",
    "last_used": "2026-08-27T18:30:00Z",
    "use_count": 1,
    "verified": true,
    "needs_confirmation": false,
    "platform_first_seen": "greenhouse",
    "synced_to_cloud": false
  }
}
```

| Field              | Type    | Description |
|:-------------------|:--------|:------------|
| `field_label`      | string  | Original label text as it appeared in the form |
| `canonical_name`   | string  | Canonical field name from `form-pattern-recognizer` schema |
| `value`            | string  | The answer that was verified as correct |
| `source`           | string  | Where the answer originally came from |
| `category`         | string  | Answer bucket: `freeText`, `selection`, `fieldValue`, or `file` |
| `last_used`        | string  | ISO 8601 timestamp of last successful use |
| `use_count`        | integer | How many times this answer has been used |
| `verified`         | boolean | Whether the evaluator confirmed this answer passed validation |
| `needs_confirmation` | boolean | If true, this field requires user review before auto-fill |
| `platform_first_seen` | string | ATS platform where this answer was first captured |
| `synced_to_cloud`  | boolean | Whether this entry has been synced to Applibot memories |

### Answer Categories (Career-Ops Four-Bucket Model)

| Category | Description | Example |
|:---------|:-----------|:--------|
| `freeText` | Open-ended text answers | "Why do you want to work here?" |
| `selection` | Selected option from radio/select/checkbox | "Yes" for work auth |
| `fieldValue` | Short factual values (name, email, phone) | "Alex" for first name |
| `file` | File path + version for uploads | `cache/resume.pdf` |

### Confirmation-Required Fields

Fields with `needs_confirmation: true` are NEVER auto-filled without
explicit user review. This includes:

- Work authorization / visa / sponsorship
- Salary expectations and current compensation
- Disability self-identification
- Veteran status
- Gender / ethnicity / demographic data
- Background check or drug test consent

### Cloud Sync Rules

When `use_count >= 2` and `verified: true`, the evaluator syncs the
entry to Applibot memories (cloud backup):

1. Call `applibot_save_memory` with the field label and value
2. Set `synced_to_cloud: true` after successful sync
3. On a fresh install (no local `field-answers.json`), bootstrap from
   cloud: `applibot_search_memories` → populate local cache

### Example

```json
{
  "first_name": {
    "field_label": "First Name",
    "canonical_name": "first_name",
    "value": "Alex",
    "source": "applibot",
    "category": "fieldValue",
    "last_used": "2026-08-27T18:30:00Z",
    "use_count": 5,
    "verified": true,
    "needs_confirmation": false,
    "platform_first_seen": "greenhouse",
    "synced_to_cloud": true
  },
  "email_address": {
    "field_label": "Email Address",
    "canonical_name": "email",
    "value": "alex.mercer@example.com",
    "source": "applibot",
    "category": "fieldValue",
    "last_used": "2026-08-27T18:30:00Z",
    "use_count": 5,
    "verified": true,
    "needs_confirmation": false,
    "platform_first_seen": "greenhouse",
    "synced_to_cloud": true
  },
  "are_you_authorized_to_work_in_india": {
    "field_label": "Are you authorized to work in India?",
    "canonical_name": "work_authorization",
    "value": "Yes",
    "source": "applibot",
    "category": "selection",
    "last_used": "2026-08-27T18:30:00Z",
    "use_count": 3,
    "verified": true,
    "needs_confirmation": true,
    "platform_first_seen": "indeed",
    "synced_to_cloud": true
  }
}
```

### Cache Rules

1. **Write on verified pass only**: Only the evaluator writes to cache, and
   only for fields with `status: "pass"`
2. **Read before Applibot**: The planner reads cache before calling Applibot
   to avoid redundant API calls
3. **TTL**: Cache entries older than 30 days should be refreshed from Applibot
4. **No JD-specific answers**: Answers that are specific to a job description
   (e.g., "Why this company?") are never cached
5. **Manual override**: Users can edit `field-answers.json` directly to
   correct or update cached values
6. **Cross-platform reuse**: When the `form-pattern-recognizer` identifies
   a matching canonical field on a new platform, the cached answer is proposed
   (with `source: "schema_match"`)
7. **Cloud bootstrap**: If `field-answers.json` is missing, attempt to
   reconstruct from Applibot memories before falling back to fresh generation
8. **Confirmation gate**: Fields with `needs_confirmation: true` show the
   cached/suggested value to the user for review, even on subsequent uses

## resume.pdf

The executor downloads the user's resume PDF from Applibot and saves it
here before uploading to the application form. This file is overwritten
on each application.

## form-schemas/

Stores normalized form structures per platform, managed by the
`form-pattern-recognizer` skill. Enables:
- Form pattern recognition across applications
- Faster planning for known form layouts
- Answer reuse when similar forms are encountered
- ATS-specific fill tactic selection

Schema files are named `<ats>-<hash>.json` (e.g., `greenhouse-a3b2c1.json`).
See the [form-pattern-recognizer SKILL.md](../../../form-pattern-recognizer/SKILL.md)
for the schema format.
