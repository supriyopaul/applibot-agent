"""
Comprehensive tool definitions for Applibot MCP Server.
Covers 100% of Applibot API capabilities: resumes, memories, applications, profile, API keys, and history.
"""

from __future__ import annotations

import json
import httpx
from typing import Any, Dict, List, Optional
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from mcp.applibot.client import ApplibotClient
from mcp.applibot.models import (
    AskInput,
    BulkCreateMemoriesInput,
    DeleteHistoryInput,
    DeleteMemoryInput,
    DeleteResumeInput,
    ExportMemoriesInput,
    ExtractMetaInput,
    FormatMemoryInput,
    GenerateATSResumeInput,
    GenerateCoverLetterInput,
    GenerateDMReplyInput,
    GenerateEOIInput,
    GetHistoryDetailInput,
    GetHistoryInput,
    GetResumeInput,
    ListMemoriesInput,
    ListResumesInput,
    MatchDetailsInput,
    ResponseFormat,
    SaveMemoryInput,
    SearchMemoriesInput,
    SetFavoriteInput,
    StructuredFormFillInput,
    SubmitFeedbackInput,
    UpdateApiKeyInput,
    UploadResumeInput,
)


def _format_output(data: Any, format_type: ResponseFormat, title: Optional[str] = None) -> str:
    """Format structured data into either machine-readable JSON or readable Markdown."""
    if format_type == ResponseFormat.JSON:
        if isinstance(data, (dict, list)):
            return json.dumps(data, indent=2, ensure_ascii=False)
        return str(data)

    # Markdown format
    lines: List[str] = []
    if title:
        lines.append(f"# {title}\n")

    if isinstance(data, dict):
        for k, v in data.items():
            k_display = k.replace("_", " ").title()
            if isinstance(v, (dict, list)):
                lines.append(f"### {k_display}")
                lines.append(f"```json\n{json.dumps(v, indent=2, ensure_ascii=False)}\n```")
            else:
                lines.append(f"**{k_display}**: {v}")
    elif isinstance(data, list):
        for idx, item in enumerate(data, start=1):
            if isinstance(item, dict):
                lines.append(f"### Entry {idx}")
                for k, v in item.items():
                    lines.append(f"- **{k.replace('_', ' ').title()}**: {v}")
            else:
                lines.append(f"- {item}")
    else:
        lines.append(str(data))

    return "\n".join(lines)


def register_data_tools(server: MCPServer, get_client: callable):
    """Register data-only tools (resume, memory, form-fill, user, history). Always active."""

    # =========================================================================
    # 1. RESUME MANAGEMENT TOOLS
    # =========================================================================

    @server.tool(
        name="applibot_get_resume",
        title="Get Latest or Specific Resume",
        description=(
            "Fetch the user's resume content stored in Applibot. By default returns the latest resume. "
            "Use this to populate profile fields (education, work experience, skills) and for application planning."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_get_resume(params: GetResumeInput) -> str:
        """Fetch resume content from Applibot."""
        client: ApplibotClient = get_client()
        try:
            endpoint = f"/resumes/{params.resume_id}" if params.resume_id else "/resumes/latest"
            data = await client.request("GET", endpoint, use_cache=True)
            return _format_output(data, params.response_format, title="User Resume")
        except Exception as e:
            return client._handle_error(e, "get_resume")

    @server.tool(
        name="applibot_list_resumes",
        title="List Stored Resumes",
        description="List all stored resumes for the authenticated user, with IDs, timestamps, and preview metadata.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_list_resumes(params: ListResumesInput) -> str:
        """List all resumes stored in Applibot."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request(
                "GET",
                "/resumes/",
                params={"limit": params.limit, "offset": params.offset},
                use_cache=True,
            )
            return _format_output(data, params.response_format, title="Stored Resumes")
        except Exception as e:
            return client._handle_error(e, "list_resumes")

    @server.tool(
        name="applibot_upload_resume",
        title="Upload or Update Resume",
        description=(
            "Upload a new resume text or update existing resume content in Applibot. "
            "The uploaded resume automatically becomes the user's latest active resume for application planning."
        ),
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=False,
            idempotent_hint=False,
            open_world_hint=True,
        ),
    )
    async def applibot_upload_resume(params: UploadResumeInput) -> str:
        """Upload or update resume content."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request(
                "POST",
                "/resumes/",
                json_body={"content": params.content},
            )
            return f"Successfully uploaded resume (ID: {data.get('id')}). Created at: {data.get('created_at')}"
        except Exception as e:
            return client._handle_error(e, "upload_resume")

    @server.tool(
        name="applibot_delete_resume",
        title="Delete Resume",
        description="Delete a stored resume by its numeric ID.",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=True,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_delete_resume(params: DeleteResumeInput) -> str:
        """Delete a resume by ID."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request("DELETE", f"/resumes/{params.resume_id}")
            return f"Successfully deleted resume {params.resume_id}. Response: {json.dumps(data)}"
        except Exception as e:
            return client._handle_error(e, "delete_resume")

    @server.tool(
        name="applibot_get_resume_status",
        title="Get Resume Status",
        description="Check if the authenticated user has uploaded a resume and whether it is ready for application generation.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_get_resume_status() -> str:
        """Check resume status."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request("GET", "/user/resume-status", use_cache=True)
            return json.dumps(data, indent=2)
        except Exception as e:
            return client._handle_error(e, "get_resume_status")

    # =========================================================================
    # 2. MEMORY MANAGEMENT TOOLS
    # =========================================================================

    @server.tool(
        name="applibot_list_memories",
        title="List Memories",
        description="List all stored user memories (work facts, preferences, past application answers, achievements) with pagination.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_list_memories(params: ListMemoriesInput) -> str:
        """List stored memories."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request(
                "GET",
                "/memories/",
                params={"limit": params.limit, "offset": params.offset},
                use_cache=True,
            )
            return _format_output(data, params.response_format, title="User Memories")
        except Exception as e:
            return client._handle_error(e, "list_memories")

    @server.tool(
        name="applibot_search_memories",
        title="Search Memories",
        description=(
            "Perform semantic search across user's stored memories in Applibot using MMR (Maximal Marginal Relevance) "
            "to retrieve the most relevant facts for answering specific application questions."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_search_memories(params: SearchMemoriesInput) -> str:
        """Search stored memories semantically."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request(
                "GET",
                "/memories/search",
                params={"q": params.query},
            )
            return _format_output(data, params.response_format, title=f"Memory Search: '{params.query}'")
        except Exception as e:
            return client._handle_error(e, "search_memories")

    @server.tool(
        name="applibot_save_memory",
        title="Save Memory",
        description=(
            "Store a new memory item or answered form question into Applibot for future reuse across applications. "
            "Optionally passes the text through LLM formatting to normalize and optimize structure."
        ),
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=False,
            idempotent_hint=False,
            open_world_hint=True,
        ),
    )
    async def applibot_save_memory(params: SaveMemoryInput) -> str:
        """Store a new memory item."""
        client: ApplibotClient = get_client()
        try:
            payload = {
                "text": params.text,
                "format": params.format,
            }
            data = await client.request("POST", "/memories/", json_body=payload)
            return f"Successfully saved memory (ID: {data.get('id')}). Stored text: {data.get('text')}"
        except Exception as e:
            return client._handle_error(e, "save_memory")

    @server.tool(
        name="applibot_format_memory",
        title="Format Memory Text",
        description="Clean, normalize, and structure raw unformatted text into a clear memory snippet using LLM without saving.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_format_memory(params: FormatMemoryInput) -> str:
        """Format unformatted memory text."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request("POST", "/memories/format", json_body={"text": params.text})
            return data.get("formatted_text") or json.dumps(data, indent=2)
        except Exception as e:
            return client._handle_error(e, "format_memory")

    @server.tool(
        name="applibot_delete_memory",
        title="Delete Memory",
        description="Delete a specific stored memory item by its SHA256 ID.",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=True,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_delete_memory(params: DeleteMemoryInput) -> str:
        """Delete a memory item by ID."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request("DELETE", f"/memories/{params.info_id}")
            return f"Successfully deleted memory '{params.info_id}'"
        except Exception as e:
            return client._handle_error(e, "delete_memory")

    @server.tool(
        name="applibot_bulk_create_memories",
        title="Bulk Import Memories",
        description="Import a batch of memory items simultaneously into Applibot.",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=False,
            idempotent_hint=False,
            open_world_hint=True,
        ),
    )
    async def applibot_bulk_create_memories(params: BulkCreateMemoriesInput) -> str:
        """Bulk import memories."""
        client: ApplibotClient = get_client()
        try:
            payload = {
                "memories": [item.model_dump() for item in params.memories]
            }
            data = await client.request("POST", "/memories/bulk", json_body=payload)
            return json.dumps(data, indent=2)
        except Exception as e:
            return client._handle_error(e, "bulk_create_memories")

    @server.tool(
        name="applibot_export_memories",
        title="Export Memories",
        description="Export all user memories as a downloadable JSON, CSV, or plain text document.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_export_memories(params: ExportMemoriesInput) -> str:
        """Export user memories."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request("GET", "/memories/export", params={"format": params.format.value})
            return str(data)
        except Exception as e:
            return client._handle_error(e, "export_memories")

def register_generate_tools(server: MCPServer, get_client: callable):
    """Register server-side LLM generate tools. Only active when disable_server_generation=False."""

    # =========================================================================
    # 3. APPLICATION & CONTENT GENERATION TOOLS (Server Mode)
    # =========================================================================

    @server.tool(
        name="applibot_form_fill_structured",
        title="Structured Form Fill",
        description=(
            "Generate tailored answers for a batch of structured job application fields using the user's resume "
            "and memories. Accepts list of fields and returns field-to-answer mappings."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_form_fill_structured(params: StructuredFormFillInput) -> str:
        """Generate structured form fill answers."""
        client: ApplibotClient = get_client()
        try:
            payload = {
                "fields": [f.model_dump() for f in params.fields],
                "job_description": params.job_description,
                "resume_id": params.resume_id,
            }
            try:
                data = await client.request("POST", "/form-fill/structured", json_body=payload)
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404:
                    # Cloud Run production implements /form-fill/ (singular 'question' field)
                    # Gracefully format the structured fields into a consolidated prompt
                    questions_text = "\n".join([
                        f"{i+1}. {f.field_name}" + (f" (Context: {f.context})" if f.context else "")
                        for i, f in enumerate(params.fields)
                    ])
                    fallback_payload = {
                        "question": questions_text,
                        "job_description": params.job_description,
                        "resume_id": params.resume_id,
                    }
                    data = await client.request("POST", "/form-fill/", json_body=fallback_payload)
                else:
                    raise
            return _format_output(data, params.response_format, title="Generated Form Answers")
        except Exception as e:
            return client._handle_error(e, "form_fill_structured")

    @server.tool(
        name="applibot_match_details",
        title="Match Details",
        description="Analyse the fit and keyword match between the user's resume and a given job description.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_match_details(params: MatchDetailsInput) -> str:
        """Analyze job match details."""
        client: ApplibotClient = get_client()
        try:
            payload = {
                "job_description": params.job_description,
                "resume_id": params.resume_id,
            }
            data = await client.request("POST", "/match-details/", json_body=payload)
            return _format_output(data, params.response_format, title="Job Match Analysis")
        except Exception as e:
            return client._handle_error(e, "match_details")

    @server.tool(
        name="applibot_generate_cover_letter",
        title="Generate Cover Letter",
        description="Generate a customized, professional cover letter tailored to a target job description and company.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=False,
            open_world_hint=True,
        ),
    )
    async def applibot_generate_cover_letter(params: GenerateCoverLetterInput) -> str:
        """Generate a cover letter."""
        client: ApplibotClient = get_client()
        try:
            payload = {
                "job_description": params.job_description,
                "company_name": params.company_name,
                "role_title": params.role_title,
                "tone": params.tone,
                "resume_id": params.resume_id,
            }
            data = await client.request("POST", "/cover-letter/", json_body=payload)
            if isinstance(data, dict) and "cover_letter" in data:
                return data["cover_letter"]
            return json.dumps(data, indent=2) if isinstance(data, dict) else str(data)
        except Exception as e:
            return client._handle_error(e, "generate_cover_letter")

    @server.tool(
        name="applibot_generate_eoi",
        title="Generate Expression of Interest",
        description="Generate a concise Expression of Interest (EOI) / cold outreach letter for a target company or role.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=False,
            open_world_hint=True,
        ),
    )
    async def applibot_generate_eoi(params: GenerateEOIInput) -> str:
        """Generate Expression of Interest."""
        client: ApplibotClient = get_client()
        try:
            payload = {
                "company_name": params.company_name,
                "role_title": params.role_title,
                "notes": params.notes,
                "resume_id": params.resume_id,
            }
            data = await client.request("POST", "/expression-of-interest/", json_body=payload)
            return json.dumps(data, indent=2) if isinstance(data, dict) else str(data)
        except Exception as e:
            return client._handle_error(e, "generate_eoi")

    @server.tool(
        name="applibot_generate_ats_resume",
        title="Generate ATS Resume",
        description="Generate an ATS-optimized resume markdown tailored specifically to target job description keywords.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=False,
            open_world_hint=True,
        ),
    )
    async def applibot_generate_ats_resume(params: GenerateATSResumeInput) -> str:
        """Generate ATS-optimized resume."""
        client: ApplibotClient = get_client()
        try:
            payload = {
                "job_description": params.job_description,
                "resume_id": params.resume_id,
            }
            data = await client.request("POST", "/ats-resume/", json_body=payload)
            return json.dumps(data, indent=2) if isinstance(data, dict) else str(data)
        except Exception as e:
            return client._handle_error(e, "generate_ats_resume")

    @server.tool(
        name="applibot_generate_dm_reply",
        title="Generate Recruiter DM Reply",
        description="Generate a professional, compelling reply to a recruiter or hiring manager direct message (e.g. on LinkedIn).",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=False,
            open_world_hint=True,
        ),
    )
    async def applibot_generate_dm_reply(params: GenerateDMReplyInput) -> str:
        """Generate recruiter DM reply."""
        client: ApplibotClient = get_client()
        try:
            payload = {
                "dm": params.dm,
                "job_description": params.job_description,
            }
            data = await client.request("POST", "/dm-reply/", json_body=payload)
            if isinstance(data, dict) and "dm_response" in data:
                return data["dm_response"]
            return json.dumps(data, indent=2) if isinstance(data, dict) else str(data)
        except Exception as e:
            return client._handle_error(e, "generate_dm_reply")

    @server.tool(
        name="applibot_ask",
        title="Ask Question from Profile",
        description="Ask any natural language question about the user's career, accomplishments, or background answered from stored data.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_ask(params: AskInput) -> str:
        """Ask a natural language question answered from profile data."""
        client: ApplibotClient = get_client()
        try:
            payload = {
                "question": params.question,
                "context": params.context,
                "resume_id": params.resume_id,
            }
            data = await client.request("POST", "/ask/", json_body=payload)
            if isinstance(data, dict) and "answer" in data:
                return data["answer"]
            return json.dumps(data, indent=2) if isinstance(data, dict) else str(data)
        except Exception as e:
            return client._handle_error(e, "ask")

    @server.tool(
        name="applibot_extract_meta",
        title="Extract Job Metadata",
        description="Extract structured metadata (company, title, location, salary range, qualifications) from raw job description text.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_extract_meta(params: ExtractMetaInput) -> str:
        """Extract metadata from JD."""
        client: ApplibotClient = get_client()
        try:
            payload = {"job_description": params.job_description}
            data = await client.request("POST", "/extract-meta/", json_body=payload)
            return _format_output(data, params.response_format, title="Job Metadata")
        except Exception as e:
            return client._handle_error(e, "extract_meta")


def register_user_history_tools(server: MCPServer, get_client: callable):
    """Register user profile, API key, and history tools. Always active."""

    # =========================================================================
    # 4. USER PROFILE & API KEY MANAGEMENT
    # =========================================================================

    @server.tool(
        name="applibot_validate_token",
        title="Validate Token",
        description="Verify that the configured APPLIBOT_TOKEN is valid and authenticated.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_validate_token() -> str:
        """Validate current authentication token."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request("GET", "/validate-token")
            return json.dumps(data, indent=2)
        except Exception as e:
            return client._handle_error(e, "validate_token")

    @server.tool(
        name="applibot_get_user_details",
        title="Get User Details",
        description="Fetch authenticated user profile details, email, subscription status, and usage credits.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_get_user_details() -> str:
        """Get user details."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request("GET", "/user/details", use_cache=True)
            return json.dumps(data, indent=2)
        except Exception as e:
            return client._handle_error(e, "get_user_details")

    @server.tool(
        name="applibot_get_api_key",
        title="Get OpenAI API Key Status",
        description="Check if the user has configured a custom OpenAI BYOK (Bring Your Own Key) API key.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_get_api_key() -> str:
        """Get user custom OpenAI API key status."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request("GET", "/user/api-key")
            return json.dumps(data, indent=2)
        except Exception as e:
            return client._handle_error(e, "get_api_key")

    @server.tool(
        name="applibot_update_api_key",
        title="Update OpenAI API Key",
        description="Set or update the user's custom OpenAI API key for generation requests.",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_update_api_key(params: UpdateApiKeyInput) -> str:
        """Update user OpenAI API key."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request("PATCH", "/user/api-key", json_body={"api_key": params.api_key})
            return "Successfully updated OpenAI API key."
        except Exception as e:
            return client._handle_error(e, "update_api_key")

    @server.tool(
        name="applibot_delete_api_key",
        title="Delete OpenAI API Key",
        description="Remove the user's custom OpenAI API key from Applibot.",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=True,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_delete_api_key() -> str:
        """Delete user OpenAI API key."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request("DELETE", "/user/api-key")
            return "Successfully deleted custom OpenAI API key."
        except Exception as e:
            return client._handle_error(e, "delete_api_key")

    # =========================================================================
    # 5. HISTORY, ANALYTICS & FEEDBACK
    # =========================================================================

    @server.tool(
        name="applibot_get_history",
        title="Get Generation History",
        description="Fetch past application generation records (cover letters, form fills, ATS resumes) with pagination.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_get_history(params: GetHistoryInput) -> str:
        """Fetch history of past generations."""
        client: ApplibotClient = get_client()
        try:
            query_params: Dict[str, Any] = {"limit": params.limit, "offset": params.offset}
            if params.action_type:
                query_params["action_type"] = params.action_type
            data = await client.request("GET", "/history/", params=query_params)
            return _format_output(data, params.response_format, title="Generation History")
        except Exception as e:
            return client._handle_error(e, "get_history")

    @server.tool(
        name="applibot_get_history_detail",
        title="Get History Detail",
        description="Fetch complete details, memory context, and feedback for a specific generation record by ID.",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_get_history_detail(params: GetHistoryDetailInput) -> str:
        """Fetch details of a single generation record."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request("GET", f"/history/{params.generation_id}")
            return _format_output(data, params.response_format, title=f"Generation Detail #{params.generation_id}")
        except Exception as e:
            return client._handle_error(e, "get_history_detail")

    @server.tool(
        name="applibot_get_history_analytics",
        title="Get History Analytics",
        description="Fetch aggregated analytics over the user's past generations (usage count by type, total words, trends).",
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_get_history_analytics() -> str:
        """Get analytics on generation history."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request("GET", "/history/analytics")
            return json.dumps(data, indent=2)
        except Exception as e:
            return client._handle_error(e, "get_history_analytics")

    @server.tool(
        name="applibot_set_history_favorite",
        title="Favorite Generation Record",
        description="Toggle favorite bookmark status on a specific generation history item.",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_set_history_favorite(params: SetFavoriteInput) -> str:
        """Toggle favorite flag on history record."""
        client: ApplibotClient = get_client()
        try:
            data = await client.request(
                "PATCH",
                f"/history/{params.generation_id}/favorite",
                json_body={"value": params.value},
            )
            return json.dumps(data, indent=2)
        except Exception as e:
            return client._handle_error(e, "set_history_favorite")

    @server.tool(
        name="applibot_submit_history_feedback",
        title="Submit Generation Feedback",
        description="Submit rating (1-5) and comment feedback on a generated cover letter or application output.",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=False,
            idempotent_hint=False,
            open_world_hint=True,
        ),
    )
    async def applibot_submit_history_feedback(params: SubmitFeedbackInput) -> str:
        """Submit feedback on generation."""
        client: ApplibotClient = get_client()
        try:
            payload: Dict[str, Any] = {}
            if params.rating is not None:
                payload["rating"] = params.rating
            if params.comment is not None:
                payload["comment"] = params.comment
            data = await client.request(
                "POST",
                f"/history/{params.generation_id}/feedback",
                json_body=payload,
            )
            return json.dumps(data, indent=2)
        except Exception as e:
            return client._handle_error(e, "submit_history_feedback")

    @server.tool(
        name="applibot_delete_history",
        title="Delete History",
        description="Delete a single generation record by generation_id or bulk delete multiple records by passing a list of ids.",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=True,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_delete_history(params: DeleteHistoryInput) -> str:
        """Delete generation history."""
        client: ApplibotClient = get_client()
        try:
            if params.generation_id is not None:
                data = await client.request("DELETE", f"/history/{params.generation_id}")
                return f"Successfully deleted history record {params.generation_id}"
            elif params.ids:
                data = await client.request("POST", "/history/bulk-delete", json_body={"ids": params.ids})
                return f"Successfully bulk-deleted {len(params.ids)} history records"
            else:
                return "Error: Provide either generation_id or a list of ids to delete."
        except Exception as e:
            return client._handle_error(e, "delete_history")
