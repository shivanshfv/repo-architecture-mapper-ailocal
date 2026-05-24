"""Architecture overview via the Anthropic API.

The user supplies their own API key in the sidebar; it's only used to make
the request and is never stored. If no key is provided, the app falls back
to showing the structured-facts context instead.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

_API_URL = "https://api.anthropic.com/v1/messages"

_PROMPT = (
    "You are reviewing a code repository to produce an architecture overview "
    "for an engineer who has never seen the codebase.\n\n"
    "Using only the facts below, write a concise overview in markdown with "
    "these sections:\n"
    "1. **What it is** - one short paragraph in plain language.\n"
    "2. **Primary languages and frameworks** - bullet list, inferred from manifests.\n"
    "3. **Major components** - 3 to 7 bullets describing top-level modules or directories.\n"
    "4. **Notable patterns** - anything that stands out (monorepo, framework conventions, etc).\n"
    "5. **Open questions** - what would still need to be confirmed by reading the code.\n\n"
    "Be tight. Don't invent details that aren't supported by the facts.\n\n"
    "---- FACTS ----\n"
)


def architecture_overview(
    context: str,
    *,
    api_key: str,
    model: str = "claude-sonnet-4-6",
    max_tokens: int = 1500,
    timeout: int = 60,
) -> str:
    body = json.dumps(
        {
            "model": model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": _PROMPT + context}],
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        _API_URL,
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        err_body = e.read().decode(errors="ignore")
        raise RuntimeError(f"Anthropic API {e.code}: {err_body[:300]}") from None
    return "".join(b["text"] for b in data.get("content", []) if b.get("type") == "text")
