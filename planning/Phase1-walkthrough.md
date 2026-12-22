# Phase 1 Walkthrough — Fill Job Application Skill

## What Was Built

A single unified skill [`fill-job-application`](../.agents/skills/fill-job-application/SKILL.md) that automates the complete job application fill pipeline: **Plan → Execute → Evaluate**.

## Skill Structure

```
.agents/skills/fill-job-application/
├── SKILL.md                              ← Root orchestrator (pipeline overview)
├── planner/
│   └── instructions.md                   ← Phase 1: Field inventory + answer fetching
├── executor/
│   └── instructions.md                   ← Phase 2: Mechanical form filling
├── evaluator/
│   └── instructions.md                   ← Phase 3: Post-fill verification + caching
├── examples/
│   └── fill_plan_example.json            ← Reference schema for the fill plan
├── references/
│   └── cache-schema.md                   ← Cache format documentation
└── cache/
    ├── field-answers.json                ← Verified answer cache (starts empty)
    └── form-schemas/                     ← Platform schemas (Phase 2, empty)
        └── .gitkeep
```

## Files Modified

| File | Change |
|:-----|:-------|
| [AGENTS.md](../AGENTS.md) | Added rules 7 (pipeline ordering) and 8 (cache conventions) |
| [.gitignore](../.gitignore) | Added exclusions for `cache/resume.pdf` and `cache/form-schemas/*.json` |

## Key Design Decisions

1. **Single skill, not three** — Everything lives under `fill-job-application/`. The root `SKILL.md` orchestrates sub-phases via relative references. This keeps the skill discoverable and the folder self-contained.

2. **Indeed as first platform** — The planner, executor, and evaluator all include Indeed-specific notes for multi-page forms, pre-filled fields, and the review page stop-point.

3. **Cache inside the skill** — `cache/` lives within the skill directory rather than `~/.applibot-agent/`. Runtime data files (resume.pdf, form-schemas/*.json) are gitignored; the empty `field-answers.json` and `.gitkeep` are tracked.

4. **Applibot PDF resume download** — The executor instructions reference using Applibot's PDF download capability to get the resume file before uploading it to the form.

5. **Safety enforcement at every level** — The submission prohibition appears in AGENTS.md (rule 1), SKILL.md (pipeline overview), and executor/instructions.md (critical safety rule).

## How to Test

To test the complete pipeline on Indeed:

1. Open an Indeed job listing in the Playwright-controlled headful browser
2. Say: **"Help me apply to this job"** — the agent should discover and activate the `fill-job-application` skill
3. The agent follows the pipeline: plan → review → fill → evaluate → user handoff
4. Verify: form is filled, audit report is shown, Submit button is NOT clicked

## What's Not Covered (Phase 2+)

- Platform login / authentication flows
- Gmail MCP for OTP/email verification
- Form pattern recognition and schema reuse
- Cross-platform support beyond Indeed
- Applibot feedback skill
