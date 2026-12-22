"""
Schema matching utility for form-pattern-recognizer skill.

Provides functions for normalizing field labels, extracting form schemas,
computing schema similarity, and finding best matches among known schemas.
"""

import json
import re
from pathlib import Path
from typing import Optional


CANONICAL_FIELDS_PATH = Path(__file__).parent.parent / "schemas" / "canonical-fields.json"
FORM_SCHEMAS_DIR = Path(__file__).parent.parent.parent / "fill-job-application" / "cache" / "form-schemas"
ATS_FINGERPRINTS_PATH = Path(__file__).parent.parent / "schemas" / "ats-fingerprints.json"


def _load_canonical_fields() -> dict:
    """Load canonical field definitions."""
    if CANONICAL_FIELDS_PATH.exists():
        data = json.loads(CANONICAL_FIELDS_PATH.read_text())
        return data.get("canonical_fields", {})
    return {}


def _normalize_text(text: str) -> str:
    """Normalize text for comparison: lowercase, strip punctuation/whitespace."""
    text = text.lower().strip()
    text = re.sub(r"[*?!.,;:'\"-]+", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _levenshtein_distance(s1: str, s2: str) -> int:
    """Compute Levenshtein edit distance between two strings."""
    if len(s1) < len(s2):
        return _levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)

    prev_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        curr_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = prev_row[j + 1] + 1
            deletions = curr_row[j] + 1
            substitutions = prev_row[j] + (c1 != c2)
            curr_row.append(min(insertions, deletions, substitutions))
        prev_row = curr_row

    return prev_row[-1]


def normalize_label(label: str) -> str:
    """
    Normalize a field label to its canonical form.

    First tries exact match against known variants, then falls back
    to fuzzy matching (normalized Levenshtein distance < 0.3).

    Args:
        label: The original field label text

    Returns:
        Canonical field name (e.g., "first_name") or a snake_case
        version of the original label if no canonical match is found.
    """
    canonical_fields = _load_canonical_fields()
    normalized = _normalize_text(label)

    # Exact match against known variants
    for canonical_name, field_def in canonical_fields.items():
        for variant in field_def.get("variants", []):
            if _normalize_text(variant) == normalized:
                return canonical_name

    # Fuzzy match (Levenshtein distance < 0.3 of max length)
    best_match = None
    best_distance = float("inf")
    for canonical_name, field_def in canonical_fields.items():
        for variant in field_def.get("variants", []):
            norm_variant = _normalize_text(variant)
            distance = _levenshtein_distance(normalized, norm_variant)
            max_len = max(len(normalized), len(norm_variant))
            if max_len > 0 and distance / max_len < 0.3:
                if distance < best_distance:
                    best_distance = distance
                    best_match = canonical_name

    if best_match:
        return best_match

    # Fallback: convert to snake_case
    result = re.sub(r"[^a-z0-9\s]", "", normalized)
    result = re.sub(r"\s+", "_", result)
    return result or "unknown_field"


def extract_schema(fill_plan: dict, evaluation_results: Optional[dict] = None) -> dict:
    """
    Extract a normalized form schema from a fill plan and optional evaluation.

    Args:
        fill_plan: The fill plan JSON from the planner
        evaluation_results: Optional evaluator results for verification status

    Returns:
        Normalized schema dict ready for storage/comparison
    """
    import hashlib
    from datetime import datetime, timezone

    metadata = fill_plan.get("metadata", {})
    fields = fill_plan.get("fields", [])

    schema_fields = []
    for field in fields:
        label = field.get("label", "")
        canonical = normalize_label(label)
        schema_fields.append({
            "canonical_name": canonical,
            "original_label": label,
            "type": field.get("type", "text"),
            "required": field.get("required", False),
            "section": field.get("section", ""),
        })

    # Detect ATS from URL
    ats_id = detect_ats(metadata.get("job_url", ""))

    # Generate a hash for deduplication
    field_signature = "|".join(
        sorted(f["canonical_name"] for f in schema_fields)
    )
    schema_hash = hashlib.sha256(field_signature.encode()).hexdigest()[:12]

    return {
        "ats": ats_id or metadata.get("platform", "unknown"),
        "url_pattern": metadata.get("job_url", ""),
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "from_company": metadata.get("company", ""),
        "fields": schema_fields,
        "field_count": len(schema_fields),
        "custom_question_count": sum(
            1
            for f in schema_fields
            if f["canonical_name"].startswith("unknown_") or f["canonical_name"].startswith("how_") or f["canonical_name"].startswith("why_")
        ),
        "schema_hash": schema_hash,
    }


def compute_similarity(schema_a: dict, schema_b: dict) -> float:
    """
    Compute similarity between two schemas using Jaccard index on
    canonical field names, with bonus for matching field types.

    Args:
        schema_a: First schema
        schema_b: Second schema

    Returns:
        Similarity score between 0.0 and 1.0
    """
    fields_a = {f["canonical_name"] for f in schema_a.get("fields", [])}
    fields_b = {f["canonical_name"] for f in schema_b.get("fields", [])}

    if not fields_a and not fields_b:
        return 1.0
    if not fields_a or not fields_b:
        return 0.0

    intersection = fields_a & fields_b
    union = fields_a | fields_b

    jaccard = len(intersection) / len(union) if union else 0.0

    # Type agreement bonus (up to 10%)
    if intersection:
        types_a = {
            f["canonical_name"]: f.get("type", "text")
            for f in schema_a.get("fields", [])
        }
        types_b = {
            f["canonical_name"]: f.get("type", "text")
            for f in schema_b.get("fields", [])
        }
        type_matches = sum(
            1 for name in intersection if types_a.get(name) == types_b.get(name)
        )
        type_bonus = 0.1 * (type_matches / len(intersection))
    else:
        type_bonus = 0.0

    return min(1.0, jaccard + type_bonus)


def detect_ats(url: str) -> Optional[str]:
    """
    Detect ATS platform from a URL using fingerprint patterns.

    Based on career-ops VENDOR_HOST_PATTERNS.

    Args:
        url: The job posting or application URL

    Returns:
        ATS identifier string or None
    """
    if not url:
        return None
    try:
        from urllib.parse import urlparse

        parsed = urlparse(url)
        host = parsed.hostname or ""
        host = host.lower()
    except Exception:
        return None

    # Direct pattern matching (from career-ops detectVendor)
    if re.search(r"(^|\.)greenhouse\.io$", host):
        return "greenhouse"
    if host == "jobs.lever.co" or host.endswith(".lever.co"):
        return "lever"
    if host == "jobs.ashbyhq.com" or host.endswith(".ashbyhq.com"):
        return "ashby"
    if host.endswith(".myworkdayjobs.com") or host.endswith(".myworkdaysite.com"):
        return "workday"
    if host.endswith(".icims.com"):
        return "icims"
    if host.endswith(".indeed.com") or host == "indeed.com":
        return "indeed"
    if host.endswith(".bamboohr.com"):
        return "bamboohr"

    return None


def find_best_match(
    new_schema: dict,
    known_schemas: Optional[list] = None,
    threshold: float = 0.8,
) -> tuple[Optional[dict], float]:
    """
    Find the best matching schema from stored schemas.

    Args:
        new_schema: The schema to match against
        known_schemas: List of known schemas (loads from disk if None)
        threshold: Minimum similarity score to consider a match

    Returns:
        Tuple of (best_matching_schema, similarity_score) or (None, 0.0)
    """
    if known_schemas is None:
        known_schemas = load_known_schemas()

    best_schema = None
    best_score = 0.0

    for schema in known_schemas:
        score = compute_similarity(new_schema, schema)
        if score > best_score:
            best_score = score
            best_schema = schema

    if best_score >= threshold:
        return best_schema, best_score
    return None, best_score


def load_known_schemas() -> list:
    """Load all stored form schemas from the cache directory."""
    schemas = []
    if not FORM_SCHEMAS_DIR.exists():
        return schemas
    for path in FORM_SCHEMAS_DIR.glob("*.json"):
        if path.name == ".gitkeep":
            continue
        try:
            schemas.append(json.loads(path.read_text()))
        except (json.JSONDecodeError, OSError):
            continue
    return schemas


def save_schema(schema: dict) -> Path:
    """Save a schema to the form-schemas cache directory."""
    FORM_SCHEMAS_DIR.mkdir(parents=True, exist_ok=True)
    ats = schema.get("ats", "unknown")
    schema_hash = schema.get("schema_hash", "nohash")
    filename = f"{ats}-{schema_hash}.json"
    path = FORM_SCHEMAS_DIR / filename
    path.write_text(json.dumps(schema, indent=2))
    return path


if __name__ == "__main__":
    import sys

    if "--test" in sys.argv:
        # Quick self-test
        assert normalize_label("First Name") == "first_name"
        assert normalize_label("First name *") == "first_name"
        assert normalize_label("Phone Number") == "phone_number"
        assert normalize_label("Mobile Number") == "phone_number"
        assert normalize_label("Are you authorized to work in the US?") == "work_authorization"
        assert normalize_label("Some Totally Custom Question") != ""

        assert detect_ats("https://boards.greenhouse.io/acme/jobs/123") == "greenhouse"
        assert detect_ats("https://jobs.lever.co/acme/456") == "lever"
        assert detect_ats("https://acme.wd5.myworkdayjobs.com/en/careers") == "workday"
        assert detect_ats("https://jobs.ashbyhq.com/acme") == "ashby"
        assert detect_ats("https://example.com/careers") is None

        schema_a = {"fields": [
            {"canonical_name": "first_name", "type": "text"},
            {"canonical_name": "last_name", "type": "text"},
            {"canonical_name": "email", "type": "email"},
            {"canonical_name": "resume_upload", "type": "file"},
        ]}
        schema_b = {"fields": [
            {"canonical_name": "first_name", "type": "text"},
            {"canonical_name": "last_name", "type": "text"},
            {"canonical_name": "email", "type": "email"},
            {"canonical_name": "phone_number", "type": "tel"},
            {"canonical_name": "resume_upload", "type": "file"},
        ]}
        sim = compute_similarity(schema_a, schema_b)
        assert 0.7 < sim < 1.0, f"Expected ~0.8+, got {sim}"

        print("✅ All self-tests passed")
    else:
        print("Usage: python3 schema_matcher.py --test")
