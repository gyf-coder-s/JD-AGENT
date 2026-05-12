from dataclasses import dataclass
from typing import Any, Protocol


class LLMError(Exception):
    """Base exception for LLM-related failures."""


class LLMConfigurationError(LLMError):
    """Raised when required LLM configuration is missing or invalid."""


class LLMRequestError(LLMError):
    """Raised when an LLM request fails."""


@dataclass(frozen=True)
class LLMToolCall:
    """A single tool invocation requested by the model."""

    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class LLMChatResult:
    """Structured chat result that can include tool calls."""

    content: str
    tool_calls: list[LLMToolCall]
    finish_reason: str | None = None


class LLMClientProtocol(Protocol):
    def chat(self, messages: list[dict[str, Any]], temperature: float | None = None) -> str:
        ...

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: str | dict[str, Any] | None = "auto",
        temperature: float | None = None,
    ) -> LLMChatResult:
        ...
