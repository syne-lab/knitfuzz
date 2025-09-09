#!/usr/bin/env python3

import contextlib
import glob
import json
import random
import subprocess
import sys
import tempfile
from os import path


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


@contextlib.contextmanager
def mktempdir():
    temp_folder = tempfile.mkdtemp()
    try:
        yield temp_folder
    finally:
        sh(f"rm -rf {temp_folder}")


total_sync_count = 768

files = glob.glob(path.join(sys.argv[2], "good", "*.c"))
files.sort(key=lambda x: int(x.split("/")[-1].split(".")[0]))

# Group files by domain
domain_files: dict[str, list[str]] = {}

for file in files:
    log_file = file.replace(".c", ".log.json")
    with open(log_file) as f:
        json_data = json.load(f)
        domain = json_data["config"]["domain"]
        if domain not in domain_files:
            domain_files[domain] = []
        domain_files[domain].append(file)

# Calculate how many files to select from each domain
domains = list(domain_files.keys())

if len(sys.argv) > 3:
    domains = [d for d in domains if d in sys.argv[3].split(",")]

files_per_domain = total_sync_count // len(domains)
remaining_files = total_sync_count % len(domains)

selected_files = []

seed_str = ""

for c in sys.argv[1]:
    if c.isdigit():
        seed_str += c

if not seed_str:
    seed_str = "42"

# As we have 2 machine and 8 instances per machine,
# seed should be [10, 11, 12, 13, 14, 15, 16, 17, 20, 21, 22, 23, 24, 25, 26, 27]

random.seed(int(seed_str))

print(f"Using seed: {seed_str}")

for i, domain in enumerate(domains):
    # Some domains get one extra file to distribute the remainder
    count = files_per_domain + (1 if i < remaining_files else 0)
    # Don't exceed the number of available files in this domain
    count = min(count, len(domain_files[domain]))

    # Randomly select files from this domain
    selected = random.sample(domain_files[domain], count)
    selected_files.extend(selected)

with mktempdir() as temp_folder:
    sh(f"mkdir -p {temp_folder}/target")
    sh(f"mkdir -p {temp_folder}/peer")
    for file in selected_files:
        sh(f"cp {file} {temp_folder}/target/{file.split('/')[-1]}")

    for file in selected_files:
        peer_file = file.replace("good", "peer")
        if path.exists(peer_file):
            sh(f"cp {peer_file} {temp_folder}/peer/{file.split('/')[-1]}")

    if sys.argv[1] != "local":
        sh(
            f"rsync -avtpc --progress --delete {temp_folder}/target/ {sys.argv[1]}/target_source_files"
        )
        sh(
            f"rsync -avtpc --progress --delete {temp_folder}/peer/ {sys.argv[1]}/peer_source_files"
        )
    else:
        sh(
            f"rsync -avtpc --progress --delete {temp_folder}/target/ ~/knitafl/target_source_files"
        )
        sh(
            f"rsync -avtpc --progress --delete {temp_folder}/peer/ ~/knitafl/peer_source_files"
        )
