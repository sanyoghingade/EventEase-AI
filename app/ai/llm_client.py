import logging
from dataclasses import dataclass
import requests
from flask import current_app

logger = logging.getLogger(__name__)


@dataclass
class LLMResult:
    text: str
    provider_used: str
    is_demo_mode: bool
    notice: str = ""


def get_llm_status() -> dict:
    """Inspect active LLM configuration without exposing secret keys."""
    provider = (current_app.config.get("LLM_PROVIDER") or "demo").lower()
    if provider == "gemini" and current_app.config.get("GEMINI_API_KEY"):
        return {"provider": "gemini", "model": current_app.config.get("LLM_MODEL"), "is_demo_mode": False}
    if provider == "groq" and current_app.config.get("GROQ_API_KEY"):
        return {"provider": "groq", "model": current_app.config.get("LLM_MODEL"), "is_demo_mode": False}
    if provider == "openai" and current_app.config.get("OPENAI_API_KEY"):
        return {"provider": "openai", "model": current_app.config.get("LLM_MODEL"), "is_demo_mode": False}
    if provider == "ollama":
        return {"provider": "ollama", "model": current_app.config.get("OLLAMA_MODEL"), "is_demo_mode": False}
    return {"provider": "demo", "model": "rule-based-local-demo", "is_demo_mode": True}


def generate_llm_response(system_prompt: str, user_prompt: str, fallback_text: str) -> LLMResult:
    """
    Call the configured LLM provider when credentials are available.
    Falls back transparently to Demo Mode when no API key is configured
    or if an external provider request fails, without ever faking a live call.
    """
    status = get_llm_status()
    provider = status["provider"]

    if status["is_demo_mode"]:
        return LLMResult(
            text=fallback_text,
            provider_used="demo",
            is_demo_mode=True,
            notice="Demo Mode active: no live LLM API key configured in .env.",
        )

    try:
        if provider == "gemini":
            api_key = current_app.config["GEMINI_API_KEY"]
            model = current_app.config.get("LLM_MODEL") or "gemini-2.5-flash"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {"temperature": 0.4},
            }
            resp = requests.post(url, json=payload, timeout=20)
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            return LLMResult(text=text, provider_used=f"gemini:{model}", is_demo_mode=False)

        if provider in {"groq", "openai"}:
            if provider == "groq":
                api_key = current_app.config["GROQ_API_KEY"]
                base_url = "https://api.groq.com/openai/v1"
                model = current_app.config.get("LLM_MODEL") or "llama-3.1-8b-instant"
            else:
                api_key = current_app.config["OPENAI_API_KEY"]
                base_url = current_app.config.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
                model = current_app.config.get("LLM_MODEL") or "gpt-4o-mini"

            resp = requests.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.4,
                },
                timeout=20,
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"].strip()
            return LLMResult(text=text, provider_used=f"{provider}:{model}", is_demo_mode=False)

        if provider == "ollama":
            base_url = current_app.config.get("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
            model = current_app.config.get("OLLAMA_MODEL", "llama3.2")
            resp = requests.post(
                f"{base_url}/api/chat",
                json={
                    "model": model,
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=25,
            )
            resp.raise_for_status()
            text = resp.json()["message"]["content"].strip()
            return LLMResult(text=text, provider_used=f"ollama:{model}", is_demo_mode=False)

    except Exception as exc:
        logger.warning("LLM provider '%s' request failed: %s", provider, exc)
        return LLMResult(
            text=fallback_text,
            provider_used="demo-fallback",
            is_demo_mode=True,
            notice=f"Live provider '{provider}' unreachable or returned an error ({type(exc).__name__}); showing local Demo Mode fallback.",
        )

    return LLMResult(
        text=fallback_text,
        provider_used="demo",
        is_demo_mode=True,
        notice="Demo Mode active.",
    )
