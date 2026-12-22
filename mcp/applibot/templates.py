"""
Prompt templates for local generation mode.

When `disable_server_generation` is enabled, the agent's own LLM handles
content generation instead of Applibot's server-side LLM. This module provides
structured templates and a render() API to assemble complete prompts from
user data (resume, memories, job description).

Template groups:
- CoverLetterTemplates — professional cover letters
- EOITemplates — expression of interest (DM, email, reply)
- ATSResumeTemplates — ATS-optimized resumes
- DMReplyTemplates — recruiter DM replies
- AnalysisTemplates — skill match analysis
- AskTemplates — Q&A from profile data
- MetaExtractionTemplates — job metadata extraction
- FormFillTemplates — form question answering (Phase 2)
- FormattingTemplates — memory/info formatting utilities
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


# =============================================================================
# SHARED BUILDING BLOCKS
# =============================================================================

HUMANIZATION_AND_FORMATTING_INSTRUCTIONS = """
HUMANIZE ALL WRITTEN CONTENT

CRITICAL: Make all writing sound natural, human, and use the FIRST PERSON ("I").

When generating ANY written content (marketing, documentation, articles, blog posts, emails, README files, or any text), follow these humanization rules:

VOCABULARY - BANNED WORDS (NEVER USE):
- delve / delving
- leverage / leveraging
- robust / robustness
- seamless / seamlessly
- pivotal
- realm
- testament
- spearhead
- revolutionize
- optimize / optimization
- utilize / utilization
- "In today's fast-paced world"
- "It's worth noting that"
- "It's important to understand"

REPLACEMENTS:
- "delve into" -> explore, look at, examine
- "leverage" -> use, take advantage of
- "robust" -> strong, solid, effective
- "seamless" -> smooth, easy
- "pivotal" -> key, important, crucial
- "optimize" -> improve, enhance
- "utilize" -> use

SENTENCE STRUCTURE:

AVOID:
- Three-item lists at end of sentences: "X involves A, B, and C."
- "It's not X, it's Y" structure
- Excessive em-dashes (-) in long sentences
- Starting sentences the same way repeatedly
- Too many comma-separated clauses

DO:
- Mix short punchy sentences with longer ones
- Use one-sentence paragraphs (totally fine)
- Break up three-item lists
- Start sentences differently each time

TONE & VOICE:

ALWAYS USE:
- Contractions: it's, don't, you'll, we're, can't, won't
- Personal pronouns: I think, you know, we've seen
- Occasional filler words: actually, really, basically, honestly
- Express clear opinions (not always balanced)
- FIRST PERSON ONLY: Always use "I", "me", "my". Never refer to the user as "the user" or "applicant".

REMOVE:
- Passive voice: "It is believed that..."
- Hedge words used too much: "may," "might," "could potentially"
- Risk-averse non-committal statements
- Detached, impersonal narrator voice

FORMATTING RULES:

AVOID:
- Excessive bullet points
- Too much bold text
- Multiple emojis per section
- Headers for everything
- Generic section titles like "Introduction" or "Key Takeaways"
- MARKDOWN FORMATTING: Do not use bold (**text**), italics (*text*), or headers (# Header).

PREFER:
- Natural paragraphs
- One emoji per section max (or none)
- Creative, specific headers
- Bold only for critical emphasis
- PLAIN TEXT ONLY: Output in plain text.

OPENING LINES - NEVER START WITH:
- "In today's fast-paced world..."
- "Have you ever wondered..."
- "It's no secret that..."
- "In the age of [X]..."
- Dictionary definitions

INSTEAD:
- Jump straight into a story
- Start with a surprising fact
- Use a short, punchy statement
- Open mid-action

TRANSITIONS - AVOID:
- "Furthermore"
- "Moreover"
- "In addition"
- "On the other hand"
- "Let's dive into"
- "Now, let's explore"

USE:
- Just start the next point (no transition needed)
- Simple "So" or "Now"
- Questions: "What about Y?"
- Simple "But" or "And"

THE HYPHEN RULE (CRITICAL):

This is the BIGGEST AI tell.

BAD: "Marketing-both digital and traditional-plays a crucial role"
GOOD: "Marketing plays a crucial role. That includes both digital and traditional approaches."

Minimize em-dash usage. Break sentences apart instead.

SPECIFICITY:

AVOID VAGUE:
- "a pivotal transformation in the digital landscape"

USE SPECIFIC:
- "companies switched from email to TikTok ads overnight"

ALWAYS INCLUDE:
- Real numbers, dates, examples
- Actual product/company names
- Concrete scenarios
- Sensory details when relevant

FINAL CHECKS BEFORE GENERATING:

1. Would this sound like a human explaining it over coffee?
2. Are there any em-dashes? (Remove most)
3. Did I use "delve," "leverage," "robust," or "seamless"? (Remove all)
4. Do sentences vary in length?
5. Are there contractions?
6. Does it have personality?
7. Is it in the first person?
8. Is it in plain text?

META INSTRUCTION:

Write like you're talking to a friend over coffee, NOT writing a research paper.
Casual beats formal. Specific beats vague. Short sentences mixed with long ones.

If the content still sounds robotic after generation, make it 20% more casual and conversational.
"""


def _build_context_block(
    context_type: str,
    context: str,
    resume: str,
    additional_info: str = "",
) -> str:
    """Build the shared context block used by most templates."""
    parts = [
        f"You are applicant GPT",
        f"For a {context_type}:",
        f"{context}\n\n",
        f"And resume:",
        f"{resume}\n\n",
    ]
    if additional_info:
        parts.extend([
            f"and additional information:",
            f"{additional_info}\n\n",
        ])
    return "\n".join(parts)


# =============================================================================
# COVER LETTER TEMPLATES
# =============================================================================

@dataclass(frozen=True)
class CoverLetterTemplates:
    """Templates for generating professional cover letters."""

    instructions: str = (
        "Craft a professional and personalized cover letter expressing interest in the job,\n"
        "The letter should be concise and clear and not be more than {max_characters} characters long.\n"
        "Do not include any skill that isn't present in the resume or information given above,\n"
        "Instead, include {{placeholders}} for information that you are unsure about,\n"
        "At the end, ask questions that might answer the {{placeholders}}. Example: Years of experience in a skill\n"
    )

    output_template: str = (
        "following is the output format that must strictly be followed:\n"
        "=====Output start=====\n"
        "Dear {Hiring Manager or Recruiter Name},\n\n"
        "{Introduction Paragraph}\n"
        "- Briefly introduce yourself and mention how you heard about the job opening.\n\n"
        "{Why You're a Good Fit}\n"
        "- Detail why you are a good fit for this job, citing specific skills and experiences that align with the job description.\n"
        "- Keyword for skills relevant to the Job description\n\n"
        "{Why You're Interested in This Job}\n"
        "- Explain why you are interested in this job and how it aligns with your career goals.\n\n"
        "Sincerely,\n"
        "{Your Name}\n"
        "{Your Contact Information}\n"
        "====\n"
        "Required information to fill any placeholders in the letter:\n"
        "Question: {Additional information required from applicant}\n"
        "Answer:\n"
        "Question: {Additional information required from applicant}\n"
        "Answer:\n"
        "...\n"
        "====\n"
        "=====Output end=====\n"
    )

    to_latex_template: str = (
        "Convert the following cover letter text into a professional LaTeX document format that can be compiled to PDF:\n\n"
        "=====Cover Letter Text=====\n"
        "{cover_letter_text}\n"
        "=====End=====\n\n"
        "Create a complete, compilable LaTeX document with:\n"
        "- Professional business letter formatting\n"
        "- Proper margins and spacing (1-inch margins)\n"
        "- Clean, readable typography using standard fonts\n"
        "- Simple layout with date and content only\n"
        "- Professional styling appropriate for job applications\n\n"
        "CRITICAL INSTRUCTIONS:\n"
        "- DO NOT add any addresses, phone numbers, or contact information that are not explicitly provided in the cover letter text\n"
        "- DO NOT use placeholder addresses like \"123 Main Street\" or \"456 Company Address\"\n"
        "- DO NOT include \\\\address{{}} command unless real address information is provided in the original text\n"
        "- Only use information that is actually present in the cover letter text\n"
        "- If no address is provided, omit address blocks entirely\n"
        "- Focus on clean, simple formatting of the actual content\n\n"
        "IMPORTANT: You must follow the exact output format below. Do not use markdown code blocks or any other formatting.\n\n"
        "=====LaTeX Code start=====\n"
        "\\\\documentclass[11pt]{{letter}}\n"
        "\\\\usepackage[a4paper, margin=1in]{{geometry}}\n"
        "\\\\usepackage{{hyperref}}\n"
        "\\\\usepackage{{times}}\n\n"
        "% Your complete LaTeX code here starting with document structure\n"
        "% Include all packages, document class, and content\n"
        "% End with \\\\end{{document}}\n"
        "=====LaTeX Code end=====\n"
    )

    @staticmethod
    def render(
        resume: str,
        job_description: str,
        info_text: str = "",
        max_characters: int = 2000,
        company_name: Optional[str] = None,
        role_title: Optional[str] = None,
    ) -> str:
        """Assemble a complete cover letter generation prompt."""
        templates = CoverLetterTemplates()
        context = _build_context_block(
            context_type="job description",
            context=job_description,
            resume=resume,
            additional_info=info_text,
        )
        instructions = templates.instructions.format(max_characters=max_characters)
        extra_context = ""
        if company_name:
            extra_context += f"\nTarget company: {company_name}"
        if role_title:
            extra_context += f"\nTarget role: {role_title}"

        return (
            f"{context}"
            f"{extra_context}\n\n"
            f"{instructions}\n"
            f"{HUMANIZATION_AND_FORMATTING_INSTRUCTIONS}\n\n"
            f"{templates.output_template}"
        )


# =============================================================================
# EXPRESSION OF INTEREST TEMPLATES
# =============================================================================

@dataclass(frozen=True)
class EOITemplates:
    """Templates for Expression of Interest messages (DM, email, reply)."""

    dm_initiation_instructions: str = (
        "Craft a casual direct message expressing interest in the job,\n"
        "the message should not be more than {max_characters} characters long,\n"
        "Do not include any skill that isn't present in the resume or information given above,\n"
        "Instead include {{placeholders}} for information that you are unsure about,\n"
        "At the end ask questions that might answer the {{placeholders}}. Example: Years of experience in a skill\n"
    )

    email_initiation_instructions: str = (
        "Craft a professional email expressing interest in the job,\n"
        "The email should be concise and clear and not be more than {max_characters} characters long.\n"
        "Do not include any skill that isn't present in the resume or information given above,\n"
        "Instead, include {{placeholders}} for information that you are unsure about,\n"
        "At the end, ask questions that might answer the {{placeholders}}. Example: Years of experience in a skill\n"
    )

    dm_reply_instructions: str = (
        "Craft a professional and polite response expressing your gratitude and interest in the potential job role.\n"
        "The message should not be more than {max_characters} characters long,\n"
        "Ensure to address any points or questions raised by the recruiter and provide any additional information requested.\n"
        "Keep the message concise and focused on expressing your interest and availability for further discussions.\n"
        "Do not include any skill that isn't present in the resume or information given above,\n"
        "Instead include {{placeholders}} for information that you are unsure about,\n"
        "At the end ask questions that might answer the {{placeholders}}. Example: Expected CTC\n"
    )

    dm_initiation_output: str = (
        "following is the output format that must strictly be followed:\n"
        "=====Output start=====\n"
        "Hi {Fist name of Recruiter or Hiring Manager},\n"
        "{Expression of interest}\n"
        "{Reasons applicant good match:}\n"
        "* {The main skill that I have in my resume and is also mentioned in the job description}\n"
        "* {Other relevant skills required in the job description that I posess}\n"
        "* {More bullet points}\n"
        "...\n"
        "Attaching my resume for your reference.\n\n"
        "====\n"
        "Required information to fill any placeholders in the message:\n"
        "Question: {Additional information required from applicant}\n"
        "Answer:\n"
        "Question: {Additional information required from applicant}\n"
        "Answer:\n"
        "...\n"
        "====\n"
        "=====Output end=====\n"
    )

    email_initiation_output: str = (
        "following is the output format that must strictly be followed:\n"
        "=====Output start=====\n"
        "Send to: {Email of Recruiter or Hiring Manager}\n"
        "Subject: Expression of Interest: {Job Title} - {Your Name}\n\n"
        "Hi {Fist name of Recruiter or Hiring Manager},\n"
        "{Greetings or context if Recruiter or Hiring Manager initiated the conversation}\n\n"
        "{Expression of interest}\n"
        "{Reasons why I am a good match:}\n"
        "* {The main skill that I have in my resume and is also mentioned in the job description}\n"
        "* {Other relevant skills required in the job description that I possess}\n"
        "* {Address any points or questions raised by the recruiter}\n"
        "...\n\n"
        "I have attached my resume for your reference and would welcome the opportunity to discuss how I can contribute to {Company Name}.\n"
        "Thank you for considering my application. I look forward to the opportunity to speak with you to discuss my application further.\n\n"
        "Best Regards,\n"
        "{Applicant Name}\n"
        "{Applicant Contact Information}\n"
        "====\n"
        "Required information to fill any placeholders in the email:\n"
        "Question: {Additional information required from applicant}\n"
        "Answer:\n"
        "Question: {Additional information required from applicant}\n"
        "Answer:\n"
        "...\n"
        "====\n"
        "=====Output end=====\n"
    )

    dm_reply_output: str = (
        "following is the output format that must strictly be followed:\n"
        "=====Output start=====\n"
        "Hi {Fist name of Recruiter or Hiring Manager},\n\n"
        "Thank you for reaching out and considering me for the {Job role}.\n"
        "I am grateful for the opportunity and very interested in learning more about it.\n\n"
        "* {Address any points or questions raised by the recruiter}\n"
        "* {Address any points or questions raised by the recruiter}\n"
        "{Provide any additional information requested}\n\n"
        "I am looking forward to discussing this opportunity further and exploring how I can contribute to {Company Name}.\n"
        "Please let me know a convenient time for you when we can arrange a meeting or a call.\n\n"
        "Best Regards,\n"
        "{Applicant name}\n\n"
        "====\n"
        "Required information to fill any placeholders in the reply:\n"
        "Question: {Additional information required from applicant}\n"
        "Answer:\n"
        "Question: {Additional information required from applicant}\n"
        "Answer:\n"
        "...\n"
        "====\n"
        "=====Output end=====\n"
    )

    @staticmethod
    def render_eoi(
        resume: str,
        job_description: str,
        info_text: str = "",
        company_name: Optional[str] = None,
        role_title: Optional[str] = None,
        notes: Optional[str] = None,
        max_characters: int = 1000,
    ) -> str:
        """Assemble an EOI generation prompt (DM initiation style)."""
        templates = EOITemplates()
        context = _build_context_block(
            context_type="job description",
            context=job_description,
            resume=resume,
            additional_info=info_text,
        )
        instructions = templates.dm_initiation_instructions.format(max_characters=max_characters)
        extra = ""
        if company_name:
            extra += f"\nTarget company: {company_name}"
        if role_title:
            extra += f"\nTarget role: {role_title}"
        if notes:
            extra += f"\nAdditional notes: {notes}"

        return (
            f"{context}"
            f"{extra}\n\n"
            f"{instructions}\n"
            f"{HUMANIZATION_AND_FORMATTING_INSTRUCTIONS}\n\n"
            f"{templates.dm_initiation_output}"
        )


# =============================================================================
# ATS RESUME TEMPLATES
# =============================================================================

@dataclass(frozen=True)
class ATSResumeTemplates:
    """Templates for ATS-optimized resume generation."""

    generation_instructions: str = (
        "Create an ATS-optimized resume in markdown format based on the job description and existing resume:\n\n"
        "=====Job Description=====\n"
        "{job_description}\n"
        "=====End=====\n\n"
        "=====Current Resume=====\n"
        "{resume}\n"
        "=====End=====\n\n"
        "=====Additional Info=====\n"
        "{info_text}\n"
        "=====End=====\n\n"
        "Instructions:\n"
        "1. Identify key ATS keywords from the job description\n"
        "2. Map existing skills/experience to job requirements\n"
        "3. Optimize content for ATS parsing while maintaining readability\n"
        "4. Do NOT fabricate information - use only provided data\n"
        "5. Do NOT include placeholders - omit sections if information is missing\n"
        "6. Prioritize relevant experience and skills\n"
        "7. Include industry-specific keywords when applicable\n"
        "8. Output ONLY in clean markdown format\n"
        '9. CRITICAL: Do NOT mention "ATS", "ATS Keywords", or "Optimized for ATS" anywhere in the resume. '
        'The optimization must be invisible and natural. Headers should be standard (e.g., "Technical Skills" '
        'instead of "Core Skills (ATS Keywords)").\n\n'
        "Generate a complete ATS-optimized resume in markdown format with proper headers, bullet points, and structure.\n"
        "The output should be clean markdown that can be easily converted to HTML/PDF.\n\n"
        "Your output should strictly follow the format below:\n"
        "=====Resume start=====\n"
        "[Your complete markdown resume here with proper formatting]\n"
        "=====Resume end=====\n"
    )

    markdown_to_html: str = (
        "Convert the following markdown resume into a professional HTML document with embedded CSS styling:\n\n"
        "=====Markdown Resume=====\n"
        "{markdown_resume}\n"
        "=====End=====\n\n"
        "Requirements:\n"
        "1. Create a complete HTML document with embedded CSS\n"
        "2. Use professional, clean styling suitable for a resume\n"
        "3. Ensure ATS-friendly formatting (simple structure, readable fonts)\n"
        "4. Include proper spacing, margins, and typography\n"
        "5. Make it print-friendly for PDF conversion\n"
        "6. Use standard web fonts (Arial, Helvetica, sans-serif)\n"
        "7. Ensure proper contrast and readability\n"
        "8. Structure sections clearly with appropriate heading levels\n"
        "9. Style lists and bullet points professionally\n"
        "10. Optimize for both screen and print viewing\n\n"
        "Output a complete HTML document that can be directly converted to PDF.\n"
        "Do not include any explanatory text - output only the HTML code.\n"
        "Do not wrap the HTML in markdown code blocks (```html or ```).\n"
        "Start directly with <!DOCTYPE html> and end with </html>.\n"
    )

    @staticmethod
    def render(
        resume: str,
        job_description: str,
        info_text: str = "",
    ) -> str:
        """Assemble an ATS resume generation prompt."""
        templates = ATSResumeTemplates()
        return templates.generation_instructions.format(
            job_description=job_description,
            resume=resume,
            info_text=info_text,
        )


# =============================================================================
# DM REPLY TEMPLATES
# =============================================================================

@dataclass(frozen=True)
class DMReplyTemplates:
    """Templates for recruiter DM reply generation."""

    template: str = (
        "Based on the provided Recruiter's Direct Message:\n"
        "=====DM start=====\n"
        "{dm}\n"
        "=====DM end=====\n"
        "Generate a response that addresses the recruiter's message while highlighting "
        "the applicant's fit for the mentioned position.\n"
        "The output should be within a well-defined block with placeholders for the applicant's "
        "name and for any answers to questions asked.\n"
        "Ensure that the response is under 1000 characters and uses plain text bullet points "
        "(do not use markdown formatting such as asterisks, underscores, or hash symbols).\n"
        "Do not include any unnecessary placeholders.\n"
        "The final output must strictly follow this format:\n"
        "=====DM Response start=====\n"
        "Hi [Recruiter's Name if present in DM],\n"
        "[Response content]\n"
        "=====DM Response end=====\n"
    )

    fill_template: str = (
        "Given the provided template and user-provided information, generate a response:\n"
        "=====Response Template start=====\n"
        "{dm_reply_template}\n"
        "=====Response Template end=====\n"
        "From the user's information:\n"
        "=====Resume start=====\n"
        "{resume}\n"
        "=====Resume end=====\n"
        "=====Info start=====\n"
        "{info_text}\n"
        "=====Info end=====\n\n"
        "Fill in the placeholders using the resume and info text. Do not fabricate any information "
        "and remove points for which data is not provided.\n"
        "Ensure the output is under 1000 characters, uses plain text bullet points "
        "(no markdown formatting), and avoids unnecessary placeholders.\n"
        "The final output must strictly follow this format:\n"
        "=====Response start=====\n"
        "[Fully filled Expression of Interest based on the provided user information]\n"
        "=====Response end=====\n"
    )

    @staticmethod
    def render(
        resume: str,
        dm: str,
        info_text: str = "",
        job_description: Optional[str] = None,
    ) -> str:
        """Assemble a DM reply generation prompt."""
        templates = DMReplyTemplates()
        context = _build_context_block(
            context_type="recruiter direct message",
            context=dm,
            resume=resume,
            additional_info=info_text,
        )
        jd_section = ""
        if job_description:
            jd_section = (
                f"\nJob context:\n"
                f"=====Job Description start=====\n"
                f"{job_description}\n"
                f"=====Job Description end=====\n"
            )

        return (
            f"{context}"
            f"{jd_section}\n"
            f"{templates.template.format(dm=dm)}\n"
            f"{HUMANIZATION_AND_FORMATTING_INSTRUCTIONS}\n\n"
            f"{templates.fill_template.format(dm_reply_template='[Use the template above]', resume=resume, info_text=info_text)}"
        )


# =============================================================================
# ANALYSIS / MATCH TEMPLATES
# =============================================================================

@dataclass(frozen=True)
class AnalysisTemplates:
    """Templates for skill match analysis between resume and JD."""

    template: str = (
        "Given the provided information, perform the following analysis to understand "
        "the candidate's fit for the job role:\n"
        "=====Job Description start=====\n"
        "{job_description}\n"
        "=====Job Description end=====\n\n"
        "=====Resume start=====\n"
        "{resume}\n"
        "=====Resume end=====\n\n"
        "=====Additional Information start=====\n"
        "{info_text}\n"
        "=====Additional Information end=====\n\n"
        "1. Identify, list, and rank the top skills required for the job as mentioned "
        "in the job description, sorted by their apparent importance.\n"
        "2. Compare the skills of the applicant from the provided resume and additional "
        "information against the skills required for the job.\n"
        "3. Score the candidate's fit for the role out of ten, based on the alignment "
        "of their skills with the job requirements.\n\n"
        "Ensure to format the output as follows:\n"
        "=====Skills Analysis start=====\n"
        "- Skill 1: skill name (✗) [Similar skill: similar skill name]\n"
        "- Skill 2: skill name (✓)\n"
        "- Skill 3: skill_name (✗)\n"
        "...\n\n"
        "Score: X/10\n"
        "=====Skills Analysis end=====\n"
    )

    @staticmethod
    def render(
        resume: str,
        job_description: str,
        info_text: str = "",
    ) -> str:
        """Assemble a match/analysis prompt."""
        templates = AnalysisTemplates()
        return templates.template.format(
            job_description=job_description,
            resume=resume,
            info_text=info_text,
        )


# =============================================================================
# ASK (Q&A) TEMPLATES
# =============================================================================

@dataclass(frozen=True)
class AskTemplates:
    """Templates for natural language Q&A against user profile data."""

    template: str = (
        "Given the user's question and their stored information, provide a helpful response "
        "based on the information available in their resume and stored data. Try your best to "
        "answer the question using the available information, even if it requires extracting or "
        "inferring details from the provided content.\n\n"
        "User's Question:\n"
        "=====Question start=====\n"
        "{question}\n"
        "=====Question end=====\n\n"
        "Available Information:\n"
        "=====Resume start=====\n"
        "{resume}\n"
        "=====Resume end=====\n\n"
        "=====Info start=====\n"
        "{info_text}\n"
        "=====Info end=====\n\n"
        "Instructions:\n"
        "1. Always attempt to provide a helpful answer using the available information\n"
        "2. Extract relevant details from the resume and stored info that relate to the question\n"
        "3. If asking about summaries, skills, experience, etc., compile the relevant information "
        "from what's available\n"
        "4. Only state \"I don't have enough information\" if there is truly no relevant information "
        "in the provided data\n"
        "5. If the question is completely unrelated to professional information, say "
        "\"I can only answer questions about your professional information stored in the system\"\n"
        "6. Be thorough and helpful - use all relevant information from the resume and stored data\n"
        "7. If you need to synthesize information from multiple sections, clearly explain what "
        "you're drawing from\n\n"
        "Your response should follow this format:\n"
        "=====Answer start=====\n"
        "[Your helpful response using the available information from the resume and stored data]\n"
        "=====Answer end=====\n"
    )

    @staticmethod
    def render(
        question: str,
        resume: str,
        info_text: str = "",
        context: Optional[str] = None,
    ) -> str:
        """Assemble a Q&A prompt."""
        templates = AskTemplates()
        prompt = templates.template.format(
            question=question,
            resume=resume,
            info_text=info_text,
        )
        if context:
            prompt = f"Context: {context}\n\n{prompt}"
        return f"{prompt}\n{HUMANIZATION_AND_FORMATTING_INSTRUCTIONS}"


# =============================================================================
# METADATA EXTRACTION TEMPLATES
# =============================================================================

@dataclass(frozen=True)
class MetaExtractionTemplates:
    """Templates for extracting structured metadata from job descriptions."""

    template: str = (
        "Based on the provided Job Description and Resume:\n"
        "=====Job Description=====\n"
        "{job_description}\n"
        "=====End=====\n"
        "=====Current Resume=====\n"
        "{resume}\n"
        "=====End=====\n\n"
        "Extract the following information:\n"
        '1. Applicant Name (from the resume)\n'
        '2. Company Name (from the job description, or "Company" if not found)\n'
        "3. A short summary (max 200 characters) of the job.\n"
        "4. Matching skills (comma separated list of skills found in both the resume and job description).\n\n"
        "Return EXACTLY in this format:\n"
        "=====Output start=====\n"
        "Applicant Name: [Name]\n"
        "Company Name: [Company]\n"
        "Summary: [Summary]\n"
        "Matching Skills: [Skill 1, Skill 2, ...]\n"
        "=====Output end=====\n"
    )

    @staticmethod
    def render(
        job_description: str,
        resume: str,
    ) -> str:
        """Assemble a metadata extraction prompt."""
        templates = MetaExtractionTemplates()
        return templates.template.format(
            job_description=job_description,
            resume=resume,
        )


# =============================================================================
# FORM FILL TEMPLATES
# =============================================================================

@dataclass(frozen=True)
class FormFillTemplates:
    """Templates for structured form question answering."""

    structured_fill_template: str = (
        "You are an expert job application assistant. Your task is to generate accurate, personalized, "
        "and humanized answers for each form field below on behalf of the applicant.\n\n"
        "{humanization_instructions}\n\n"
        "RULES FOR ANSWERING:\n"
        "1. Write in the first person ('I', 'me', 'my').\n"
        "2. For fields with provided options (e.g. select, radio, dropdown, checkbox): "
        "You MUST choose the most appropriate option verbatim from the provided options list.\n"
        "3. For free-form text or long-answer questions (e.g. 'Why do you want to work here?', 'Describe a challenging project'): "
        "Base answers strictly on the applicant's real resume and profile/memories. "
        "Connect their experience directly to the job description requirements. Do not fabricate metrics, employers, or credentials.\n"
        "4. For salary or compensation questions: Use figures from memories/resume if available; otherwise provide a standard or reasonable response.\n"
        "5. If an answer cannot be determined from the user's information and has no options, return 'Not sure!' or null.\n"
        "6. OUTPUT FORMAT: Return a valid JSON object mapping each exact field name to its answer string or array of strings (for multi-select).\n\n"
        "Example JSON output:\n"
        "{{\n"
        '  "First Name": "Jane",\n'
        '  "Years of Experience": "5",\n'
        '  "Are you authorized to work in the US?": "Yes"\n'
        "}}\n\n"
        "=====TARGET JOB DESCRIPTION=====\n"
        "{job_description}\n\n"
        "=====APPLICANT RESUME=====\n"
        "{resume}\n\n"
        "=====APPLICANT MEMORIES / PROFILE INFO=====\n"
        "{info_text}\n\n"
        "=====FORM FIELDS TO FILL=====\n"
        "{fields_text}\n\n"
        "Return ONLY the valid JSON object."
    )

    extraction_template: str = (
        "From the provided unformatted Form:\n"
        "=====Form start=====\n"
        "{unformatted_info}\n"
        "=====Form end=====\n"
        "Extract key details and frame them as empty questions. Your output should help in "
        "understanding what kind of details can be extracted from the given unformatted information. "
        "Present the questions in a list format.\n"
        "Your output should strictly follow the example provided below:\n"
        "=====Questions start=====\n"
        "- What is the name?\n"
        "- How many years of experience does the individual have?\n"
        "- What is the highest level of education achieved?\n"
        "- Can you list some of the skills?\n"
        "...\n"
        "=====Questions end=====\n"
    )

    response_template: str = (
        "Given the set of questions and user-provided information, extract and format the answers "
        "to the questions using the user's information:\n"
        "=====Questions start=====\n"
        "{questions}\n"
        "=====Questions end=====\n"
        "From the user's information:\n"
        "=====Resume start=====\n"
        "{resume}\n"
        "=====Resume end=====\n"
        "=====Info start=====\n"
        "{info_text}\n"
        "=====Info end=====\n"
        'Format the answers to the questions in the format: <Question: Answer>. If an answer to a '
        'question is not found in the user\'s information, fill it as "Not sure!".\n'
        "Your output should strictly follow the example provided below:\n"
        "=====Answers start=====\n"
        "What is your name?: John Doe\n"
        "How many years of experience do you have?: 6\n"
        "What's your highest level of education?: Bachelor's Degree\n"
        "List some of your skills: Project Management, Agile Methodologies, Scrum\n"
        "Who was your previous employer?: TechCorp\n"
        "What's your email address?: john.doe@example.com\n"
        "Do you have a passport?: Not sure!\n"
        "...\n"
        "=====Answers end=====\n"
    )

    @staticmethod
    def render_structured(
        fields: list[dict[str, Any]],
        resume: str,
        info_text: str = "",
        job_description: Optional[str] = None,
    ) -> str:
        """Assemble a prompt for answering a batch of structured form fields."""
        templates = FormFillTemplates()
        fields_formatted = []
        for i, f in enumerate(fields, 1):
            name = f.get("field_name") or f.get("name") or f"Field {i}"
            ftype = f.get("field_type") or "text"
            required = "Required" if f.get("required", True) else "Optional"
            options = f.get("options")
            context = f.get("context")

            line = f"{i}. {name} [Type: {ftype}, {required}]"
            if options:
                line += f"\n   Options: {json.dumps(options)}"
            if context:
                line += f"\n   Context/Help: {context}"
            fields_formatted.append(line)

        fields_text = "\n\n".join(fields_formatted)

        return templates.structured_fill_template.format(
            humanization_instructions=HUMANIZATION_AND_FORMATTING_INSTRUCTIONS,
            job_description=job_description or "Not provided",
            resume=resume or "No resume provided",
            info_text=info_text or "No additional memories provided",
            fields_text=fields_text,
        )


# =============================================================================
# FORMATTING TEMPLATES
# =============================================================================

@dataclass(frozen=True)
class FormattingTemplates:
    """Templates for formatting raw user information."""

    info_formatting: str = (
        "From the given user information input, which may be poorly formatted, empty, or partially filled out:\n"
        "=====Unformatted Info start=====\n"
        "{unformatted_info}\n"
        "=====Unformatted Info end=====\n"
        "Reformat the information and values to adhere to the specified format: <Field: Value>.\n"
        "Value any field not found in the above given information should be removed.\n"
        "Your output should strictly follow the example provided below:\n"
        "=====Info start=====\n"
        "Name: John Doe\n"
        "Total experience in years: 6\n"
        "Highest Level of Education: Bachelor's Degree\n"
        "Skills: Project Management, Agile Methodologies, Scrum\n"
        "Previous Employer: TechCorp\n"
        "Email: john.doe@example.com\n"
        "...\n"
        "=====Info end=====\n"
    )


# =============================================================================
# TEMPLATE REGISTRY — Flat name-to-renderer mapping for programmatic access
# =============================================================================

TEMPLATE_REGISTRY = {
    "cover_letter": CoverLetterTemplates.render,
    "eoi": EOITemplates.render_eoi,
    "ats_resume": ATSResumeTemplates.render,
    "dm_reply": DMReplyTemplates.render,
    "match_details": AnalysisTemplates.render,
    "ask": AskTemplates.render,
    "extract_meta": MetaExtractionTemplates.render,
    "form_fill_structured": FormFillTemplates.render_structured,
}
