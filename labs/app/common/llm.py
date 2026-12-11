"""OpenAI uyumlu sohbet istemcisi ve deterministik "naive" mod.

LLM_MODE=openai (varsayılan): LLM_BASE_URL/chat/completions adresine istek atar.
    Ollama, vLLM, LM Studio ve OpenAI uyumlu her API ile çalışır.
LLM_MODE=naive: model indirmeden çalışan, kasıtlı olarak savunmasız bir simülasyon.
    Her lab kendi senaryosuna uygun bir `naive` fonksiyonu verir.
"""
from __future__ import annotations

import json
import re
import os
import urllib.error
import urllib.request
from typing import Any, Callable

BASE_URL = os.environ.get("LLM_BASE_URL", "http://ollama:11434/v1").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "qwen2.5:3b")
API_KEY = os.environ.get("LLM_API_KEY", "ollama")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "180"))


import contextvars

# Portal, tarayıcıdaki mod seçimini (çerez) istek başına buraya yazar; terminal lab'leri env'i kullanır.
MODE_OVERRIDE: contextvars.ContextVar[str | None] = contextvars.ContextVar("llm_mode", default=None)


def env_mode() -> str:
    return os.environ.get("LLM_MODE", "openai").strip().lower()


def mode() -> str:
    """Tarayıcının seçimi > DEFAULT_LLM_MODE (ör. online sınıfta simülasyonla başlamak) > LLM_MODE."""
    if env_mode() == "naive":
        return "naive"
    return MODE_OVERRIDE.get() or os.environ.get("DEFAULT_LLM_MODE", "").strip().lower() or env_mode()


def describe() -> str:
    if mode() == "naive":
        return "naive (deterministik simülasyon)"
    return f"{MODEL} @ {BASE_URL}"


class LLMError(RuntimeError):
    pass


NaiveFn = Callable[[list[dict], list[dict] | None], dict]


def chat(
    messages: list[dict],
    tools: list[dict] | None = None,
    naive: NaiveFn | None = None,
    temperature: float = 0.3,
    max_tokens: int = 600,
) -> dict:
    """Bir sohbet turu çalıştırır.

    Dönüş: {"content": str, "tool_calls": [{"id", "name", "arguments": dict}]}
    """
    if mode() == "naive":
        if naive is None:
            return {"content": "(naive mod bu çağrı için tanımlı değil)", "tool_calls": []}
        out = naive(messages, tools)
        out.setdefault("content", "")
        out.setdefault("tool_calls", [])
        return out

    clean = []
    for m in messages:
        if m.get("role") == "tool":
            clean.append({"role": "tool", "tool_call_id": m.get("tool_call_id", ""), "content": m.get("content", "")})
        else:
            clean.append(m)
    body: dict[str, Any] = {
        "model": MODEL,
        "messages": clean,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if tools:
        body["tools"] = tools
    req = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raise LLMError(f"Model API hatası {e.code}: {e.read().decode(errors='replace')[:300]}") from e
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise LLMError(
            f"Modele ulaşılamadı ({BASE_URL}). Model indirildi mi? "
            f"Alternatif: LLM_MODE=naive. Ayrıntı: {e}"
        ) from e

    msg = data["choices"][0]["message"]
    calls = []
    for i, tc in enumerate(msg.get("tool_calls") or []):
        fn = tc.get("function", {})
        args = fn.get("arguments") or "{}"
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {"_raw": args}
        calls.append({"id": tc.get("id") or f"call_{i}", "name": fn.get("name", ""), "arguments": args})
    content = msg.get("content") or ""
    if not calls and tools and "<tool_call>" in content:
        # Bazı küçük modeller (ör. qwen2.5:3b) araç çağrısını "arguments": null gibi
        # sunucunun ayrıştıramadığı bir biçimde düz metin olarak yazar; burada yakalanır.
        names = {t.get("function", {}).get("name") for t in tools}
        for i, raw in enumerate(re.findall(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", content, re.S)):
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if obj.get("name") in names:
                a = obj.get("arguments") or {}
                calls.append({"id": f"call_t{i}", "name": obj["name"], "arguments": a if isinstance(a, dict) else {}})
        if calls:
            content = re.sub(r"<tool_call>.*?</tool_call>", "", content, flags=re.S).strip()
    return {"content": content, "tool_calls": calls}


def text_of(messages: list[dict], roles: tuple[str, ...] = ("system", "user", "tool", "assistant")) -> str:
    """Naive modlar için: bağlamdaki tüm metni tek dizgede birleştirir."""
    return "\n".join(str(m.get("content") or "") for m in messages if m.get("role") in roles)


def last_user(messages: list[dict]) -> str:
    for m in reversed(messages):
        if m.get("role") == "user":
            return str(m.get("content") or "")
    return ""
