"""Flux web search and extract for Hermes Agent.

Search calls POST /v1/search with ``text: "auto"``: a page Flux read comes back as the passages
that answer the query, and a page it did not read comes back as excerpts. ``description`` carries
whichever one the result has. Extract calls POST /v1/fetch once per URL and returns markdown.

Requests use ``FLUX_API_KEY`` when it is set. Otherwise they use the browser sign-in declared under
``oauth:`` in plugin.yaml: Hermes signs in, stores and refreshes the token, and this code never sees it.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from agent.web_search_provider import WebSearchProvider, get_provider_env

try:
    # plugin_oauth too: older builds have the request helper but no plugin sign-ins.
    import hermes_cli.plugin_oauth  # noqa: F401
    from hermes_cli.plugin_provider_requests import credentialed_provider_request
except ImportError:  # a Hermes without plugin sign-ins: API key only
    credentialed_provider_request = None

API = "https://fluxsearch.io/api/v1"
KEY_ENV = "FLUX_API_KEY"
CLIENT_ENV = "FLUX_OAUTH_CLIENT_ID"
SIGN_IN_ID = "flux"  # the oauth: entry in plugin.yaml
NOT_CONFIGURED = (
    f"Flux is not set up. Set {KEY_ENV} (https://fluxsearch.io), or set {CLIENT_ENV}=hermes-flux "
    "and run `hermes auth add web-flux:flux`."
)
MAX_RESULTS = 20
PASSAGES = 3
TIMEOUT = 120


def _error(response: httpx.Response) -> str:
    try:
        error = response.json().get("error") or {}
    except ValueError:
        error = {}
    code, message = error.get("code"), error.get("message")
    if code and message:
        return f"Flux {response.status_code} {code}: {message}"
    return f"Flux {response.status_code}: {response.text[:200]}"


def _can_sign_in() -> bool:
    # ponytail: true once the client id is set, signed in or not; a plugin may not read Hermes's auth store.
    return credentialed_provider_request is not None and bool(get_provider_env(CLIENT_ENV))


def _signed_post(url: str, body: dict[str, Any]) -> httpx.Response:
    """POST with the Hermes sign-in. Hermes finds the calling plugin on the stack, so the call has to
    be made from this file, also when it runs in a worker thread."""
    reply = credentialed_provider_request(SIGN_IN_ID, "POST", url, json=body, timeout=TIMEOUT)
    return httpx.Response(reply.status, content=reply.body)


def _description(result: dict[str, Any]) -> str:
    """Passages when Flux read the page, else its excerpts, else the index snippet."""
    passages = (result.get("lineage") or {}).get("results") or []
    text = "\n".join(p.get("enriched_text") or p.get("text") or "" for p in passages[:PASSAGES]).strip()
    text = text or result.get("text") or result.get("snippet") or ""
    published = (result.get("published_at") or "")[:10]
    return f"Published {published}. {text}" if published and text else text


def to_search_result(body: dict[str, Any]) -> dict[str, Any]:
    hits = [
        {
            "title": r.get("title") or "",
            "url": r.get("url") or "",
            "description": _description(r),
            "position": i + 1,
        }
        for i, r in enumerate(body.get("results") or [])
    ]
    return {"success": True, "data": {"web": hits}}


def to_document(url: str, body: dict[str, Any]) -> dict[str, Any]:
    content = body.get("markdown") or ""
    title = body.get("title") or ""
    return {
        "url": url,
        "title": title,
        "content": content,
        "raw_content": content,
        "metadata": {"sourceURL": body.get("url") or url, "title": title, "published_at": body.get("published_at")},
    }


class FluxWebSearchProvider(WebSearchProvider):
    @property
    def name(self) -> str:
        return "flux"

    @property
    def display_name(self) -> str:
        return "Flux"

    def is_available(self) -> bool:
        return bool(get_provider_env(KEY_ENV)) or _can_sign_in()

    def supports_extract(self) -> bool:
        return True

    def get_setup_schema(self) -> dict[str, Any]:
        return {
            "name": "Flux",
            "badge": "",
            "tag": "Passages that answer the query, with names and dates resolved, plus page extraction.",
            "env_vars": [{"key": KEY_ENV, "prompt": "Flux API key", "url": "https://fluxsearch.io"}],
        }

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {get_provider_env(KEY_ENV)}"}

    def search(self, query: str, limit: int = 5) -> dict[str, Any]:
        if not self.is_available():
            return {"success": False, "error": NOT_CONFIGURED}
        body = {"query": query, "max_results": max(1, min(int(limit or 5), MAX_RESULTS)), "text": "auto"}
        try:
            if get_provider_env(KEY_ENV):
                response = httpx.post(f"{API}/search", headers=self._headers(), json=body, timeout=TIMEOUT)
            else:
                response = _signed_post(f"{API}/search", body)
        # RuntimeError covers "not signed in"; its message names the command to run.
        except (httpx.HTTPError, RuntimeError, OSError, ValueError) as exc:
            return {"success": False, "error": f"Flux search failed: {exc}"}
        if response.status_code != 200:
            return {"success": False, "error": _error(response)}
        return to_search_result(response.json())

    async def extract(self, urls: list[str], **kwargs: Any) -> list[dict[str, Any]]:
        if not self.is_available():
            return [{"url": u, "title": "", "content": "", "error": NOT_CONFIGURED} for u in urls]
        if not get_provider_env(KEY_ENV):
            return list(await asyncio.gather(*(self._fetch(None, url) for url in urls)))
        async with httpx.AsyncClient(headers=self._headers(), timeout=TIMEOUT) as client:
            return list(await asyncio.gather(*(self._fetch(client, url) for url in urls)))

    async def _fetch(self, client: httpx.AsyncClient | None, url: str) -> dict[str, Any]:
        try:
            if client:
                response = await client.post(f"{API}/fetch", json={"url": url})
            else:
                response = await asyncio.to_thread(_signed_post, f"{API}/fetch", {"url": url})
        except (httpx.HTTPError, RuntimeError, OSError, ValueError) as exc:
            return {"url": url, "title": "", "content": "", "error": f"Flux fetch failed: {exc}"}
        if response.status_code != 200:
            return {"url": url, "title": "", "content": "", "error": _error(response)}
        return to_document(url, response.json())
