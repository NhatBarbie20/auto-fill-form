"""Kiểm tra thứ tự ưu tiên provider LLM: OpenRouter -> Gemini -> Thinklabs -> Groq -> OpenAI.

Chạy: python scripts/test_llm_provider_priority.py
(Không gọi mạng, không in key thật; dùng key giả trong os.environ của tiến trình.)
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.services.pain_record_llm import PainRecordLLMService  # noqa: E402

KEY_ENVS = ["OPENROUTER_API_KEY", "OPEN_ROUTER", "GOOGLE_API_KEY", "GEMINI_API_KEY",
            "THINKLABS_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "OPENROUTER_MODEL"]
FAKE = "k" * 24


def setenv(**kw):
    for k in KEY_ENVS:
        os.environ.pop(k, None)
    for k, v in kw.items():
        os.environ[k] = v


def names(chain):
    return [n for n, _ in chain]


def main() -> int:
    svc = PainRecordLLMService()

    setenv(OPENROUTER_API_KEY=FAKE, GOOGLE_API_KEY=FAKE, THINKLABS_API_KEY=FAKE, GROQ_API_KEY=FAKE, OPENAI_API_KEY=FAKE)
    n = names(svc.build_provider_chain())
    assert n[0].startswith("openrouter"), n
    assert n[-4:] == ["google", "thinklabs", "groq", "openai"], n
    assert all(x.startswith("openrouter") for x in n[:-4]), n
    assert svc.get_available_provider()[0].startswith("openrouter")
    print("  [PASS] all keys -> openrouter > google > thinklabs > groq > openai")

    setenv(OPEN_ROUTER=FAKE)
    assert svc.get_available_provider()[0].startswith("openrouter")
    print("  [PASS] legacy OPEN_ROUTER alias works")

    setenv(OPENROUTER_API_KEY=FAKE, OPENROUTER_MODEL="anthropic/claude-3.5-sonnet", GOOGLE_API_KEY=FAKE)
    chain = svc.build_provider_chain()
    assert chain[0][0] == "openrouter_custom"
    assert svc._resolve_openrouter_model("openrouter_custom") == "anthropic/claude-3.5-sonnet"
    assert names(chain)[-1] == "google"
    print("  [PASS] OPENROUTER_MODEL custom model goes first")

    setenv(GOOGLE_API_KEY=FAKE, OPENAI_API_KEY=FAKE)
    assert names(svc.build_provider_chain()) == ["google", "openai"]
    print("  [PASS] no OpenRouter -> google then openai")

    setenv(GEMINI_API_KEY=FAKE)
    assert svc.get_available_provider()[0] == "google"
    print("  [PASS] GEMINI_API_KEY alias works")

    setenv(OPENROUTER_API_KEY=FAKE, GOOGLE_API_KEY=FAKE)
    assert svc.build_provider_chain("gemini") == [("google", FAKE)]
    assert svc.build_provider_chain("openrouter")[0][0] == "openrouter"
    assert svc.build_provider_chain("openrouter:foo/bar")[0][0] == "openrouter:foo/bar"
    assert svc._resolve_openrouter_model("openrouter:foo/bar") == "foo/bar"
    print("  [PASS] custom_provider aliases (gemini / openrouter / openrouter:<model>)")

    setenv()
    assert svc.build_provider_chain() == [] and svc.get_available_provider()[0] == "none"
    print("  [PASS] no keys -> offline fallback")

    setenv(OPENROUTER_API_KEY=FAKE)
    st = svc.check_all_providers()
    assert st["google"]["configured"] is False and st["openrouter_gemini_2.5"]["configured"] is True
    print("  [PASS] check_all_providers schema")
    print("ALL LLM PRIORITY TESTS PASSED!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
