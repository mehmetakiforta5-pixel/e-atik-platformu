"""Gemini bağlantısı (İSTEĞE BAĞLI). Anahtar yoksa hiçbir çağrı yapılmaz ve sistem kural modunda çalışır."""

import os

GEMINI_MODEL = os.getenv("EWASTE_GEMINI_MODEL", "gemini-2.5-flash")
SENT_DATA_NOTICE = ("Gemini açıkken sorunuz, ilgili belge parçaları ve sistemin özet sayıları Google'a gönderilir. "
                    "Kullanıcı adı, bakiye ve ziyaretçi adları gönderilmez. Kişisel bilgi yazmayın.")


class LLMError(RuntimeError):
    """LLM'e ulaşılamadı veya kullanılamaz bir cevap geldi; çağıran taraf kural moduna döner."""


def gemini_key() -> str:
    return os.getenv("EWASTE_GEMINI_API_KEY", "").strip()


def available() -> bool:
    return bool(gemini_key())


def call(contents: list[dict], system: str | None = None, tools: list[dict] | None = None) -> dict:
    """Tek bir generateContent çağrısı yapar ve modelin 'content' nesnesini döndürür."""
    import httpx

    body: dict = {"contents": contents, "generationConfig": {"temperature": 0.1}}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if tools:
        body["tools"] = [{"functionDeclarations": tools}]
    try:
        r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
                       headers={"x-goog-api-key": gemini_key()}, json=body, timeout=25)
        r.raise_for_status()
        content = r.json()["candidates"][0]["content"]
        if not content.get("parts"):
            raise LLMError("Boş cevap")
        return content
    except LLMError:
        raise
    except Exception as exc:  # ağ hatası, geçersiz anahtar, kota, beklenmeyen biçim
        raise LLMError(type(exc).__name__) from exc


def text_of(content: dict) -> str:
    return "".join(p.get("text", "") for p in content.get("parts", [])).strip()


def ask(prompt: str, system: str | None = None) -> str:
    out = text_of(call([{"role": "user", "parts": [{"text": prompt}]}], system))
    if not out:
        raise LLMError("Boş metin")
    return out
