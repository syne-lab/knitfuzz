#!/usr/bin/env python

import functools
import json
from pathlib import Path
import random

import fire


@functools.cache
def get_project_root() -> Path:
    return Path(__file__).parent.parent

def main(
  seed: int = 3407
):
    random.seed(seed)
    with open(f"{get_project_root()}/config/knitsock/common/socket_configs.json") as f:
        feature_list = json.load(f)
    resulting_list = []
    for _ in range(1000):
        resulting_list.append(random.choices(feature_list, k=5))
    with open(f"{get_project_root()}/config/knitsock/common/feature_dataset.json", "w") as f:
        json.dump(resulting_list, f, indent=2)

if __name__ == "__main__":
    fire.Fire(main)
