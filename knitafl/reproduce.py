import logging
from os import path
import os
import resource
import sys
import time
from run import (
    KnitAFLThreadPool,
    compile,
    find_available_name,
    fuzz_one,
    prepare,
    setup_temp,
    sh
)


def main():
    setup_temp()
    _, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    if hard < 8192:
        print("Aborting: Increase open file limit to at least", 8192)
        exit(1)
    # https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#Process%20Properties
    resource.setrlimit(resource.RLIMIT_NOFILE, (8192, hard))
    if path.exists("reproduce.log"):
        old_log = find_available_name("reproduce", "log")
        os.rename("reproduce.log", old_log)
    logging.basicConfig(
        filename="reproduce.log",
        format='{"level":"%(levelname)s","time":"%(asctime)s","log":%(message)s}',
        filemode="w",
    )
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    prepare(1)
    target_files = compile(1, "target_source_files/*.c", sys.argv[1])
    compile(1, "peer_source_files/*.c", "workspace/peers")
    testbed_pool = KnitAFLThreadPool(1)
    hours = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    time_limit = hours * 60 * 60
    start_time = time.time()
    sh("mkdir -p workspace/reproduce")
    while time.time() - start_time < time_limit:
        try:
            sh(f"rm -r workspace/out/target-{target_files[0]}")
            fuzz_one(target_files[0], testbed_pool)
            sh(f"mv workspace/out/target-{target_files[0]}/*.input workspace/reproduce/")
            sh(f"mv workspace/out/target-{target_files[0]}/*.crash workspace/reproduce/")
        except KeyboardInterrupt:
            break
        except Exception:
            pass
    testbed_pool.shutdown()


if __name__ == "__main__":
    main()
