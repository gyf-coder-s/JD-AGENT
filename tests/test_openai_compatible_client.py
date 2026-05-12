from types import SimpleNamespace

import pytest

from app.config import Settings
from app.llm.base import LLMRequestError
from app.llm.openai_compatible_client import OpenAICompatibleClient


class FakeCompletions:
    def __init__(self, response: object) -> None:
        self.response = response
        self.calls: list[dict[str, object]] = []

    def create(self, **kwargs: object) -> object:
        self.calls.append(kwargs)
        return self.response


def build_client(response: object) -> tuple[OpenAICompatibleClient, FakeCompletions]:
    settings = Settings(
        llm_base_url="https://example.com/v1",
        llm_api_key="test-key",
        llm_model="test-model",
        llm_temperature=0.2,
        llm_timeout=60,
    )
    client = OpenAICompatibleClient(settings=settings)
    completions = FakeCompletions(response=response)
    client._client = SimpleNamespace(
        chat=SimpleNamespace(completions=completions),
    )
    return client, completions


def test_chat_returns_text_content() -> None:
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="hello world", tool_calls=None),
                finish_reason="stop",
            )
        ]
    )
    client, completions = build_client(response)

    content = client.chat([{"role": "user", "content": "hi"}])

    assert content == "hello world"
    assert completions.calls[0]["model"] == "test-model"
    assert "tools" not in completions.calls[0]


def test_chat_with_tools_returns_tool_calls() -> None:
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=None,
                    tool_calls=[
                        SimpleNamespace(
                            id="call_1",
                            function=SimpleNamespace(
                                name="lookup_resume",
                                arguments='{"candidate_id":"123"}',
                            ),
                        )
                    ],
                ),
                finish_reason="tool_calls",
            )
        ]
    )
    client, completions = build_client(response)
    tools = [
        {
            "type": "function",
            "function": {
                "name": "lookup_resume",
                "description": "Find a resume by candidate id.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "candidate_id": {"type": "string"},
                    },
                    "required": ["candidate_id"],
                },
            },
        }
    ]

    result = client.chat_with_tools(
        messages=[{"role": "user", "content": "load candidate 123"}],
        tools=tools,
    )

    assert result.content == ""
    assert result.finish_reason == "tool_calls"
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0].id == "call_1"
    assert result.tool_calls[0].name == "lookup_resume"
    assert result.tool_calls[0].arguments == '{"candidate_id":"123"}'
    assert completions.calls[0]["tools"] == tools
    assert completions.calls[0]["tool_choice"] == "auto"


def test_chat_with_tools_requires_non_empty_tools() -> None:
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="unused", tool_calls=None),
                finish_reason="stop",
            )
        ]
    )
    client, _ = build_client(response)

    with pytest.raises(LLMRequestError, match="tools must not be empty"):
        client.chat_with_tools(
            messages=[{"role": "user", "content": "hello"}],
            tools=[],
        )
