#!/usr/bin/env python3

import glob
import json
from os import path
from typing import Dict

spec_dict = {
    "rq4-gpt-4o-mini-temp-2.0": "Spec 1",
    "rq4-gpt-4o-mini-temp-i-2.0": "Spec 2",
    "conforming-diff-comp-2.0": "Spec 3",
    "conforming-diff-comp-i-2.0": "Spec 4",
    "conforming-diff-leaf-2.0": "Spec 5",
    "conforming-diff-leaf-i-2.0": "Spec 6",
    "conforming-same-comp-diff-leaf-2.0": "Spec 7",
    "conforming-same-comp-diff-leaf-i-2.0": "Spec 8",
    "conforming-same-comp-same-leaf-2.0": "Spec 9",
    "conforming-same-comp-same-leaf-i-2.0": "Spec 10",
    "non-conforming-2.0": "Spec 11",
    "non-conforming-i-2.0": "Spec 12",
    "random-i-2.0": "Spec 13",
    "random-i-2.0-improved": "Spec 14",
}

syscalls = [
    "listen",
    "accept",
    "getpeername",
    "connect",
    "socket",
    "bind",
    "getsockname",
    "poll",
    "ppoll",
    "recvfrom",
    "recvmmsg",
    "recvmsg",
    "accept4",
    "recv",
    "send",
    "sendmmsg",
    "sendmsg",
    "sendto",
    "fcntl",
    "epoll_create",
    "close",
    "epoll_create1",
    "epoll_ctl",
    "epoll_pwait",
    "epoll_wait",
    "getsockopt",
    "setsockopt",
    "shutdown",
    "pselect",
    "select",
    "sethostname",
    "socketpair",
]


def count_syscalls(file):
    with open(file, "r") as f:
        data = f.read()
        count = 0
        for syscall in syscalls:
            count += data.count(syscall + "(")
        return count


def count_config(file):
    log_file = file.replace(".c", ".log.json")
    with open(log_file, "r") as f:
        data = f.read()
        log: Dict[str, Dict[str, str]] = json.loads(data)
        config = log["config"]
        function_names = config["function_names"]
        function_names = [name for name in function_names if name in syscalls]
        return len(function_names)


for spec in spec_dict.keys():
    specification_path = "results/" + spec
    files = glob.glob(path.join(specification_path + "+1", "good", "*.c"))

    if len(files) < 1000:
        next_glob = specification_path + "+2"
        files += glob.glob(path.join(next_glob, "good", "*.c"))

    if len(files) < 1000:
        next_glob = specification_path + "+3"
        files += glob.glob(path.join(next_glob, "good", "*.c"))

    total_config_count = 0
    total_syscall_count = 0
    for file in files:
        total_config_count += count_config(file)
        total_syscall_count += count_syscalls(file)
    print(f"{spec_dict[spec]}")
    print(f"Total syscall count: {total_syscall_count}")
    print(f"Total config count: {total_config_count}")
