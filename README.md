# Applibot Agent 🤖

An intelligent, token-efficient agentic system that automates job applications across modern ATS platforms (Workday, Greenhouse, Lever, Ashby, LinkedIn Easy Apply, and direct company portals) while you watch.

---

## Architecture Overview

```mermaid
graph TB
    subgraph "User Environment"
        AGENT["🤖 Agent Runtime<br/>(Antigravity / Claude Code)"]
        BROWSER["🌐 Headful Browser<br/>(Playwright)"]
        USER["👤 User<br/>(watches & reviews)"]
    end

    subgraph "MCP Servers"
        APPLIBOT_MCP["📋 Applibot MCP (mcp/applibot)<br/>(resume, memories, form-fill)"]
        PLAYWRIGHT_MCP["🎭 Playwright MCP<br/>(browser automation)"]
        GMAIL_MCP["📧 Gmail MCP<br/>(OTP verification)"]
    end

    subgraph "Skills (.agents/skills/)"
        SKILL_PLAN["📝 application-planner"]
        SKILL_EXEC["🔧 form-fill-executor"]
        SKILL_EVAL["✅ fill-evaluator"]
        SKILL_LOGIN["🔑 platform-login"]
    end

    AGENT --> APPLIBOT_MCP
    AGENT --> PLAYWRIGHT_MCP
    AGENT --> GMAIL_MCP
    AGENT --> SKILL_PLAN
    AGENT --> SKILL_EXEC
    AGENT --> SKILL_EVAL
    AGENT --> SKILL_LOGIN

    APPLIBOT_MCP --> APPLIBOT_API["Applibot Backend (applibot.io)"]
    PLAYWRIGHT_MCP --> BROWSER
    BROWSER --> JOB_PORTAL["Job Application Portal"]
    USER -.->|watches live & submits| BROWSER
```

---

## Phase 0: Quickstart

### 1. Install Dependencies
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Credentials
Copy the template and add your Applibot token:
```bash
cp config/config.template.yaml config/config.yaml
```

Set your `api_token` in `config/config.yaml` or export as an environment variable:
```bash
export APPLIBOT_TOKEN="your-jwt-token-here"
```

### 3. Test & Verify MCP Server
Run the automated test suite:
```bash
pytest tests/
```

Test CLI execution:
```bash
python -m mcp.applibot --help
```

---

## Applibot MCP Server Tools (32 Tools)

All tools follow standard `{service}_{action}_{resource}` naming (`applibot_*`):

### 1. Resume Management
| Tool | Status | Description |
|:---|:---|:---|
| `applibot_get_resume` | ✅ Active | Fetch latest or specific resume |
| `applibot_list_resumes` | ✅ Active | List all stored resumes |
| `applibot_upload_resume` | ✅ Active | Upload new resume text or update active resume |
| `applibot_delete_resume` | ✅ Active | Delete a resume by ID |
| `applibot_get_resume_status` | ✅ Active | Check if user has uploaded a valid resume |

### 2. Memory Management
| Tool | Status | Description |
|:---|:---|:---|
| `applibot_list_memories` | ✅ Active | List all stored memories with pagination |
| `applibot_search_memories` | ✅ Active | Semantic MMR search across user memories |
| `applibot_save_memory` | ✅ Active | Save a new memory (with optional LLM formatting) |
| `applibot_format_memory` | ✅ Active | Clean and format raw text with LLM |
| `applibot_delete_memory` | ✅ Active | Delete a memory by its SHA256 ID |
| `applibot_bulk_create_memories` | ✅ Active | Bulk import multiple memories in batch |
| `applibot_export_memories` | ✅ Active | Export memories as JSON, CSV, or Text |

### 3. Application & Content Generation

**Server mode** (default: `disable_server_generation: false`):

| Tool | Status | Description |
|:---|:---|:---|
| `applibot_form_fill_structured` | ✅ Active | Batch structured field-to-answer mapping |
| `applibot_match_details` | ✅ Active | Analyze resume vs JD match analysis |
| `applibot_generate_cover_letter` | ✅ Active | Generate tailored cover letter |
| `applibot_generate_eoi` | ✅ Active | Generate Expression of Interest |
| `applibot_generate_ats_resume` | ✅ Active | Generate ATS-tailored resume markdown |
| `applibot_generate_dm_reply` | ✅ Active | Generate reply to recruiter/hiring manager LinkedIn DM |
| `applibot_ask` | ✅ Active | Natural language Q&A from profile |
| `applibot_extract_meta` | ✅ Active | Extract job metadata from JD |

**Local mode** (`disable_server_generation: true`):

When enabled, the 8 server-side generate tools are replaced with local render tools that
assemble prompt templates using the user's data. The agent's own LLM processes the prompts.

| Tool | Replaces | Description |
|:---|:---|:---|
| `applibot_render_form_fill_structured` | `applibot_form_fill_structured` | Assembles structured form fill prompt |
| `applibot_render_cover_letter` | `applibot_generate_cover_letter` | Assembles cover letter prompt |
| `applibot_render_eoi` | `applibot_generate_eoi` | Assembles EOI / cold outreach prompt |
| `applibot_render_ats_resume` | `applibot_generate_ats_resume` | Assembles ATS resume prompt |
| `applibot_render_dm_reply` | `applibot_generate_dm_reply` | Assembles DM reply prompt |
| `applibot_render_ask` | `applibot_ask` | Assembles profile Q&A prompt |
| `applibot_render_extract_meta` | `applibot_extract_meta` | Assembles metadata extraction prompt |
| `applibot_render_match_details` | `applibot_match_details` | Assembles match analysis prompt |

### 4. User Profile & API Key Management
| Tool | Status | Description |
|:---|:---|:---|
| `applibot_validate_token` | ✅ Active | Validate JWT authentication token |
| `applibot_get_user_details` | ✅ Active | Get account info, subscription status, and usage credits |
| `applibot_get_api_key` | ✅ Active | Check custom OpenAI BYOK API key status |
| `applibot_update_api_key` | ✅ Active | Set/update custom OpenAI API key |
| `applibot_delete_api_key` | ✅ Active | Delete custom OpenAI API key |

### 5. History, Analytics & Feedback
| Tool | Status | Description |
|:---|:---|:---|
| `applibot_get_history` | ✅ Active | Fetch past generation history |
| `applibot_get_history_detail` | ✅ Active | Get full detail of a specific generation record |
| `applibot_get_history_analytics` | ✅ Active | Aggregated history analytics |
| `applibot_set_history_favorite` | ✅ Active | Toggle favorite flag on a generation |
| `applibot_submit_history_feedback` | ✅ Active | Submit rating and comments feedback |
| `applibot_delete_history` | ✅ Active | Delete single or bulk generation history |

### MCP Resources
- `applibot://resume/latest` — Read latest resume
- `applibot://memories/summary` — Read memory summary index

---

## Security & Privacy
- **Never Auto-Submits**: The agent plans and fills fields, but always requests human review before any final submission.
- **Local Credentials**: Stored locally in `config/config.yaml` (never committed).
- **Minimal Scopes**: Gmail integration uses `gmail.readonly` only for OTP retrieval.
