"""Flux web search and extract for Hermes Agent.

Search calls POST /v1/search with ``text: "auto"``: a page Flux read comes back as the passages
that answer the query, and a page it did not read comes back as excerpts. ``description`` carries
whichever one the result has. Extract calls POST /v1/fetch once per URL and returns markdown.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from agent.web_search_provider import WebSearchProvider, get_provider_env

API = "https://fluxsearch.io/api/v1"
KEY_ENV = "FLUX_API_KEY"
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
        return bool(get_provider_env(KEY_ENV))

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
        if not get_provider_env(KEY_ENV):
            return {"success": False, "error": f"{KEY_ENV} is not set. Get a key at https://fluxsearch.io"}
        try:
            response = httpx.post(
                f"{API}/search",
                headers=self._headers(),
                json={"query": query, "max_results": max(1, min(int(limit or 5), MAX_RESULTS)), "text": "auto"},
                timeout=TIMEOUT,
            )
        except httpx.HTTPError as exc:
            return {"success": False, "error": f"Flux search failed: {exc}"}
        if response.status_code != 200:
            return {"success": False, "error": _error(response)}
        return to_search_result(response.json())

    async def extract(self, urls: list[str], **kwargs: Any) -> list[dict[str, Any]]:
        if not get_provider_env(KEY_ENV):
            return [{"url": u, "title": "", "content": "", "error": f"{KEY_ENV} is not set"} for u in urls]
        async with httpx.AsyncClient(headers=self._headers(), timeout=TIMEOUT) as client:
            return list(await asyncio.gather(*(self._fetch(client, url) for url in urls)))

    async def _fetch(self, client: httpx.AsyncClient, url: str) -> dict[str, Any]:
        try:
            response = await client.post(f"{API}/fetch", json={"url": url})
        except httpx.HTTPError as exc:
            return {"url": url, "title": "", "content": "", "error": f"Flux fetch failed: {exc}"}
        if response.status_code != 200:
            return {"url": url, "title": "", "content": "", "error": _error(response)}
        return to_document(url, response.json())
