from __future__ import annotations

import json
from collections.abc import Callable
from enum import Enum
from typing import TypedDict

from knitsock.knitsock_template import (
    compilation_error_template,
    fixed_requirement,
    instructions,
    random_requirement,
)
from knitsock.utils import get_project_root


class Message(TypedDict):
    role: str
    content: str


class Syscall(TypedDict):
    esoteric: bool
    file: str
    good_location: bool
    grepped_location: bool
    index: int
    kconfig: str | None
    line: int
    name: str
    number: int
    origname: str
    signature: list[str]
    symbol: str


def get_function_schema(function_name: str) -> Syscall:
    with open(f"{get_project_root()}/config/knitsock/common/schema.json") as f:
        syscalls = json.load(f)["syscalls"]
        for syscall in syscalls:
            if syscall["name"] == function_name:
                function_schema: Syscall = syscall
                break
    return function_schema


class PromptConfig(TypedDict):
    function_signatures: str
    call_sequences: str
    error: str
    code: str
    domain: str
    need_peer: bool


class Templates(Enum):
    IncludeTemplate = "Include"
    SequenceTemplate = "Sequence"
    ListPtrTemplate = "ListPtr"
    FillTemplate = "Fill"
    ErrorTemplate = "Error"
    PeerTemplate = "Peer"

    @staticmethod
    def from_str(label: str) -> Templates:
        if label == "Include":
            return Templates.IncludeTemplate
        elif label == "Sequence":
            return Templates.SequenceTemplate
        elif label == "ListPtr":
            return Templates.ListPtrTemplate
        elif label == "Fill":
            return Templates.FillTemplate
        elif label == "Error":
            return Templates.ErrorTemplate
        elif label == "Peer":
            return Templates.PeerTemplate
        raise ValueError(f"Invalid label: {label}")

    def get_template_func(self) -> Callable[[PromptConfig], list[Message]]:
        if self == Templates.IncludeTemplate:

            def include_template(prompts: PromptConfig):
                system_prompt = instructions["flex"]["sys"]
                user_prompt = instructions["flex"]["user"]
                function_signatures = prompts["function_signatures"]
                return [
                    Message(
                        role="system",
                        content=system_prompt,
                    ),
                    Message(
                        role="user",
                        content=user_prompt.format(
                            funcs=function_signatures,
                            domain=prompts["domain"],
                        ),
                    ),
                ]

            return include_template

        elif self == Templates.SequenceTemplate:

            def sequence_template(prompts: PromptConfig):
                system_prompt = instructions["fixed"]["sys"]
                user_prompt = instructions["fixed"]["user"]
                call_sequences = prompts["call_sequences"]
                return [
                    Message(
                        role="system",
                        content=system_prompt,
                    ),
                    Message(
                        role="user",
                        content=user_prompt.format(
                            funcs=call_sequences,
                            domain=prompts["domain"],
                        ),
                    ),
                ]

            return sequence_template

        elif self == Templates.FillTemplate:

            def fill_template(prompts: PromptConfig):
                return [
                    Message(
                        role="user",
                        content=instructions["fill"]["user"].format(
                            port_requirement=fixed_requirement
                            if prompts["need_peer"]
                            else random_requirement,
                        ),
                    ),
                ]

            return fill_template

        elif self == Templates.ErrorTemplate:

            def error_template(prompts: PromptConfig):
                error_message = prompts["error"]
                return [
                    Message(
                        role="user",
                        content=compilation_error_template.format(
                            error_message=error_message
                        ),
                    ),
                ]

            return error_template

        elif self == Templates.PeerTemplate:

            def peer_template(prompts: PromptConfig):
                return [
                    Message(
                        role="system",
                        content=instructions["peer"]["sys"],
                    ),
                    Message(
                        role="user",
                        content=instructions["peer"]["user"].format(
                            code=prompts["code"],
                        ),
                    ),
                ]

            return peer_template

        raise ValueError(f"Invalid template: {self}")


class PromptGenerator:
    def __init__(
        self,
        template: Templates,
        domain: str = "",
        error: str = "",
        code: str = "",
        function_schemas: list[Syscall] | None = None,
        call_sequences: list[list[str]] | None = None,
        need_peer: bool = False,
    ):
        self.template_type = template
        self.template = template.get_template_func()
        self.error = error
        self.code = code
        self.domain = domain
        self.function_schemas = function_schemas if function_schemas is not None else []
        self.call_sequences = call_sequences if call_sequences is not None else []
        self.need_peer = need_peer

    def _function_processor(self) -> str:
        signatures = []
        for syscall in self.function_schemas:
            signatures.append(f"{syscall['name']}()")
        result_prompt = ", ".join(signatures)
        return result_prompt.rstrip()

    def _call_sequence_processor(self) -> str:
        result_prompt = ""
        if self.template_type != Templates.SequenceTemplate:
            return result_prompt
        for i, call_sequence in enumerate(self.call_sequences):
            result_prompt += f"Call sequence {i + 1}: "
            result_prompt += " -> ".join(call_sequence)
            result_prompt += "\n"
        return result_prompt.rstrip()

    def generate_prompt(self) -> list[Message]:
        return self.template(
            {
                "function_signatures": self._function_processor(),
                "call_sequences": self._call_sequence_processor(),
                "error": self.error,
                "code": self.code,
                "domain": self.domain,
                "need_peer": self.need_peer,
            }
        )
