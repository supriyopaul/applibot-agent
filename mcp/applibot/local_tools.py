"""
Local generation tools that replace server-side LLM generate endpoints.

When `disable_server_generation` is enabled in config, these tools are registered
instead of the server-side generate tools. Each tool:
1. Fetches raw data from Applibot (resume, memories)
2. Assembles a complete prompt using templates
3. Returns the prompt for the agent's own LLM to process

The agent's LLM is the generator — these tools only gather context and render templates.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from mcp.applibot.client import ApplibotClient
from mcp.applibot.models import (
    AskInput,
    ExtractMetaInput,
    GenerateATSResumeInput,
    GenerateCoverLetterInput,
    GenerateDMReplyInput,
    GenerateEOIInput,
    MatchDetailsInput,
    StructuredFormFillInput,
)
from mcp.applibot.templates import (
    AnalysisTemplates,
    AskTemplates,
    ATSResumeTemplates,
    CoverLetterTemplates,
    DMReplyTemplates,
    EOITemplates,
    FormFillTemplates,
    MetaExtractionTemplates,
)


async def _fetch_resume_text(client: ApplibotClient, resume_id: Optional[str] = None) -> str:
    """Fetch resume content from Applibot, returning plain text."""
    try:
        endpoint = f"/resumes/{resume_id}" if resume_id else "/resumes/latest"
        data = await client.request("GET", endpoint, use_cache=True)
        if isinstance(data, dict):
            return data.get("content") or json.dumps(data, indent=2)
        return str(data)
    except Exception:
        return ""


async def _fetch_memories_as_text(client: ApplibotClient, query: str = "skills experience") -> str:
    """Fetch relevant memories from Applibot and format as info text."""
    try:
        data = await client.request("GET", "/memories/search", params={"q": query})
        if isinstance(data, list):
            items = []
            for item in data:
                if isinstance(item, dict):
                    text = item.get("text") or item.get("value") or str(item)
                    items.append(text)
                else:
                    items.append(str(item))
            return "\n".join(items)
        elif isinstance(data, dict):
            return json.dumps(data, indent=2)
        return str(data) if data else ""
    except Exception:
        return ""


def register_local_tools(server: MCPServer, get_client: callable):
    """Register local prompt-rendering tools that replace server-side generate tools."""

    # =========================================================================
    # COVER LETTER
    # =========================================================================

    @server.tool(
        name="applibot_render_cover_letter",
        title="Render Cover Letter Prompt",
        description=(
            "Assemble a complete cover letter generation prompt using the user's resume, "
            "memories, and the target job description. Returns a fully populated prompt "
            "that the agent's LLM should process to produce the final cover letter. "
            "This replaces applibot_generate_cover_letter when local generation is enabled."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_render_cover_letter(params: GenerateCoverLetterInput) -> str:
        """Render a cover letter prompt from templates + user data."""
        client: ApplibotClient = get_client()
        try:
            resume_text = await _fetch_resume_text(client, params.resume_id)
            if not resume_text:
                return "Error: No resume found. Please upload a resume first using applibot_upload_resume."

            memories_text = await _fetch_memories_as_text(
                client, f"cover letter skills {params.role_title or ''} {params.company_name or ''}"
            )

            prompt = CoverLetterTemplates.render(
                resume=resume_text,
                job_description=params.job_description,
                info_text=memories_text,
                company_name=params.company_name,
                role_title=params.role_title,
            )

            return (
                "=== LOCAL GENERATION MODE ===\n"
                "The following is a fully assembled prompt. Process it with your LLM to generate "
                "the cover letter. Apply /humanizer rules to the output.\n\n"
                f"{prompt}"
            )
        except Exception as e:
            return client._handle_error(e, "render_cover_letter")

    # =========================================================================
    # EXPRESSION OF INTEREST
    # =========================================================================

    @server.tool(
        name="applibot_render_eoi",
        title="Render Expression of Interest Prompt",
        description=(
            "Assemble a complete EOI / cold outreach prompt using the user's resume, "
            "memories, and target company/role info. Returns a populated prompt for the "
            "agent's LLM to process. Replaces applibot_generate_eoi."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_render_eoi(params: GenerateEOIInput) -> str:
        """Render an EOI prompt from templates + user data."""
        client: ApplibotClient = get_client()
        try:
            resume_text = await _fetch_resume_text(client, params.resume_id)
            if not resume_text:
                return "Error: No resume found. Please upload a resume first using applibot_upload_resume."

            search_query = f"expression of interest {params.company_name} {params.role_title or ''}"
            memories_text = await _fetch_memories_as_text(client, search_query)

            # EOI needs a JD-like context — use role_title + company_name + notes
            jd_context = f"Company: {params.company_name}"
            if params.role_title:
                jd_context += f"\nRole: {params.role_title}"
            if params.notes:
                jd_context += f"\nNotes: {params.notes}"

            prompt = EOITemplates.render_eoi(
                resume=resume_text,
                job_description=jd_context,
                info_text=memories_text,
                company_name=params.company_name,
                role_title=params.role_title,
                notes=params.notes,
            )

            return (
                "=== LOCAL GENERATION MODE ===\n"
                "Process the following prompt to generate the Expression of Interest. "
                "Apply /humanizer rules.\n\n"
                f"{prompt}"
            )
        except Exception as e:
            return client._handle_error(e, "render_eoi")

    # =========================================================================
    # ATS RESUME
    # =========================================================================

    @server.tool(
        name="applibot_render_ats_resume",
        title="Render ATS Resume Prompt",
        description=(
            "Assemble an ATS-optimized resume generation prompt using the user's "
            "existing resume and the target job description keywords. Returns a "
            "populated prompt for the agent's LLM. Replaces applibot_generate_ats_resume."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_render_ats_resume(params: GenerateATSResumeInput) -> str:
        """Render an ATS resume prompt from templates + user data."""
        client: ApplibotClient = get_client()
        try:
            resume_text = await _fetch_resume_text(client, params.resume_id)
            if not resume_text:
                return "Error: No resume found. Please upload a resume first using applibot_upload_resume."

            memories_text = await _fetch_memories_as_text(client, "skills experience achievements")

            prompt = ATSResumeTemplates.render(
                resume=resume_text,
                job_description=params.job_description,
                info_text=memories_text,
            )

            return (
                "=== LOCAL GENERATION MODE ===\n"
                "Process the following prompt to generate the ATS-optimized resume in markdown.\n\n"
                f"{prompt}"
            )
        except Exception as e:
            return client._handle_error(e, "render_ats_resume")

    # =========================================================================
    # DM REPLY
    # =========================================================================

    @server.tool(
        name="applibot_render_dm_reply",
        title="Render Recruiter DM Reply Prompt",
        description=(
            "Assemble a prompt for generating a professional reply to a recruiter "
            "DM, using the user's resume and memories. Returns a populated prompt "
            "for the agent's LLM. Replaces applibot_generate_dm_reply."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_render_dm_reply(params: GenerateDMReplyInput) -> str:
        """Render a DM reply prompt from templates + user data."""
        client: ApplibotClient = get_client()
        try:
            resume_text = await _fetch_resume_text(client)
            if not resume_text:
                return "Error: No resume found. Please upload a resume first using applibot_upload_resume."

            memories_text = await _fetch_memories_as_text(client, "recruiter message skills")

            prompt = DMReplyTemplates.render(
                resume=resume_text,
                dm=params.dm,
                info_text=memories_text,
                job_description=params.job_description,
            )

            return (
                "=== LOCAL GENERATION MODE ===\n"
                "Process the following prompt to generate the DM reply. "
                "Apply /humanizer rules. Keep under 1000 characters.\n\n"
                f"{prompt}"
            )
        except Exception as e:
            return client._handle_error(e, "render_dm_reply")

    # =========================================================================
    # ASK (Q&A)
    # =========================================================================

    @server.tool(
        name="applibot_render_ask",
        title="Render Profile Q&A Prompt",
        description=(
            "Assemble a prompt for answering a natural language question from "
            "the user's profile data (resume + memories). Returns a populated "
            "prompt for the agent's LLM. Replaces applibot_ask."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_render_ask(params: AskInput) -> str:
        """Render a Q&A prompt from templates + user data."""
        client: ApplibotClient = get_client()
        try:
            resume_text = await _fetch_resume_text(client, params.resume_id)
            memories_text = await _fetch_memories_as_text(client, params.question)

            prompt = AskTemplates.render(
                question=params.question,
                resume=resume_text,
                info_text=memories_text,
                context=params.context,
            )

            return (
                "=== LOCAL GENERATION MODE ===\n"
                "Process the following prompt to answer the user's question "
                "from their stored profile data.\n\n"
                f"{prompt}"
            )
        except Exception as e:
            return client._handle_error(e, "render_ask")

    # =========================================================================
    # EXTRACT META
    # =========================================================================

    @server.tool(
        name="applibot_render_extract_meta",
        title="Render Job Metadata Extraction Prompt",
        description=(
            "Assemble a prompt for extracting structured metadata (company, title, "
            "skills) from a job description. Returns a populated prompt for the "
            "agent's LLM. Replaces applibot_extract_meta."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_render_extract_meta(params: ExtractMetaInput) -> str:
        """Render a metadata extraction prompt."""
        client: ApplibotClient = get_client()
        try:
            resume_text = await _fetch_resume_text(client)

            prompt = MetaExtractionTemplates.render(
                job_description=params.job_description,
                resume=resume_text,
            )

            return (
                "=== LOCAL GENERATION MODE ===\n"
                "Process the following prompt to extract job metadata. "
                "Return structured output exactly as specified.\n\n"
                f"{prompt}"
            )
        except Exception as e:
            return client._handle_error(e, "render_extract_meta")

    # =========================================================================
    # MATCH DETAILS
    # =========================================================================

    @server.tool(
        name="applibot_render_match_details",
        title="Render Match Analysis Prompt",
        description=(
            "Assemble a prompt for analysing the fit between the user's resume "
            "and a job description. Returns a populated prompt for the agent's "
            "LLM. Replaces applibot_match_details."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_render_match_details(params: MatchDetailsInput) -> str:
        """Render a match analysis prompt."""
        client: ApplibotClient = get_client()
        try:
            resume_text = await _fetch_resume_text(client)
            if not resume_text:
                return "Error: No resume found. Please upload a resume first using applibot_upload_resume."

            memories_text = await _fetch_memories_as_text(client, "skills experience")

            prompt = AnalysisTemplates.render(
                resume=resume_text,
                job_description=params.job_description,
                info_text=memories_text,
            )

            return (
                "=== LOCAL GENERATION MODE ===\n"
                "Process the following prompt to analyse the resume vs job description match.\n\n"
                f"{prompt}"
            )
        except Exception as e:
            return client._handle_error(e, "render_match_details")

    # =========================================================================
    # STRUCTURED FORM FILL
    # =========================================================================

    @server.tool(
        name="applibot_render_form_fill_structured",
        title="Render Structured Form Fill Prompt",
        description=(
            "Assemble a prompt for answering a batch of structured job application fields "
            "using the user's resume, memories, and target job description. Returns a populated "
            "prompt that the agent's LLM processes to generate field-to-answer mappings in JSON format. "
            "Replaces applibot_form_fill_structured when local generation is enabled."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=True,
        ),
    )
    async def applibot_render_form_fill_structured(params: StructuredFormFillInput) -> str:
        """Render a structured form fill prompt."""
        client: ApplibotClient = get_client()
        try:
            resume_text = await _fetch_resume_text(client, params.resume_id)
            field_queries = " ".join([f.field_name for f in params.fields][:8])
            memories_text = await _fetch_memories_as_text(client, field_queries or "application profile")

            prompt = FormFillTemplates.render_structured(
                fields=[f.model_dump() for f in params.fields],
                resume=resume_text,
                info_text=memories_text,
                job_description=params.job_description,
            )

            return (
                "=== LOCAL GENERATION MODE ===\n"
                "The following is a fully assembled prompt. Process it with your LLM to generate "
                "the structured form answers in valid JSON format. Apply /humanizer rules to all written answers.\n\n"
                f"{prompt}"
            )
        except Exception as e:
            return client._handle_error(e, "render_form_fill_structured")

