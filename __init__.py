"""Flux web search and extract provider for Hermes Agent."""

from __future__ import annotations

try:
    from .provider import FluxWebSearchProvider
except ImportError:  # imported as a top-level module, as pytest does with this repo root
    from provider import FluxWebSearchProvider


def register(ctx) -> None:
    ctx.register_web_search_provider(FluxWebSearchProvider())
