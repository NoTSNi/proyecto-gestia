"""GESTIA Agents - Cliente LLM real con coste mínimo (Fase 2.6).

Capa que conecta los agentes con un LLM real. Soporta:

1. **Gemini (Google AI Studio)** por defecto — usa `GEMINI_API_KEY` del .env.
   Modelo por defecto: `gemini-3.5-flash-lite` (gratis, rápido; los 2.5-flash
   ya no están disponibles para cuentas nuevas). Endpoint nativo de Google.
2. **OpenRouter** como alternativa — usa `OPENROUTER_API_KEY` si se fuerza con
   `GESTIA_LLM_PROVIDER=openrouter` (o si no hay Gemini). Formato OpenAI.

Principios:
- COSTE: modelo barato/free; `GESTIA_LLM_MAX_TOKENS` limita la salida; el
  presupuesto global lo fija AgentBudget en el Chief.
- FALLBACK SEGURO: sin clave, API caída o timeout → None; el agente conserva
  su respuesta de reglas (nunca se rompe).
- DETERMINISMO: el LLM solo REDACTA/EXPLICA; cálculo y lógica fiscal = código.
"""

from __future__ import annotations

import os

_PLACEHOLDER = {"***", "", "your-api-key", "tu-api-key"}


def _clave_real(*nombres: str) -> str:
    for n in nombres:
        v = (os.getenv(n) or "").strip()
        if v and v not in _PLACEHOLDER:
            return v
    return ""


def _modelo_default() -> str:
    m = (os.getenv("GESTIA_LLM_MODEL") or "").strip()
    if m:
        return m
    return "gemini-3.5-flash-lite"


class LlmClient:
    """Cliente LLM: Gemini nativo por defecto, OpenRouter como alternativa."""

    def __init__(self):
        self.gemini_key = _clave_real("GEMINI_API_KEY")
        self.openrouter_key = _clave_real("OPENROUTER_API_KEY")
        self.modelo = _modelo_default()
        self.timeout = float(os.getenv("GESTIA_LLM_TIMEOUT", "30"))
        self.max_tokens = int(os.getenv("GESTIA_LLM_MAX_TOKENS", "600"))
        # Proveedor: Gemini es SIEMPRE el elegido (usa GEMINI_API_KEY, gratis).
        # OpenRouter SOLO si se fuerza explicitamente con GESTIA_LLM_PROVIDER=openrouter
        # (+ OPENROUTER_API_KEY). Nunca por ausencia de Gemini: OpenRouter consume
        # dinero y su uso es decision del operador. Si no hay ni Gemini ni provider
        # forzado, quedamos sin LLM (fallback a reglas), nunca gastos accidentales.
        proveedor_env = (os.getenv("GESTIA_LLM_PROVIDER") or "").strip().lower()
        if proveedor_env == "openrouter" and self.openrouter_key:
            self.provider = "openrouter"
        else:
            self.provider = "gemini" if self.gemini_key else "ninguno"

    @property
    def disponible(self) -> bool:
        if self.provider == "openrouter":
            return bool(self.openrouter_key)
        if self.provider == "gemini":
            return bool(self.gemini_key)
        return False

    async def completar(self, system: str, user: str, max_tokens: int | None = None,
                        temperatura: float = 0.2) -> str | None:
        """Devuelve el texto del LLM o None si no hay clave / falla / timeout."""
        if self.provider == "openrouter":
            return await self._completar_openrouter(system, user, max_tokens, temperatura)
        if self.provider == "gemini":
            return await self._completar_gemini(system, user, max_tokens, temperatura)
        return None

    async def _completar_gemini(self, system: str, user: str,
                                max_tokens: int | None, temperatura: float) -> str | None:
        """Gemini nativo: POST /v1beta/models/{model}:generateContent"""
        import httpx
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{self.modelo}:generateContent")
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"parts": [{"text": user}]}],
            "generationConfig": {
                "maxOutputTokens": max_tokens or self.max_tokens,
                "temperature": temperatura,
            },
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, params={"key": self.gemini_key}, json=body)
                resp.raise_for_status()
                data = resp.json()
                parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                return "".join(p.get("text", "") for p in parts) or None
        except Exception:
            return None

    async def ver_imagen(self, system: str, user: str,
                        imagen_bytes: bytes, mime: str = "image/png",
                        max_tokens: int | None = None) -> str | None:
        """Envía una imagen al LLM (Gemini fue el modelo multimodal 'vision').

        Devuelve la descripción/texto del LLM o None si falla. Solo Gemini:
        si el proveedor es openrouter se devuelve None (OpenRouter necesita
        otro formato para imágenes y su uso es decisión del operador).
        """
        if self.provider != "gemini" or not self.gemini_key:
            return None
        import base64
        import httpx
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{self.modelo}:generateContent")
        body = {
            "contents": [{"parts": [
                {"text": user},
                {"inline_data": {"mime_type": mime,
                                 "data": base64.b64encode(imagen_bytes).decode()}},
            ]}],
            "generationConfig": {"maxOutputTokens": max_tokens or 500,
                                 "temperature": 0.0},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, params={"key": self.gemini_key}, json=body)
                resp.raise_for_status()
                data = resp.json()
                parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                return "".join(p.get("text", "") for p in parts) or None
        except Exception:
            return None

    async def _completar_openrouter(self, system: str, user: str,
                                    max_tokens: int | None, temperatura: float) -> str | None:
        """OpenRouter: POST /api/v1/chat/completions (formato OpenAI)."""
        import httpx
        url = "https://openrouter.ai/api/v1/chat/completions"
        payload = {
            "model": self.modelo,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens or self.max_tokens,
            "temperature": temperatura,
        }
        headers = {
            "Authorization": f"Bearer {self.openrouter_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://gestia.local",
            "X-Title": "GESTIA",
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                return (resp.json().get("choices") or [{}])[0].get("message", {}).get("content")
        except Exception:
            return None


# Instancia global
LLM = LlmClient()
