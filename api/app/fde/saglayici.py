"""Değiştirilebilir model sağlayıcısı: OpenAI, Anthropic, Ollama, mevcut LiteLLM gateway ya da hiçbiri.

Müşteri hangi modele izin veriyorsa o kullanılır; kod değişmez, yalnızca .env değişir:

  LLM_SAGLAYICI = otomatik | openai | anthropic | gemini | ollama | gateway | cevrimdisi
  LLM_MODEL     = (isteğe bağlı) sağlayıcının model adı

  otomatik   : OPENAI_API_KEY varsa openai, yoksa ANTHROPIC_API_KEY varsa anthropic, yoksa GEMINI_API_KEY
               varsa gemini, yoksa cevrimdisi
  gemini     : Google Gemini API'nin OpenAI uyumlu uç noktası (GEMINI_API_KEY)
  ollama     : veri şirket dışına çıkmasın diyen müşteri için (OLLAMA_API_BASE)
  gateway    : bu repodaki LiteLLM gateway (LLM_BASE_URL + LITELLM_MASTER_KEY), fallback zinciriyle
  cevrimdisi : model yok; cevap, en ilgili parçadan cümle seçilerek (alıntıyla) verilir

Model adları sık değişir: varsayılanlar çalışmazsa LLM_MODEL ile sağlayıcının güncel adını ver.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import httpx

VARSAYILAN_MODELLER = {
    "openai": "gpt-4.1-mini",
    "anthropic": "claude-haiku-5-5",
    "gemini": "gemini-3.8-flash",
    "ollama": "qwen2.5:7b",
    "gateway": "gemini",
}
ZAMAN_ASIMI = 30.0
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
TEKRAR = 5  # hız sınırında (429) ve geçici hatalarda, artan beklemeyle


class SaglayiciHatasi(RuntimeError):
    pass


@dataclass
class OpenAIUyumlu:
    """OpenAI, Gemini, Ollama (/v1) ve LiteLLM gateway aynı API'yi konuşur."""

    ad: str
    model: str
    base_url: str | None
    api_key: str
    ekstra: dict | None = None  # sağlayıcıya özel alanlar (Gemini: düşünme düzeyi)

    def tamamla(self, sistem: str, kullanici: str) -> str:
        from openai import OpenAI, OpenAIError

        try:
            istemci = OpenAI(base_url=self.base_url, api_key=self.api_key, timeout=ZAMAN_ASIMI,
                             max_retries=TEKRAR)
            yanit = istemci.chat.completions.create(
                model=self.model, temperature=0,
                messages=[{"role": "system", "content": sistem}, {"role": "user", "content": kullanici}],
                **(self.ekstra or {}),
            )
        except OpenAIError as e:
            raise SaglayiciHatasi(f"{self.ad}: {e}") from e
        return yanit.choices[0].message.content or ""


@dataclass
class Anthropic:
    """Anthropic Messages API; ek paket gerektirmesin diye httpx ile."""

    model: str
    api_key: str
    ad: str = "anthropic"
    url: str = "https://api.anthropic.com/v1/messages"

    def tamamla(self, sistem: str, kullanici: str) -> str:
        try:
            yanit = httpx.post(
                self.url, timeout=ZAMAN_ASIMI,
                headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
                json={"model": self.model, "max_tokens": 600, "temperature": 0, "system": sistem,
                      "messages": [{"role": "user", "content": kullanici}]},
            )
            yanit.raise_for_status()
        except httpx.HTTPError as e:
            raise SaglayiciHatasi(f"anthropic: {e}") from e
        return "".join(b.get("text", "") for b in yanit.json().get("content", []))


def sec(ad: str | None = None):
    """Sağlayıcıyı döner; cevrimdisi için None."""
    ad = (ad or os.getenv("LLM_SAGLAYICI") or "otomatik").lower()
    if ad == "otomatik":
        ad = ("openai" if os.getenv("OPENAI_API_KEY")
              else "anthropic" if os.getenv("ANTHROPIC_API_KEY")
              else "gemini" if os.getenv("GEMINI_API_KEY") else "cevrimdisi")
    if ad == "cevrimdisi":
        return None
    if ad not in VARSAYILAN_MODELLER:
        raise ValueError(f"Bilinmeyen sağlayıcı: {ad}")
    model = os.getenv("LLM_MODEL") or VARSAYILAN_MODELLER[ad]
    if ad == "anthropic":
        return Anthropic(model, _anahtar("ANTHROPIC_API_KEY"))
    if ad == "openai":
        return OpenAIUyumlu(ad, model, None, _anahtar("OPENAI_API_KEY"))
    if ad == "gemini":
        # Gemini 3 modellerinde düşünme kapatılamıyor; "low" kısa cevaplar için yeterli ve hızlı
        return OpenAIUyumlu(ad, model, GEMINI_URL, _anahtar("GEMINI_API_KEY"),
                            {"reasoning_effort": os.getenv("GEMINI_DUSUNME", "low")})
    if ad == "ollama":
        taban = os.getenv("OLLAMA_API_BASE", "http://localhost:11434").rstrip("/")
        return OpenAIUyumlu(ad, model, f"{taban}/v1", "ollama")
    return OpenAIUyumlu(ad, os.getenv("LLM_MODEL") or os.getenv("AGENT_MODEL") or model,
                        os.getenv("LLM_BASE_URL", "http://localhost:4000"),
                        os.getenv("LITELLM_MASTER_KEY", "sk-degistir-beni"))


def _anahtar(degisken: str) -> str:
    deger = os.getenv(degisken)
    if not deger:
        raise ValueError(f"{degisken} tanımlı değil (.env dosyasına ekle)")
    return deger
