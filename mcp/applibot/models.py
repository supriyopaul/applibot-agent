"""
Pydantic models for Applibot MCP Server inputs and outputs.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ResponseFormat(str, Enum):
    """Output format for tool responses."""
    JSON = "json"
    MARKDOWN = "markdown"


# --- Resume Models ---

class GetResumeInput(BaseModel):
    """Input model for fetching a resume."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    resume_id: Optional[str] = Field(
        default=None,
        description="Specific resume ID to fetch; defaults to latest if omitted",
    )
    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="Output format: 'markdown' or 'json'",
    )


class ListResumesInput(BaseModel):
    """Input model for listing stored resumes."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    limit: int = Field(default=50, ge=1, le=200, description="Max items to return")
    offset: int = Field(default=0, ge=0, description="Pagination offset")
    response_format: ResponseFormat = Field(
        default=ResponseFormat.JSON,
        description="Output format: 'json' or 'markdown'",
    )


class UploadResumeInput(BaseModel):
    """Input model for uploading or updating resume text."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    content: str = Field(
        ...,
        min_length=10,
        description="Full resume content (text or markdown format)",
    )


class DeleteResumeInput(BaseModel):
    """Input model for deleting a resume."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    resume_id: int = Field(..., description="ID of the resume to delete")


# --- Memory Models ---

class SearchMemoriesInput(BaseModel):
    """Input model for semantic memory search."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    query: str = Field(..., min_length=1, description="Semantic query to search stored memories")
    limit: int = Field(default=10, ge=1, le=50, description="Max results to return")
    offset: int = Field(default=0, ge=0, description="Pagination offset")
    response_format: ResponseFormat = Field(
        default=ResponseFormat.JSON,
        description="Output format: 'json' or 'markdown'",
    )


class ListMemoriesInput(BaseModel):
    """Input model for listing stored memories."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    limit: int = Field(default=50, ge=1, le=200, description="Max items to return")
    offset: int = Field(default=0, ge=0, description="Pagination offset")
    response_format: ResponseFormat = Field(
        default=ResponseFormat.JSON,
        description="Output format: 'json' or 'markdown'",
    )


class SaveMemoryInput(BaseModel):
    """Input model for saving a new memory or answered question."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    text: str = Field(
        ...,
        min_length=1,
        description="Memory text or answered question/fact to store",
    )
    format: bool = Field(
        default=True,
        description="Whether to use LLM formatting to normalize and optimize the memory text before storing",
    )


class FormatMemoryInput(BaseModel):
    """Input model for formatting unformatted memory text."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    text: str = Field(
        ...,
        min_length=1,
        description="Unformatted memory text to clean and structure using LLM",
    )


class DeleteMemoryInput(BaseModel):
    """Input model for deleting a stored memory."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    info_id: str = Field(..., min_length=1, description="Unique SHA256 ID of the memory record to delete")


class BulkMemoryItem(BaseModel):
    """Individual item for bulk memory import."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    text: str = Field(..., min_length=1, description="Memory text to import")
    format: bool = Field(default=True, description="Whether to format with LLM")


class BulkCreateMemoriesInput(BaseModel):
    """Input model for bulk importing memories."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    memories: List[BulkMemoryItem] = Field(
        ...,
        min_length=1,
        description="List of memory items to import",
    )


class ExportFormat(str, Enum):
    """Format for memory export."""
    JSON = "json"
    CSV = "csv"
    TEXT = "text"


class ExportMemoriesInput(BaseModel):
    """Input model for exporting user memories."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    format: ExportFormat = Field(
        default=ExportFormat.JSON,
        description="Export format: 'json', 'csv', or 'text'",
    )


# --- Form Fill & Generation Models ---

class FormField(BaseModel):
    """Specification of an individual form field to be answered."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    field_name: str = Field(..., description="Name or label of the form field (e.g. 'First Name', 'Expected Salary')")
    field_type: str = Field(
        default="text",
        description="Type of field: 'text', 'textarea', 'select', 'radio', 'checkbox', 'date', 'number'",
    )
    options: Optional[List[str]] = Field(
        default=None,
        description="Available choices for select/radio/checkbox fields",
    )
    context: Optional[str] = Field(
        default=None,
        description="Additional context, help text, or placeholder from the form",
    )
    required: bool = Field(
        default=True,
        description="Whether this field is mandatory for submission",
    )


class StructuredFormFillInput(BaseModel):
    """Input model for structured form filling (preferred)."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    fields: List[FormField] = Field(
        ...,
        description="List of form fields to answer in batch",
        min_length=1,
    )
    job_description: Optional[str] = Field(
        default=None,
        description="Full text of the job description for contextual answers",
    )
    resume_id: Optional[str] = Field(
        default=None,
        description="Optional ID of specific resume to use; defaults to latest",
    )
    response_format: ResponseFormat = Field(
        default=ResponseFormat.JSON,
        description="Output format: 'json' for machine-readable fill plans or 'markdown' for human reading",
    )


class MatchDetailsInput(BaseModel):
    """Input model for analyzing resume vs JD match."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    job_description: str = Field(..., min_length=10, description="Full text of the job description")
    resume_id: Optional[str] = Field(default=None, description="Optional specific resume ID")
    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="Output format: 'markdown' or 'json'",
    )


class GenerateCoverLetterInput(BaseModel):
    """Input model for generating a customized cover letter."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    job_description: str = Field(..., min_length=10, description="Job description text")
    company_name: Optional[str] = Field(default=None, description="Target company name")
    role_title: Optional[str] = Field(default=None, description="Target role title")
    tone: Optional[str] = Field(default="professional", description="Tone (e.g. 'professional', 'enthusiastic', 'concise')")
    resume_id: Optional[str] = Field(default=None, description="Optional specific resume ID")


class GenerateEOIInput(BaseModel):
    """Input model for generating an Expression of Interest."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    company_name: str = Field(..., min_length=1, description="Target company name")
    role_title: Optional[str] = Field(default=None, description="Role title if known")
    notes: Optional[str] = Field(default=None, description="Specific highlights or motivations")
    resume_id: Optional[str] = Field(default=None, description="Optional specific resume ID")


class GenerateATSResumeInput(BaseModel):
    """Input model for generating an ATS-optimized resume tailored to a JD."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    job_description: str = Field(..., min_length=10, description="Target job description text")
    resume_id: Optional[str] = Field(default=None, description="Optional base resume ID")


class GenerateDMReplyInput(BaseModel):
    """Input model for generating a reply to a recruiter or hiring manager DM."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    dm: str = Field(..., min_length=1, description="Direct message text received from the recruiter/hiring manager")
    job_description: Optional[str] = Field(
        default=None,
        description="Optional job description or role context if mentioned in the message",
    )


class AskInput(BaseModel):
    """Input model for natural language Q&A against user profile."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    question: str = Field(..., min_length=2, description="Natural language question to ask from profile data")
    context: Optional[str] = Field(default=None, description="Optional job or situation context")
    resume_id: Optional[str] = Field(default=None, description="Optional resume ID")


class ExtractMetaInput(BaseModel):
    """Input model for extracting metadata from a job description."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    job_description: str = Field(..., min_length=10, description="Job description text")
    response_format: ResponseFormat = Field(default=ResponseFormat.JSON, description="Output format")


# --- User & API Key Management Models ---

class UpdateApiKeyInput(BaseModel):
    """Input model for updating user's custom OpenAI API key."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    api_key: str = Field(..., min_length=5, description="OpenAI API key (e.g. 'sk-...')")


# --- History & Analytics Models ---

class GetHistoryInput(BaseModel):
    """Input model for fetching generation history."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    limit: int = Field(default=20, ge=1, le=100, description="Max history items")
    offset: int = Field(default=0, ge=0, description="Pagination offset")
    action_type: Optional[str] = Field(default=None, description="Filter by action type (e.g. 'cover_letter', 'form_fill')")
    response_format: ResponseFormat = Field(default=ResponseFormat.JSON, description="Output format")


class GetHistoryDetailInput(BaseModel):
    """Input model for fetching a specific history record."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    generation_id: int = Field(..., description="ID of the generation history record")
    response_format: ResponseFormat = Field(default=ResponseFormat.JSON, description="Output format")


class SetFavoriteInput(BaseModel):
    """Input model for favoriting/unfavoriting a history record."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    generation_id: int = Field(..., description="ID of the generation record")
    value: bool = Field(default=True, description="True to mark as favorite, False to unmark")


class SubmitFeedbackInput(BaseModel):
    """Input model for submitting rating and comment feedback on a generation."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    generation_id: int = Field(..., description="ID of the generation record")
    rating: Optional[int] = Field(default=None, ge=1, le=5, description="Rating from 1 to 5")
    comment: Optional[str] = Field(default=None, description="Optional textual feedback comment")


class DeleteHistoryInput(BaseModel):
    """Input model for deleting generation history."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    generation_id: Optional[int] = Field(default=None, description="Single generation ID to delete")
    ids: Optional[List[int]] = Field(default=None, description="List of generation IDs for bulk deletion")
