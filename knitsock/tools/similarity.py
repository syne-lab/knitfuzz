#!/usr/bin/env python3

import os
import re
import subprocess
import sys


class ProcessError(subprocess.CalledProcessError):
    def __init__(self, returncode, cmd, output: bytes = None, stderr: bytes = None):
        super().__init__(returncode, cmd, output=output, stderr=stderr)

    def __str__(self):
        if self.output is None:
            return super().__str__()
        if isinstance(self.output, bytes):
            output = self.output.decode("utf-8", errors="ignore")
        else:
            output = str(self.output)
        return f"{super().__str__()}\n\033[1mProcess Output\033[0m:\n{output}"


def sh(command) -> str:
    if isinstance(command, list):
        command = " ".join(command)
    p = subprocess.run(
        command,
        shell=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    if p.returncode != 0:
        raise ProcessError(p.returncode, command, output=p.stdout, stderr=p.stderr)
    return p.stdout.decode("utf-8").strip()


for file in os.listdir("results"):
    p = os.path.join("results", file)
    if not re.match(sys.argv[1], file):
        continue
    if os.path.isdir(p):
        print(f"Processing {file}")
        sh(f"llvm-similarity {p}; rm -rf /tmp/llvm-jaccard/")
