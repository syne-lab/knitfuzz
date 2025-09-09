#!/usr/bin/env python3

import subprocess
import sys


def sh(command, input: str | None = None):
    if isinstance(command, list):
        command = " ".join(command)
    return (
        subprocess.check_output(
            command, shell=True, stderr=subprocess.STDOUT, input=input
        )
        .decode("utf-8")
        .rstrip()
    )


sh(f"mkdir -p {sys.argv[1]}/fuzz")

for i, instance in enumerate(
    (
        "rc1:knitafl-0",
        "rc1:knitafl-1",
        "rc1:knitafl-2",
        "rc1:knitafl-3",
        "rc1:knitafl-4",
        "rc1:knitafl-5",
        "rc1:knitafl-6",
        "rc1:knitafl-7",
        "rc2:knitafl-0",
        "rc2:knitafl-1",
        # "rc2:knitafl-2",
        # "rc2:knitafl-3",
        # "rc2:knitafl-4",
        # "rc2:knitafl-5",
        # "rc2:knitafl-6",
        # "rc2:knitafl-7",
    ),
):
    print(f"Syncing results from {instance}...")
    sh(
        f"rsync -avtpc --progress {instance}/workspace/results/1/ {sys.argv[1]}/fuzz/{i}"
    )
