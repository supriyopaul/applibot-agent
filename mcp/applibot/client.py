"""
Async HTTP client for Applibot API.
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Dict, Optional
import httpx

from mcp.applibot.config import ApplibotConfig


class ApplibotAPIError(Exception):
    """Custom exception with actionable diagnostic information."""

    def __init__(self, message: str, status_code: Optional[int] = None, suggestion: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.suggestion = suggestion

    def to_user_message(self) -> str:
        parts = [f"Applibot API Error: {self.message}"]
        if self.status_code:
            parts.append(f"(HTTP {self.status_code})")
        if self.suggestion:
            parts.append(f"\nSuggestion: {self.suggestion}")
        return " ".join(parts[:2]) + ("" if len(parts) < 3 else parts[2])


class ApplibotClient:
    """HTTP Client interacting with the Applibot backend."""

    def __init__(self, config: ApplibotConfig, client: Optional[httpx.AsyncClient] = None):
        self.config = config
        self._external_client = client is not None
        base_url = (config.api_url or "https://applibot.io").strip().rstrip("/")
        # If user specifies the production frontend domain, route directly to the Cloud Run API backend
        if base_url in (
            "https://applibot.io",
            "http://applibot.io",
            "https://www.applibot.io",
            "http://www.applibot.io",
            "applibot.io",
            "www.applibot.io",
        ):
            base_url = "https://applibot-backend-4psksrpxea-uc.a.run.app"
        elif not base_url.startswith("http://") and not base_url.startswith("https://"):
            base_url = f"https://{base_url}"
        self._client = client or httpx.AsyncClient(
            base_url=base_url,
            timeout=config.timeout_seconds,
            headers={
                "User-Agent": "applibot-agent/0.1.0 (MCP Server)",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        self._cache: Dict[str, tuple[float, Any]] = {}

    def _get_headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {}
        if self.config.api_token:
            headers["Authorization"] = f"Bearer {self.config.api_token}"
            headers["token"] = self.config.api_token
        return headers

    async def close(self):
        """Close the underlying client if owned."""
        if not self._external_client and not self._client.is_closed:
            await self._client.aclose()

    def _get_cached(self, key: str) -> Optional[Any]:
        if key in self._cache:
            ts, data = self._cache[key]
            if time.time() - ts < self.config.cache_ttl_seconds:
                return data
            del self._cache[key]
        return None

    def _set_cached(self, key: str, data: Any):
        self._cache[key] = (time.time(), data)

    def clear_cache(self, prefix: Optional[str] = None):
        """Clear local cached entries."""
        if prefix:
            keys_to_del = [k for k in self._cache if k.startswith(prefix)]
            for k in keys_to_del:
                self._cache.pop(k, None)
        else:
            self._cache.clear()

    def _handle_error(self, exc: Exception, endpoint: str) -> str:
        """Format an exception into a concise, actionable error string."""
        if isinstance(exc, ApplibotAPIError):
            return exc.to_user_message()

        if isinstance(exc, httpx.HTTPStatusError):
            status = exc.response.status_code
            try:
                err_json = exc.response.json()
                detail = err_json.get("detail") or err_json.get("message") or str(err_json)
            except Exception:
                detail = exc.response.text[:300]

            if status == 401:
                return (
                    f"Error: Authentication failed for Applibot API ({endpoint}).\n"
                    f"Details: {detail}\n"
                    f"Action: Please check your APPLIBOT_TOKEN in config.yaml or environment variables."
                )
            elif status == 403:
                return f"Error: Permission denied for {endpoint}. Token does not have required scope.\nDetails: {detail}"
            elif status == 404:
                return f"Error: Resource not found at {endpoint}.\nDetails: {detail}"
            elif status == 422:
                return f"Error: Validation error at {endpoint}. Payload schema mismatch.\nDetails: {detail}"
            elif status == 429:
                return "Error: Applibot API rate limit exceeded. Please wait a moment before retrying."
            elif status >= 500:
                return f"Error: Applibot server error ({status}) on {endpoint}. Details: {detail}"
            return f"Error: HTTP {status} returned by Applibot ({endpoint}): {detail}"

        elif isinstance(exc, httpx.ConnectError):
            return (
                f"Error: Could not connect to Applibot backend at '{self.config.api_url}'.\n"
                f"Action: Verify internet connectivity or update APPLIBOT_URL in config.yaml."
            )
        elif isinstance(exc, httpx.TimeoutException):
            return f"Error: Request to Applibot ({endpoint}) timed out after {self.config.timeout_seconds}s. Please retry."
        return f"Error: Unexpected error during Applibot call ({endpoint}): {type(exc).__name__}: {str(exc)}"

    async def request(
        self,
        method: str,
        endpoint: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Any] = None,
        use_cache: bool = False,
    ) -> Any:
        """Perform an HTTP request with token injection and error handling."""
        cache_key = f"{method}:{endpoint}:{json.dumps(params, sort_keys=True) if params else ''}"
        if use_cache and method.upper() == "GET":
            cached = self._get_cached(cache_key)
            if cached is not None:
                return cached

        # Invalidate cache on mutations
        if method.upper() in ("POST", "PUT", "PATCH", "DELETE"):
            if "resume" in endpoint:
                self.clear_cache(prefix="GET:/resumes")
            elif "memor" in endpoint or "info" in endpoint:
                self.clear_cache(prefix="GET:/memories")

        clean_endpoint = endpoint.lstrip("/")
        headers = self._get_headers()

        for attempt in range(1, self.config.max_retries + 1):
            try:
                response = await self._client.request(
                    method=method,
                    url=f"/{clean_endpoint}",
                    params=params,
                    json=json_body,
                    headers=headers,
                )
                response.raise_for_status()
                
                content_type = response.headers.get("content-type", "")
                if "application/json" in content_type:
                    result = response.json()
                else:
                    result = response.text

                if use_cache and method.upper() == "GET":
                    self._set_cached(cache_key, result)
                return result
            except (httpx.ConnectError, httpx.TimeoutException) as e:
                if attempt == self.config.max_retries:
                    raise e
                await asyncio.sleep(0.5 * attempt)
            except httpx.HTTPStatusError as e:
                # Do not retry 4xx errors
                if e.response.status_code < 500:
                    raise e
                if attempt == self.config.max_retries:
                    raise e
                await asyncio.sleep(0.5 * attempt)
