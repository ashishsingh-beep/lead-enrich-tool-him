"""Anthropic Claude API client."""
import requests
import json


def claude_call(api_key, system, user_msg, use_search=False, max_tokens=16000):
    body = {
        "model": "claude-sonnet-4-6",
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user_msg}],
    }
    if use_search:
        body["tools"] = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 10}]

    r = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
        json=body,
        timeout=300,
    )
    return r.status_code, r.json()


def extract_json(resp):
    txt = ""
    for b in (resp.get("content") or []):
        if b.get("type") == "text" and b.get("text"):
            txt += b["text"]
    if not txt:
        return None
    txt = txt.replace("```json", "").replace("```", "").strip()
    s, e = txt.find("{"), txt.rfind("}")
    if s >= 0 and e > s:
        txt = txt[s:e+1]
    try:
        return json.loads(txt)
    except Exception:
        return None
