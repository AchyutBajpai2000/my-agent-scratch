"""LLM abstraction. Defaults to a deterministic offline mock so the whole framework
runs with zero API keys / network calls -- this project is about the orchestration
mechanics (memory + parallelism), not model quality. Swap in AnthropicLLM if you
have ANTHROPIC_API_KEY set and want real generations."""
import os
import re
from typing import Dict, List


class BaseLLM:
    def complete(self, system: str, messages: List[Dict[str, str]]) -> str:
        raise NotImplementedError


class MockLLM(BaseLLM):
    """Deterministic, keyword-driven -- just enough to exercise the control flow:
    recognizing a name, a preference, a recall request, or a fan-out research request."""

    def complete(self, system: str, messages: List[Dict[str, str]]) -> str:
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        text = last_user.lower()

        name_match = re.search(r"my name is (\w+)", text)
        if name_match:
            return f"Nice to meet you, {name_match.group(1).title()}! I'll remember that."

        like_match = re.search(r"i (?:like|love|prefer) ([\w\s]+)", text)
        if like_match:
            return f"Got it, I'll remember you like {like_match.group(1).strip()}."

        if "research" in text and (" and " in text or "," in text):
            return "__FANOUT__"

        if "who am i" in text or "what do you know about me" in text or "remember" in text:
            return "__RECALL__"

        return f"(mock) You said: {last_user}"


class AnthropicLLM(BaseLLM):
    def __init__(self, model: str = "claude-sonnet-5"):
        import anthropic  # local import: only required if you actually use this path

        self.client = anthropic.Anthropic()
        self.model = model

    def complete(self, system: str, messages: List[Dict[str, str]]) -> str:
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=300,
            system=system,
            messages=[{"role": m["role"], "content": m["content"]} for m in messages],
        )
        return resp.content[0].text


def default_llm() -> BaseLLM:
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            return AnthropicLLM()
        except Exception:
            pass
    return MockLLM()
