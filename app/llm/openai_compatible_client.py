import logging
import time
from typing import Any

from openai import OpenAI

from app.config import Settings, get_settings
from app.llm.base import (
    LLMChatResult,
    LLMConfigurationError,
    LLMRequestError,
    LLMToolCall,
)


logger = logging.getLogger(__name__)


class OpenAICompatibleClient:
    max_retries = 3
    retry_delay_seconds = 1.0

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._validate_settings()
        self._client = OpenAI(
            api_key=self.settings.llm_api_key,
            base_url=self.settings.llm_base_url,
            timeout=self.settings.llm_timeout,
        )

    def chat(self, messages: list[dict[str, Any]], temperature: float | None = None) -> str:
        result = self._request(
            messages=messages,
            temperature=temperature,
            tools=None,
            tool_choice=None,
        )
        return result.content

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: str | dict[str, Any] | None = "auto",
        temperature: float | None = None,
    ) -> LLMChatResult:
        if not tools:
            raise LLMRequestError("LLM tool call request failed: tools must not be empty.")

        return self._request(
            messages=messages,
            temperature=temperature,
            tools=tools,
            tool_choice=tool_choice,
        )

    def _request(
        self,
        messages: list[dict[str, Any]],
        temperature: float | None,
        tools: list[dict[str, Any]] | None,
        tool_choice: str | dict[str, Any] | None,
    ) -> LLMChatResult:
        request_temperature = (
            self.settings.llm_temperature if temperature is None else temperature
        )

        last_error: Exception | None = None

        for attempt in range(1, self.max_retries + 1):
            self._log_request_start(
                attempt=attempt,
                messages=messages,
                temperature=request_temperature,
                tools=tools,
                tool_choice=tool_choice,
            )
            try:
                response = self._create_completion(
                    messages=messages,
                    temperature=request_temperature,
                    tools=tools,
                    tool_choice=tool_choice,
                )
                result = self._extract_result(response)
                self._log_request_success(
                    attempt=attempt,
                    response_type=type(response).__name__,
                    content_length=len(result.content),
                    tool_call_count=len(result.tool_calls),
                    finish_reason=result.finish_reason,
                )
                return result
            except Exception as exc:
                last_error = exc
                self._log_request_failure(attempt=attempt, error=exc)
                if attempt < self.max_retries:
                    time.sleep(self.retry_delay_seconds * attempt)

        assert last_error is not None
        raise LLMRequestError(
            "LLM request failed after "
            f"{self.max_retries} attempts: {type(last_error).__name__}: {last_error}"
        ) from last_error

    def _validate_settings(self) -> None:
        if not self.settings.llm_base_url.strip():
            raise LLMConfigurationError("LLM_BASE_URL must not be empty")
        if not self.settings.llm_api_key.strip():
            raise LLMConfigurationError("LLM_API_KEY must not be empty")
        if not self.settings.llm_model.strip():
            raise LLMConfigurationError("LLM_MODEL must not be empty")
        if self.settings.llm_timeout <= 0:
            raise LLMConfigurationError("LLM_TIMEOUT must be greater than 0")

    def _create_completion(
        self,
        messages: list[dict[str, Any]],
        temperature: float,
        tools: list[dict[str, Any]] | None,
        tool_choice: str | dict[str, Any] | None,
    ) -> Any:
        request_kwargs: dict[str, Any] = {
            "model": self.settings.llm_model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools is not None:
            request_kwargs["tools"] = tools
            if tool_choice is not None:
                request_kwargs["tool_choice"] = tool_choice

        return self._client.chat.completions.create(**request_kwargs)

    def _extract_result(self, response: Any) -> LLMChatResult:
        choices = getattr(response, "choices", None)
        if not choices:
            raise LLMRequestError(
                "LLM request failed: response does not contain choices. "
                f"response_type={type(response).__name__}"
            )

        first_choice = choices[0]
        message = getattr(first_choice, "message", None)
        content = self._extract_message_content(message)
        tool_calls = self._extract_tool_calls(message)
        finish_reason = getattr(first_choice, "finish_reason", None)
        if not content and not tool_calls:
            raise LLMRequestError(
                "LLM request failed: response contains neither text content nor tool calls. "
                f"response_type={type(response).__name__}"
            )

        return LLMChatResult(
            content=content,
            tool_calls=tool_calls,
            finish_reason=finish_reason,
        )

    def _extract_message_content(self, message: Any) -> str:
        if message is None:
            return ""

        content = getattr(message, "content", None)
        if content is None:
            return ""
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            text_parts: list[str] = []
            for item in content:
                if isinstance(item, dict):
                    if item.get("type") == "text" and isinstance(item.get("text"), str):
                        text_parts.append(item["text"])
                else:
                    item_type = getattr(item, "type", None)
                    item_text = getattr(item, "text", None)
                    if item_type == "text" and isinstance(item_text, str):
                        text_parts.append(item_text)
            return "".join(text_parts)
        return str(content)

    def _extract_tool_calls(self, message: Any) -> list[LLMToolCall]:
        if message is None:
            return []

        raw_tool_calls = getattr(message, "tool_calls", None)
        if not raw_tool_calls:
            return []

        tool_calls: list[LLMToolCall] = []
        for tool_call in raw_tool_calls:
            function = getattr(tool_call, "function", None)
            name = getattr(function, "name", None) if function is not None else None
            arguments = (
                getattr(function, "arguments", None) if function is not None else None
            )
            tool_id = getattr(tool_call, "id", None)
            if not tool_id or not name or arguments is None:
                raise LLMRequestError(
                    "LLM request failed: malformed tool call in response. "
                    f"response_type={type(tool_call).__name__}"
                )
            tool_calls.append(
                LLMToolCall(
                    id=str(tool_id),
                    name=str(name),
                    arguments=str(arguments),
                )
            )
        return tool_calls

    def _log_request_start(
        self,
        attempt: int,
        messages: list[dict[str, Any]],
        temperature: float,
        tools: list[dict[str, Any]] | None,
        tool_choice: str | dict[str, Any] | None,
    ) -> None:
        logger.warning(
            "LLM request start: attempt=%s/%s model=%s base_url=%s timeout=%s "
            "temperature=%s message_count=%s tool_count=%s tool_choice=%s",
            attempt,
            self.max_retries,
            self.settings.llm_model,
            self.settings.llm_base_url,
            self.settings.llm_timeout,
            temperature,
            len(messages),
            0 if tools is None else len(tools),
            tool_choice,
        )

    def _log_request_success(
        self,
        attempt: int,
        response_type: str,
        content_length: int,
        tool_call_count: int,
        finish_reason: str | None,
    ) -> None:
        logger.warning(
            "LLM request success: attempt=%s/%s response_type=%s content_length=%s "
            "tool_call_count=%s finish_reason=%s",
            attempt,
            self.max_retries,
            response_type,
            content_length,
            tool_call_count,
            finish_reason,
        )

    def _log_request_failure(self, attempt: int, error: Exception) -> None:
        logger.warning(
            "LLM request failure: attempt=%s/%s error_type=%s error=%s",
            attempt,
            self.max_retries,
            type(error).__name__,
            error,
        )
