#!/usr/bin/env python3

import glob
import subprocess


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


outputs = glob.glob("output/*")

sh("mkdir -p results")

for output in outputs:
    sh(f"mv {output} results/")
