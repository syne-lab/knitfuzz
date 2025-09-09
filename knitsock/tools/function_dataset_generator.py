#!/usr/bin/env python3

import functools
import json
import os
import random
import re
from enum import Enum
from pathlib import Path
from typing import TypedDict

import fire


@functools.cache
def get_project_root() -> Path:
    return Path(__file__).parent.parent


class SampleMethod(Enum):
    Random = "Random"
    DependencyGraphConforming = "DependencyGraphConforming"
    DependencyGraphNonConforming = "DependencyGraphNonConforming"
    DependencyGraphConformingSameLeaf = "DependencyGraphConformingSameLeaf"
    DependencyGraphConformingDifferentLeaf = "DependencyGraphConformingDifferentLeaf"

    @staticmethod
    def from_str(label):
        if label == "Random":
            return SampleMethod.Random
        elif label == "DependencyGraphConforming":
            return SampleMethod.DependencyGraphConforming
        elif label == "DependencyGraphNonConforming":
            return SampleMethod.DependencyGraphNonConforming
        elif label == "DependencyGraphConformingSameLeaf":
            return SampleMethod.DependencyGraphConformingSameLeaf
        elif label == "DependencyGraphConformingDifferentLeaf":
            return SampleMethod.DependencyGraphConformingDifferentLeaf
        raise ValueError(f"Invalid label: {label}")


def get_sequences(seq: list[list[str]], sample_size) -> list[list[str]]:
    if sample_size > len(seq):
        sample_size = len(seq)
    selected_seqs = random.sample(seq, k=sample_size)
    for i, seq in enumerate(selected_seqs):
        while "root" in seq:
            seq.remove("root")

        selected_seqs[i] = list(
            dict.fromkeys(seq)
        )  # Remove duplicates while preserving order
    return selected_seqs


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


@functools.cache
def get_candidate_syscalls() -> tuple[str, ...]:
    syscalls = []
    with open(f"{get_project_root()}/config/knitsock/common/schema.json") as f:
        all_syscalls: list[Syscall] = json.load(f)["syscalls"]
        for syscall in all_syscalls:
            if syscall["kconfig"] in ["NET", "EPOLL"]:
                if syscall["name"] == "epoll_pwait2":
                    continue
                syscalls.append(syscall["name"])
            # Listed in proto_ops in include/linux/net.h
            if syscall["name"] in [
                "poll",
                "select",
                "ppoll",
                "fcntl",
                "splice",
                "vmsplice",
                "mmap",
                "close",
            ]:
                syscalls.append(syscall["name"])
    return tuple(syscalls)


def gen_function_schemas(call_sequences: list[list[str]]) -> list[str]:
    functions = []
    for call_sequence in call_sequences:
        if "root" in call_sequence:
            call_sequence.remove("root")
        for schema in call_sequence:
            functions.append(schema)
    return list(dict.fromkeys(functions))


def get_leaves(call_tree_paths_conformed):
    leaves: dict[str, int] = {}
    for _path in call_tree_paths_conformed:
        leaf = _path[-1]
        if leaf not in leaves:
            leaves[leaf] = 0
        leaves[leaf] += 1
    return leaves


def main(
    sample_method: str,
    sample_threshold: int,
    seed: int = 3407,
):
    random.seed(seed)
    sample_method: SampleMethod = SampleMethod.from_str(sample_method)
    syscalls = get_candidate_syscalls()
    syscalls_with_index = dict(zip(syscalls, range(len(syscalls)), strict=True))
    with open(
        os.path.join(get_project_root(), "config/knitsock/common/call_tree_paths.json")
    ) as f:
        call_tree_paths = json.load(f)
    call_tree_paths_conforming: list[list[str]] = call_tree_paths["conforming"]
    leaves = get_leaves(call_tree_paths_conforming)
    call_tree_paths_non_conforming: list[list[str]] = call_tree_paths["non_conforming"]
    pending = []
    for _ in range(5000):
        if sample_method is None or sample_method == SampleMethod.Random:
            if sample_threshold:
                sample_threshold = min(sample_threshold, len(syscalls))
            else:
                sample_threshold = len(syscalls)
            sample_size = random.randint(min(5, sample_threshold), sample_threshold)
            call_sequences = []
            functions = random.sample(syscalls, k=sample_size)
        elif sample_method == SampleMethod.DependencyGraphConforming:
            if sample_threshold:
                sample_threshold = min(sample_threshold, len(syscalls))
            else:
                sample_threshold = 2
            sample_size = random.randint(1, sample_threshold)
            call_sequences: list[list[str]] = get_sequences(
                call_tree_paths_conforming, sample_size
            )
            functions = gen_function_schemas(call_sequences)
        elif sample_method == SampleMethod.DependencyGraphNonConforming:
            if sample_threshold:
                sample_threshold = min(sample_threshold, len(syscalls))
            else:
                sample_threshold = 2
            sample_size = random.randint(1, sample_threshold)
            call_sequences: list[list[str]] = get_sequences(
                call_tree_paths_non_conforming, sample_size
            )
            functions = gen_function_schemas(call_sequences)
        elif sample_method == SampleMethod.DependencyGraphConformingSameLeaf:
            if sample_threshold:
                sample_threshold = min(sample_threshold, len(syscalls))
            else:
                sample_threshold = 3
            sample_size = random.randint(2, sample_threshold)
            if max(leaves.values()) < sample_threshold:
                raise ValueError("Sample size is too large.")
            leaf_candidates = list(filter(lambda x: x[1] > sample_size, leaves.items()))
            leaf = random.choice(leaf_candidates)[0]
            candidates = list(
                filter(lambda x: x[-1] == leaf, call_tree_paths_conforming)
            )
            call_sequences: list[list[str]] = get_sequences(candidates, sample_size)
            functions = gen_function_schemas(call_sequences)
        elif sample_method == SampleMethod.DependencyGraphConformingDifferentLeaf:
            if sample_threshold:
                sample_threshold = min(sample_threshold, len(syscalls))
            else:
                sample_threshold = 3
            sample_size = random.randint(1, sample_threshold)
            if len(leaves) < sample_threshold:
                raise ValueError("Sample size is too large.")
            candidates = [
                random.choice(
                    list(filter(lambda x: x[-1] == leaf, call_tree_paths_conforming))
                )
                for leaf in leaves.keys()
            ]
            call_sequences: list[list[str]] = get_sequences(candidates, sample_size)
            functions = gen_function_schemas(call_sequences)
        functions = sorted(functions, key=lambda x: syscalls_with_index[x])
        pending.append(
            json.dumps(
                {
                    "call_sequences": call_sequences,
                    "functions": functions,
                }
            )
        )
    result = [json.loads(x) for x in dict.fromkeys(pending).keys()]
    with open(
        os.path.join(
            get_project_root(),
            f"config/knitsock/common/{re.sub(r'(?<!^)(?=[A-Z])', '_', sample_method.value).lower()}_{sample_threshold}.json",
        ),
        "w",
    ) as f:
        json.dump(
            result,
            f,
        )


if __name__ == "__main__":
    fire.Fire(main)
