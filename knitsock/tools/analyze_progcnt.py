#!/bin/env python3

import glob
import json
import sys
from datetime import datetime
from os import path

runs_logs = glob.glob(path.join(sys.argv[1], "*", "fuzz.log"))

if not runs_logs:
    print("No runs found in the specified directory.")
    sys.exit(1)

program_covs: dict[str, list[int]] = {}
total_time = 0
meansured = 0

for i, log_file in enumerate(runs_logs):
    with open(log_file) as file:
        prev_lines = []
        for line in file:
            while len(prev_lines) > 10:
                prev_lines.pop(0)
            prev_lines.append(line)
            if '"type": "fuzz_exit"' in line:
                meansured += 1
                total_time += 6
                d = json.loads(line)
                log = d["log"]
                t = datetime.fromisoformat(d["time"])
                if '"reason": "afl_crash"' in line:
                    for prev_line in prev_lines:
                        if (
                            '"type": "fuzz_start"' in prev_line
                            and log["target"] in prev_line
                        ):
                            start_t = datetime.fromisoformat(
                                json.loads(prev_line)["time"]
                            )
                            total_time += (t - start_t).total_seconds()
                    continue
                if '"reason": "afl_crash_immediately"' in line:
                    continue
                if "time" not in log:
                    print(line)
                total_time += log["time"]
                target = f"{i}-{log['target']}"
                if target not in program_covs:
                    program_covs[target] = []
                program_covs[target].append(log["coverage"])

items = list(program_covs.items())
for target, covs in items:
    if len(covs) < 12:
        program_covs.pop(target)

previous_attempt_cov = 0

for i in range(12):
    attempt_cov = (covs[i] for covs in program_covs.values())
    current_attempt_cov = sum(attempt_cov) / len(program_covs)
    print(f"Attempt {i}: {current_attempt_cov}")
    if previous_attempt_cov != 0:
        print(
            f"Delta: {(current_attempt_cov - previous_attempt_cov) / previous_attempt_cov * 100:.2f}%"
        )
    previous_attempt_cov = current_attempt_cov

avg_time = total_time / meansured if meansured > 0 else 0
print(f"Average time per program: {avg_time:.2f} seconds")

# Total run time = 24h
# parallelism = 8
# program_cnt = 24 * 60 * 8 / min_time
# program_cnt = 768
