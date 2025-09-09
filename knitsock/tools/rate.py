#!/usr/bin/env python3

import glob
import json
import sys

input_tokens = 0
output_tokens = 0
time = 0
files = glob.glob(sys.argv[1] + "*/*/*.log.json")
for file in files:
    with open(file, "r") as f:
        log = json.load(f)
        input_tokens += log["config"]["input_tokens"]
        output_tokens += log["config"]["output_tokens"]
        time += log["config"]["time"]

good_files = glob.glob(sys.argv[1] + "*/good/*.log.json")

# cov_file = glob.glob(sys.argv[1] + '*/overall.cov')[0]
# with open(cov_file, 'r') as f:
#     cov = len(f.readlines())

# crashes = glob.glob(sys.argv[1] + '*/*.crash')

print(f"Input tokens: {input_tokens / len(good_files)}")
print(f"Output tokens: {output_tokens / len(good_files)}")
print(f"Success rate: {len(good_files) / len(files)}")
# print(f"Cov: {cov}")
# print(f"Crashes: {len(crashes)}")
print(f"Total time: {time}")
print(f"Time: {time / len(files)}")
