#!/usr/bin/env python3
"""Simple script to verify that LLM API keys (Google Gemini, Groq, OpenAI) are present
in the environment and can be used to make a basic request.

Run with:
    python scripts/test_api_keys.py
"""
import os
import sys
import json
from typing import Tuple

try:
    from dotenv import load_dotenv
    # Load .env located in the project root (same directory as this script's parent)
    env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env"))
    load_dotenv(dotenv_path=env_path)
except ImportError:
    # If dotenv is missing, warn but continue – keys may already be in the environment.
    print("[INFO] python-dotenv not installed; ensure environment variables are set manually.")

# Import requests library
try:
    import requests
except ImportError:
    print("[INFO] 'requests' library not found. Install it with 'pip install requests' and retry.")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def _print_header(title: str) -> None:
    sep = "=" * 70
    print(f"\n{sep}\n{title}\n{sep}\n")

def _env_key(name: str) -> str:
    """Return the env var value or an empty string if missing."""
    return os.getenv(name, "").strip()

# ---------------------------------------------------------------------------
# Provider specific test functions
# ---------------------------------------------------------------------------

def test_thinklabs(key: str) -> Tuple[bool, str]:
    """Test Thinklabs Gateway LLM API key with chat completion request."""
    if not key:
        return False, "Thinklabs API key not set"
    base_url = os.getenv("THINKLABS_API_BASE_URL", "https://llm-gateway-ih2.thinklabs.com.vn/v1").rstrip("/")
    model_name = os.getenv("THINKLABS_MODEL_NAME", "gemma-4-26b-a4b-it-4bit-MLX-VLM")
    url = f"{base_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": "Xin chào, trả về OK"}]
    }
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=15)
        if r.status_code == 200:
            return True, f"Success (200) [{model_name}]"
        else:
            return False, f"HTTP {r.status_code}: {r.text[:200]}"
    except Exception as e:
        return False, f"Exception: {e}"


def test_openrouter(key: str) -> Tuple[bool, str]:
    """Test OpenRouter key with a minimal chat completion."""
    if not key:
        return False, "OpenRouter API key not set"
    model = os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash")
    try:
        r = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={"model": model, "messages": [{"role": "user", "content": "Trả về OK"}], "max_tokens": 16},
            timeout=20,
        )
        if r.status_code == 200:
            return True, f"Success (200) [{model}]"
        return False, f"HTTP {r.status_code}: {r.text[:200]}"
    except Exception as e:
        return False, f"Exception: {e}"


def test_google_gemini(key: str) -> Tuple[bool, str]:
    """Send a minimal prompt to Gemini to see if the key works.
    Returns (success, message)."""
    if not key:
        return False, "Google API key not set"
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    payload = {"contents": [{"role": "user", "parts": [{"text": "Hello"}]}]}
    try:
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code == 200:
            return True, "Success (200)"
        else:
            return False, f"HTTP {r.status_code}: {r.text[:200]}"
    except Exception as e:
        return False, f"Exception: {e}"


def test_groq(key: str) -> Tuple[bool, str]:
    """Query Groq's models endpoint to verify the key."""
    if not key:
        return False, "Groq API key not set"
    url = "https://api.groq.com/openai/v1/models"
    headers = {"Authorization": f"Bearer {key}"}
    try:
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code == 200:
            return True, "Success (200)"
        else:
            return False, f"HTTP {r.status_code}: {r.text[:200]}"
    except Exception as e:
        return False, f"Exception: {e}"


def test_openai(key: str) -> Tuple[bool, str]:
    """Query OpenAI's models endpoint to verify the key."""
    if not key:
        return False, "OpenAI API key not set"
    url = "https://api.openai.com/v1/models"
    headers = {"Authorization": f"Bearer {key}"}
    try:
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code == 200:
            return True, "Success (200)"
        else:
            return False, f"HTTP {r.status_code}: {r.text[:200]}"
    except Exception as e:
        return False, f"Exception: {e}"

# ---------------------------------------------------------------------------
# Main driver
# ---------------------------------------------------------------------------
def main() -> None:
    _print_header("LLM API Keys Validation (thứ tự ưu tiên: OpenRouter > Gemini > Thinklabs > Groq > OpenAI)")
    openrouter_key = _env_key("OPENROUTER_API_KEY") or _env_key("OPEN_ROUTER")
    thinklabs_key = _env_key("THINKLABS_API_KEY")
    google_key    = _env_key("GOOGLE_API_KEY") or _env_key("GEMINI_API_KEY")
    groq_key      = _env_key("GROQ_API_KEY")
    openai_key    = _env_key("OPENAI_API_KEY")

    _print_header("1. OpenRouter (Top 1 Priority)")
    ok, msg = test_openrouter(openrouter_key)
    print(f"Result: {'[OK]' if ok else '[FAIL]'}  {msg}\n")

    # Google Gemini
    _print_header("2. Google Gemini")
    ok, msg = test_google_gemini(google_key)
    print(f"Result: {'[OK]' if ok else '[FAIL]'}  {msg}\n")

    _print_header("3. Thinklabs Gemma")
    ok, msg = test_thinklabs(thinklabs_key)
    print(f"Result: {'[OK]' if ok else '[FAIL]'}  {msg}\n")

    # Groq
    _print_header("4. Groq (qwen3.6-27b)")
    ok, msg = test_groq(groq_key)
    print(f"Result: {'[OK]' if ok else '[FAIL]'}  {msg}\n")

    # OpenAI
    _print_header("5. OpenAI (gpt-4o-mini)")
    ok, msg = test_openai(openai_key)
    print(f"Result: {'[OK]' if ok else '[FAIL]'}  {msg}\n")

    try:
        sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
        from src.services.pain_record_llm import PainRecordLLMService
        prov, _ = PainRecordLLMService().get_available_provider()
        print(f"Provider sẽ được hệ thống chọn đầu tiên: {prov}")
    except Exception as e:
        print(f"[INFO] Không xác định được provider ưu tiên: {e}")

    print("\nDone. Review the above results to see which keys are valid.")

if __name__ == "__main__":
    main()
