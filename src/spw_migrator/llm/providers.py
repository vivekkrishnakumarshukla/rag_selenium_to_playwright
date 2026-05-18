from __future__ import annotations

import logging
from dataclasses import dataclass

from rich.console import Console

from ..config import Settings

log = logging.getLogger("spw.llm")
console = Console()


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    used_llm: bool


class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.provider = settings.llm_provider
        self.model = "offline"
        self.client = None
        if self.provider == "deepseek" and settings.deepseek_api_key:
            from openai import OpenAI
            self.client = OpenAI(api_key=settings.deepseek_api_key, base_url=settings.deepseek_base_url)
            self.model = settings.deepseek_model
        elif self.provider == "openai" and settings.openai_api_key:
            from openai import OpenAI
            self.client = OpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)
            self.model = settings.openai_model
        else:
            self.provider = "offline"
            self.model = "deterministic-fallback"

    def generate(self, system: str, user: str) -> LLMResult:
        if self.provider == "offline" or self.client is None:
            return LLMResult(text="", provider="offline", model=self.model, used_llm=False)

        kwargs = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": self.settings.llm_temperature,
            "stream": self.settings.stream_llm,
        }
        if self.provider == "deepseek":
            kwargs["reasoning_effort"] = self.settings.deepseek_reasoning_effort
            kwargs["extra_body"] = {"thinking": {"type": "enabled"}}

        try:
            if self.settings.stream_llm:
                chunks = []
                with console.status(f"LLM converting with {self.provider}:{self.model}...", spinner="dots"):
                    stream = self.client.chat.completions.create(**kwargs)
                    for event in stream:
                        delta = event.choices[0].delta.content if event.choices and event.choices[0].delta else None
                        if delta:
                            chunks.append(delta)
                            if len("".join(chunks)) % 2000 < len(delta):
                                console.print("[dim]...receiving migration tokens[/dim]")
                return LLMResult(text="".join(chunks), provider=self.provider, model=self.model, used_llm=True)
            response = self.client.chat.completions.create(**kwargs)
            return LLMResult(text=response.choices[0].message.content or "", provider=self.provider, model=self.model, used_llm=True)
        except Exception as exc:
            log.exception("LLM call failed. Falling back to deterministic skeleton. Error: %s", exc)
            return LLMResult(text="", provider=self.provider, model=self.model, used_llm=False)
