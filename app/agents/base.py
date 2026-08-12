# testgen/agents/base.py
from __future__ import annotations

import logging
from typing import ClassVar, TypeVar

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel

logger = logging.getLogger("testgen.agents")

T = TypeVar("T", bound=BaseModel)


class UsageMetrics(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    call_count: int = 0

    def record(self, usage: dict) -> None:
        self.input_tokens += usage.get("input_tokens", 0)
        self.output_tokens += usage.get("output_tokens", 0)
        self.call_count += 1


class BaseAgent:
    """
    Every specialist (PythonTestAgent, JSTestAgent, ...), the Planner, and
    the Critic inherit from this. Subclasses override SYSTEM_PROMPT and,
    if they need validated output, OUTPUT_SCHEMA.
    """

    SYSTEM_PROMPT: ClassVar[str] = "You are a helpful assistant."
    OUTPUT_SCHEMA: ClassVar[type[BaseModel] | None] = None
    MODEL_NAME: ClassVar[str] = "claude-sonnet-4-6"

    def __init__(self, model: ChatAnthropic | None = None) -> None:
        self.model = model or ChatAnthropic(model=self.MODEL_NAME)
        self.usage = UsageMetrics()
        self.scratchpad: list[str] = []  # running notes for this agent instance
        self._bound_model = (
            self.model.with_structured_output(self.OUTPUT_SCHEMA, include_raw=True)
            if self.OUTPUT_SCHEMA is not None
            else self.model
        )

    def note(self, text: str) -> None:
        """Append to this agent's scratchpad — kept separate from shared graph state."""
        self.scratchpad.append(text)
        logger.debug("[%s] scratchpad: %s", type(self).__name__, text)

    def run(self, user_content: str) -> BaseModel | str:
        messages = [
            ("system", self.SYSTEM_PROMPT),
            ("human", user_content),
        ]
        logger.info("[%s] calling model", type(self).__name__)

        if self.OUTPUT_SCHEMA is not None:
            result = self._bound_model.invoke(messages)
            raw_response = result["raw"]
            self.usage.record(raw_response.usage_metadata or {})
            if result["parsing_error"] is not None:
                logger.error(
                    "[%s] structured output parse failure: %s",
                    type(self).__name__,
                    result["parsing_error"],
                )
                raise result["parsing_error"]
            return result["parsed"]

        response = self._bound_model.invoke(messages)
        self.usage.record(response.usage_metadata or {})
        return response.content