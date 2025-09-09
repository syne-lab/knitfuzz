from __future__ import annotations

import os

import openai
from openai.types.chat import ChatCompletionMessageParam as Message


def assertMessageList(messages: list[Message]):
    """@private"""
    assert isinstance(messages, list), "messages should be a list of Message"
    for message in messages:
        assert message.get("role") in (
            None,
            "user",
            "system",
            "assistant",
        ), "messages should be a list of Message"
        assert message.get("content") is not None, (
            "messages should be a list of Message"
        )


class LLMSession:
    def __init__(self):
        self._context: list[Message] = []
        self._logs: list[list[Message]] = [[]]
        self._current_context_id = 0
        self._llm = openai.AsyncOpenAI(
            base_url=os.getenv("LLM_GATEWAY_ENDPOINT"),
            api_key=os.getenv("LLM_GATEWAY_TOKEN"),
            timeout=1200,
        )

    @property
    def log(self) -> list[list[Message]]:
        return self._logs

    @property
    def context(self) -> list[Message]:
        return self._context

    @context.setter
    def context(self, context: list[Message]):
        self._logs.append(list(context))
        self._current_context_id += 1
        self._context = context

    def clear_context(self):
        self._logs.append([])
        self._current_context_id += 1
        self._context = []

    def default(
        self,
        model: str = "openai:gpt-5-nano",
        messages: list[Message] | None = None,
        **kwargs,
    ) -> LLMSession:
        if messages is None:
            messages = []
        self._model = model
        self._context = messages
        self._params = kwargs
        return self

    def model(self, model: str) -> LLMSession:
        self._model = model
        return self

    def config(self, key: str, value) -> LLMSession:
        self._params[key] = value
        return self

    async def inference(
        self,
        messages: list[Message],
    ) -> Message:
        assertMessageList(messages)
        self._context += messages
        self._logs[self._current_context_id] += messages
        self._params.pop("model", None)
        self._params.pop("messages", None)
        self._params.pop("stream", None)
        output = (
            (
                await self._llm.chat.completions.create(
                    model=self._model,
                    messages=self._context,
                    stream=False,
                    **self._params,
                )
            )
            .choices[0]
            .message.model_dump()
        )
        self._context.append(output)
        self._logs[self._current_context_id].append(output)
        return output
