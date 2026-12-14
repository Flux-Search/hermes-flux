import asyncio
import json
from pathlib import Path

import httpx
import pytest

import provider
from provider import FluxWebSearchProvider, to_document, to_search_result

HERE = Path(__file__).parent


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setenv("FLUX_API_KEY", "test-key")


def test_read_pages_become_passages():
    body = load("search.json")
    hits = to_search_result(body)["data"]["web"]
    assert [h["position"] for h in hits] == [1, 2, 3]
    first = body["results"][0]
    assert hits[0]["url"] == first["url"]
    assert first["lineage"]["results"][0]["enriched_text"] in hits[0]["description"]


def test_unread_page_falls_back_to_text_then_snippet():
    result = {"url": "u", "title": "t", "snippet": "s", "text": "excerpt", "lineage": None, "published_at": None}
    assert to_search_result({"results": [result]})["data"]["web"][0]["description"] == "excerpt"
    result["text"] = None
    assert to_search_result({"results": [result]})["data"]["web"][0]["description"] == "s"


def test_published_date_leads_the_description():
    result = {"url": "u", "title": "t", "snippet": "s", "text": "x", "lineage": None, "published_at": "2026-10-13T00:00:00Z"}
    assert to_search_result({"results": [result]})["data"]["web"][0]["description"] == "Published 2026-10-13. x"


def test_request_asks_for_auto_text_and_clamps_the_limit(monkeypatch):
    sent = {}

    def fake_post(url, headers, json, timeout):
        sent.update(json)
        return httpx.Response(200, json=load("search.json"), request=httpx.Request("POST", url))

    monkeypatch.setattr(provider.httpx, "post", fake_post)
    FluxWebSearchProvider().search("fusion", limit=50)
    assert sent == {"query": "fusion", "max_results": 20, "text": "auto"}


def test_api_error_is_returned_not_raised(monkeypatch):
    def fake_post(url, headers, json, timeout):
        return httpx.Response(401, json=load("error-401.json"), request=httpx.Request("POST", url))

    monkeypatch.setattr(provider.httpx, "post", fake_post)
    out = FluxWebSearchProvider().search("fusion")
    assert out == {"success": False, "error": "Flux 401 unauthorized: Missing or invalid API key."}


def test_missing_key(monkeypatch):
    monkeypatch.delenv("FLUX_API_KEY")
    assert not FluxWebSearchProvider().is_available()
    assert FluxWebSearchProvider().search("fusion")["success"] is False


def test_extract_keeps_good_pages_when_one_fails(monkeypatch):
    def handler(request):
        url = json.loads(request.content)["url"]
        if url == "https://bad.example":
            return httpx.Response(502, json={"error": {"code": "fetch_failed", "message": "The page could not be read."}})
        return httpx.Response(200, json=load("fetch.json"))

    real = httpx.AsyncClient
    monkeypatch.setattr(provider.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    good = load("fetch.json")["url"]
    docs = asyncio.run(FluxWebSearchProvider().extract([good, "https://bad.example"]))
    assert docs[0] == to_document(good, load("fetch.json"))
    assert docs[1]["error"] == "Flux 502 fetch_failed: The page could not be read."
