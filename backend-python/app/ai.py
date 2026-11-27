"""AI зрение: изпраща снимката към конфигуриран доставчик (Anthropic / OpenAI / Gemini) и връща структуриран български резултат.

Без API ключ в .env се вдига AINotConfigured — нищо не се измисля.
"""
import base64
import json
import re
from typing import Literal

import httpx
from pydantic import BaseModel, Field, ValidationError

from .config import get_settings

Category = Literal["furniture", "electronics", "textile", "kitchenware", "toys", "tools", "other"]


class AINotConfigured(Exception):
    pass


class AIFailure(Exception):
    pass


class AIStep(BaseModel):
    text: str
    tool: str | None = None


class AIIdea(BaseModel):
    title: str = Field(max_length=140)
    description: str = ""
    difficulty: Literal["easy", "medium", "hard"] = "easy"
    est_minutes: int | None = Field(default=None, gt=0)
    required_tools: list[str] = Field(default_factory=list)


class AIResult(BaseModel):
    title: str = Field(max_length=120)
    category: Category = "other"
    materials: list[str] = Field(default_factory=list)
    repairability: int = Field(ge=0, le=10)
    safety_flags: list[str] = Field(default_factory=list)
    summary: str = ""
    repair_steps: list[AIStep] = Field(default_factory=list)
    upcycle_ideas: list[AIIdea] = Field(default_factory=list)
    disposal_tip: str = ""


PROMPT = """Ти си Майстор Ежко — AI помощник за повторна употреба на вещи в България. Анализирай снимката на вещта.
Отговори САМО с валиден JSON (без markdown) на БЪЛГАРСКИ, със следната структура:
{
 "title": "кратко име на вещта",
 "category": "furniture|electronics|textile|kitchenware|toys|tools|other",
 "materials": ["материал", ...],
 "repairability": цяло число 0-10,
 "safety_flags": ["предупреждения, напр. оловен лак, ел. опасност, остри ръбове"],
 "summary": "1-2 изречения какво виждаш и дали си струва ремонт",
 "repair_steps": [{"text": "лесна стъпка", "tool": "нужен инструмент или null"}],
 "upcycle_ideas": [{"title": "...", "description": "...", "difficulty": "easy|medium|hard", "est_minutes": число, "required_tools": ["..."]}],
 "disposal_tip": "кратък текстов съвет за предаване/изхвърляне, ако не може да се поправи (без карти и адреси)"
}
Точно 3 идеи за преправяне. Стъпките за ремонт да са реалистични и безопасни; ако има риск (ток, оловен лак), задължително го посочи в safety_flags.
Инструменти на потребителя: {tools}. Предпочитай стъпки и идеи, които са възможни с тях. Град: {city}.
Допълнителен справочник за предаване: {guidance}"""


def _extract_json(text: str) -> dict:
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise AIFailure("AI не върна JSON.")
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError as e:
        raise AIFailure("AI върна невалиден JSON.") from e


def _call(prompt: str, image: bytes, mime: str) -> str:
    s = get_settings()
    b64 = base64.b64encode(image).decode()
    provider = s.ai_provider.lower()
    with httpx.Client(timeout=90) as client:
        if provider == "anthropic":
            r = client.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": s.ai_key, "anthropic-version": "2023-06-01"},
                json={
                    "model": s.ai_model,
                    "max_tokens": 2000,
                    "messages": [{"role": "user", "content": [
                        {"type": "image", "source": {"type": "base64", "media_type": mime, "data": b64}},
                        {"type": "text", "text": prompt},
                    ]}],
                },
            )
            r.raise_for_status()
            return "".join(b.get("text", "") for b in r.json()["content"])
        if provider == "openai":
            r = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {s.ai_key}"},
                json={
                    "model": s.ai_model,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    ]}],
                },
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        if provider == "gemini":
            r = client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{s.ai_model}:generateContent",
                headers={"x-goog-api-key": s.ai_key},
                json={
                    "contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": mime, "data": b64}}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
            )
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    raise AINotConfigured(f"Непознат AI_PROVIDER: {provider}")


def analyze_image(image: bytes, mime: str, tools: list[str], city: str, guidance: str) -> AIResult:
    s = get_settings()
    if not s.ai_key:
        raise AINotConfigured("Няма зададен API ключ за AI зрение в backend-python/.env.")
    prompt = PROMPT.replace("{tools}", ", ".join(tools) or "няма посочени").replace("{city}", city).replace("{guidance}", guidance or "няма")
    try:
        raw = _call(prompt, image, mime)
        result = AIResult.model_validate(_extract_json(raw))
    except (httpx.HTTPError, KeyError, IndexError, ValidationError) as e:
        raise AIFailure("AI услугата не върна валиден отговор.") from e
    result.upcycle_ideas = result.upcycle_ideas[:3]
    return result
