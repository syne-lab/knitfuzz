#!/usr/bin/env python3

import atexit
from collections.abc import Iterator
from contextlib import contextmanager
import glob
import json
import os
from os import path
import pathlib
import random
import resource
import shutil
import signal
import socket
import string
import subprocess
import tempfile
import threading
import time
import shlex
from typing import Dict, List, Optional, Tuple
import concurrent.futures
from threading import Event
import logging
import tomllib

"""
workspace/
    bin/
    include/
    inp/
        init/
        shared/
        target-{target_name}/
    lib/
    out/
        target-{target_name}/
            fuzzer_stats
            {target_name}.raw.cov
            {target_name}.raw.sig
            {timestamp}.crash
            {timestamp}.input
            ...
        vm-{i}/
            raw.cov
            raw.sig
    results/
        {run_index}/
    targets/
        {target_name}
"""

with open("config.toml", "rb") as f:
    config = tomllib.load(f)


def query_port_list(proc_net_path: str) -> set[int]:
    """Parse /proc/net/* files to extract listening ports."""
    port_set = set()

    try:
        with open(proc_net_path, "r") as f:
            for line in f:
                fields = line.strip().split()

                if len(fields) < 4:
                    continue

                # Parse local address (format: IP:PORT)
                local = fields[1]
                local_parts = local.split(":")
                if len(local_parts) < 2:
                    continue

                try:
                    # Port is in hexadecimal
                    port = int(local_parts[1], 16)
                    port_set.add(port)
                except ValueError:
                    continue

    except FileNotFoundError:
        raise FileNotFoundError(
            f"{proc_net_path} not found. Ensure the file exists and is accessible."
        )
    except Exception as e:
        raise RuntimeError(f"Error reading {proc_net_path}: {e}")

    return port_set


def current_dir():
    return path.dirname(path.realpath(__file__))


def get_instance_number() -> int:
    """Get the instance number from the current directory name."""
    current_path = current_dir()
    current_dir_name = current_path.split("/")[-1]
    fields = current_dir_name.split("-")
    if len(fields) < 2 or not fields[1].isdigit():
        return 0
    return int(fields[1])


INSTANCE = get_instance_number()
PARALLEL = int(os.environ.get("PARALLEL", "8"))
LOG_LEVEL = logging._nameToLevel[config.get("log_level", "INFO")]
DEBUG = config.get("debug", False)
ENABLE_SNAPSHOT = config.get("enable_snapshot", True)
ENABLE_REMOTE = config.get("enable_remote", True)
NO_MUTATE = config.get("no_mutate", False)
ENABLE_SIGNAL = config.get("enable_signal", False)
PROGRAM_TIME_LIMIT = config.get("program_time_limit", 15 * 60)
SINGLE_RUN_TIME_LIMIT = config.get("single_run_time_limit", 60 * 60 * 24)
RUNS = config.get("runs", 1)
DEBIAN_RELEASE = pathlib.Path("image/release").read_text().strip()


print(f"INSTANCE={INSTANCE}")
print(f"PARALLEL={PARALLEL}")
print(f"LOG_LEVEL={LOG_LEVEL}")
print(f"DEBUG={DEBUG}")
print(f"ENABLE_SNAPSHOT={ENABLE_SNAPSHOT}")
print(f"ENABLE_REMOTE={ENABLE_REMOTE}")
print(f"NO_MUTATE={NO_MUTATE}")
print(f"ENABLE_SIGNAL={ENABLE_SIGNAL}")
print(f"PROGRAM_TIME_LIMIT={PROGRAM_TIME_LIMIT}")
print(f"SINGLE_RUN_TIME_LIMIT={SINGLE_RUN_TIME_LIMIT}")
print(f"RUNS={RUNS}")

logger = logging.getLogger()
temp_dir = ""


class ProcessError(subprocess.CalledProcessError):
    def __init__(
        self,
        returncode,
        cmd,
        output: Optional[bytes] = None,
        stderr: Optional[bytes] = None,
    ):
        super().__init__(returncode, cmd, output=output, stderr=stderr)

    def __str__(self):
        if self.output is None:
            return super().__str__()
        if isinstance(self.output, bytes):
            output = self.output.decode("utf-8", errors="ignore")
        else:
            output = str(self.output)
        return f"{super().__str__()}\n\033[1mProcess Output\033[0m:\n{output}"


class SingleRunTimerReached(Exception):
    """Exception to indicate that the single run timer has been reached."""

    def __init__(self, message="Single run timer reached."):
        super().__init__(message)


def find_available_port() -> int:
    """Find an available base port for the testbeds."""
    candidate_port = 30022
    while True:
        occupied_ports = query_port_list("/proc/net/tcp")
        if candidate_port not in occupied_ports:
            return candidate_port
        for port in range(candidate_port + 1, 60001):
            if port not in occupied_ports:
                candidate_port = port
                break

        if candidate_port > 60000:
            raise RuntimeError("No available base port found in the range 30022-60000.")


class KnitAFLThreadPool:
    def __init__(self, parallel: int):
        self.parallel = parallel
        self.end_time = time.time() + SINGLE_RUN_TIME_LIMIT
        self.testbed_lock = threading.Lock()
        self.testbed_pool = [False] * parallel
        self.snapshot_lock = threading.Lock()
        self.snapshot_pool = [False] * parallel
        self.ssh_port_mapping: dict[int, int] = {}
        self.ssh_port_mapping_lock = threading.Lock()
        self.shutdown_event = Event()
        self.shutdown_ok_event = Event()

    def get(self) -> Optional[int]:
        with self.testbed_lock:
            for i in range(self.parallel):
                if not self.testbed_pool[i]:
                    self.testbed_pool[i] = True
                    return i
        return None

    def unset(self, i: Optional[int]):
        if i is None:
            return
        with self.testbed_lock:
            self.testbed_pool[i] = False

    @contextmanager
    def allocate_ssh_port(self, i: int) -> Iterator[int]:
        with self.ssh_port_mapping_lock:
            port = find_available_port()
            self.ssh_port_mapping[i] = port
            yield port

    def get_ssh_port(self, i: int) -> int:
        with self.ssh_port_mapping_lock:
            return self.ssh_port_mapping.get(i, -1)

    def snapshot_save(self, i: int):
        with self.snapshot_lock:
            self.snapshot_pool[i] = True

    def snapshot_check(self, i: int) -> bool:
        with self.snapshot_lock:
            return self.snapshot_pool[i]

    def shutdown(self):
        self.shutdown_event.set()

    def is_shutdown(self) -> bool:
        return self.shutdown_event.is_set()

    def shutdown_ok(self):
        self.shutdown_ok_event.set()

    def wait_shutdown_ok(self):
        return self.shutdown_ok_event.wait()

    def wait_signal(self, timeout: int) -> bool:
        return self.shutdown_event.wait(timeout)


def get_raw_coverage_files():
    return glob.glob("workspace/out/*/*.raw.cov")


def get_raw_signal_files():
    return glob.glob("workspace/out/*/*.raw.sig")


def check_pid(pid: int) -> bool:
    """Check for the existence of a unix pid."""
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    else:
        return True


def check_pid_file(file: str) -> bool:
    try:
        with open(file, "r") as f:
            pid = int(f.read())
            return check_pid(pid)
    except FileNotFoundError:
        return False


def kill(p: subprocess.Popen[bytes]):
    if check_pid(p.pid):
        os.killpg(os.getpgid(p.pid), signal.SIGKILL)


def sh(command, timeout=120) -> str:
    if isinstance(command, list):
        command = " ".join(command)
    if logger.isEnabledFor(logging.DEBUG) and not command.startswith("wc -l"):
        logger.debug({"type": "command_fg", "command": command})
    p = subprocess.run(
        command,
        shell=True,
        timeout=timeout,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if p.returncode != 0:
        raise ProcessError(p.returncode, command, output=p.stdout, stderr=p.stderr)
    return p.stdout.decode("utf-8").strip()


def shbg(command) -> subprocess.Popen[bytes]:
    if isinstance(command, list):
        command = " ".join(command)
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug({"type": "command_bg", "command": command})
    return subprocess.Popen(
        command,
        shell=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        process_group=0,
    )


def exebg(command: List[str], output_file: str) -> subprocess.Popen[bytes]:
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug({"type": "command_bg", "command": command})
    f = open(output_file, "w")
    return subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=f,
        stderr=f,
        process_group=0,
    )


def shdocker(command):
    if isinstance(command, list):
        command = " ".join(command)
    return sh(
        f"docker run --rm -v {current_dir()}:/root knitafl-rootfs /bin/bash -c {shlex.quote(command)}"
    )


def ssh(port: int, command, timeout=120) -> str:
    if isinstance(command, list):
        command = " ".join(command)
    return sh(
        f"ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectionAttempts=3 -p {port} -i image/{DEBIAN_RELEASE}.id_rsa root@localhost {shlex.quote(command)}",
        timeout=timeout,
    )


def sshbg(port: int, command) -> subprocess.Popen[bytes]:
    if isinstance(command, list):
        command = " ".join(command)
    return shbg(
        f"ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectionAttempts=3 -p {port} -i image/{DEBIAN_RELEASE}.id_rsa root@localhost {shlex.quote(command)}"
    )


def find_available_name(prefix: str, suffix: str):
    if not path.exists(f"{prefix}.{suffix}"):
        return f"{prefix}.{suffix}"
    i = 1
    while path.exists(f"{prefix}-{i}.{suffix}"):
        i += 1
    return f"{prefix}-{i}.{suffix}"


def prepare_testbed(i: int):
    # check if the image exists
    if ENABLE_SNAPSHOT:
        sh(f"qemu-img create -f qcow2 {temp_dir}/qemu-snapshot-{i}.qcow2 1G")
    sh(f"cp image/testbed.qcow2 {temp_dir}/testbed-{i}.qcow2")


def prepare(parallel: int):
    if not path.exists("image/testbed.qcow2"):
        sh(
            f"qemu-img convert -f raw -O qcow2 image/{DEBIAN_RELEASE}.img image/testbed.qcow2"
        )
    with concurrent.futures.ThreadPoolExecutor(max_workers=parallel) as executor:
        for i in range(parallel):
            executor.submit(prepare_testbed, i)


def check_testbed_ready(i: int, pool: KnitAFLThreadPool) -> Tuple[bool, int]:
    timeout = 120
    booting = False
    if pool.wait_signal(15):
        return False, 0
    with open(f"vm-{i}.log") as f:
        while True:
            if pool.wait_signal(1):
                return False, 0
            try:
                content = f.read()
            except KeyboardInterrupt:
                raise KeyboardInterrupt
            except Exception:
                timeout -= 2
                continue
            timeout -= 1
            if not booting and "Booting the kernel" in content:
                booting = True
                timeout += 120
            if timeout <= 0:
                logger.error(
                    {
                        "type": "testbed",
                        "vm": i,
                        "message": "vm is not ready: timeout",
                    }
                )
                return False, 0
            if 'Failed to get "write" lock' in content:
                logger.error(
                    {
                        "type": "testbed",
                        "vm": i,
                        "message": "vm is not ready: write lock",
                    }
                )
                pool.wait_signal(random.randint(0, 12))
                return False, 0
            if "panic" in content:
                logger.error(
                    {
                        "type": "testbed",
                        "vm": i,
                        "message": "vm is not ready: panic",
                    }
                )
                return False, 0
            if "FAILED" in content:
                logger.error(
                    {
                        "type": "testbed",
                        "vm": i,
                        "message": "vm is not ready: failed",
                    }
                )
                return False, 0
            if "syzkaller login:" in content:
                return True, f.tell()
    return False, 0


def init_testbed_env(i: int, target_name: str, pool: KnitAFLThreadPool):
    port = pool.get_ssh_port(i)
    ssh(port, f"echo {i} > /etc/vm.id")
    # Disableportexception trace to avoid user space application crash
    ssh(port, "echo 0 > /proc/sys/debug/exception-trace")
    ssh(port, "echo 1 > /proc/sys/net/ipv4/tcp_tw_reuse")
    ssh(port, "echo 20 > /proc/sys/net/ipv4/tcp_fin_timeout")
    if ENABLE_REMOTE:
        if path.exists(f"workspace/peers/{target_name}"):
            ssh(port, "rdma link add rxe0 type rxe netdev eth0")
            time.sleep(1)
            ssh(
                port,
                f"systemd-run --property=Restart=always --property=RestartSec=5 /root/workspace/peers/{target_name}",
            )
        else:
            retry = 0
            dp = sshbg(port, "/root/workspace/bin/dummy")
            pool.wait_signal(5)
            while dp.poll() is not None:
                if pool.is_shutdown():
                    return
                out, err = dp.communicate()
                errs = err.decode("utf-8")
                seek_str = "to the list of known hosts."
                si = errs.find(seek_str)
                if si == -1:
                    si = 0
                else:
                    si += len(seek_str)
                errs = errs[si:].strip()
                logger.error(
                    {
                        "type": "dummy",
                        "vm": i,
                        "message": "dummy failed: retry",
                        "stdout": out.decode("utf-8"),
                        "stderr": errs,
                    }
                )
                dp = sshbg(port, "/root/workspace/bin/dummy")
                retry += 1
                if retry > 10:
                    raise RuntimeError("init failed: timeout")
                pool.wait_signal(retry * retry)
    logger.info({"type": "testbed", "vm": i, "ssh": port, "message": "vm is ready"})


def run_testbed(i: int, target_name: str, pool: KnitAFLThreadPool) -> int:
    start_time = time.time()
    while time.time() - start_time < 900:
        if pool.is_shutdown():
            return -1
        log_offset = 0
        sh(f"rm -rf workspace/out/vm-{i}")
        sh(f"mkdir -p workspace/out/vm-{i}")
        if (
            ENABLE_SNAPSHOT
            and path.exists(f"{temp_dir}/qemu-{i}.sock")
            and path.exists(f"vm-{i}.pid")
            and check_pid_file(f"vm-{i}.pid")
            and pool.snapshot_check(i)
        ):
            load_snapshot(i, pool)
            with open(f"vm-{i}.log") as f:
                f.seek(0, 2)
                log_offset = f.tell()
            init_testbed_env(i, target_name, pool)
            return log_offset
        kill_vm_by_pidfile(i)
        blockdev = (
            [
                "-blockdev",
                f"node-name=s0,driver=qcow2,file.filename={temp_dir}/qemu-snapshot-{i}.qcow2,file.driver=file",
            ]
            if ENABLE_SNAPSHOT
            else []
        )
        with pool.allocate_ssh_port(i) as port:
            p = exebg(
                [
                    "qemu-system-x86_64",
                    "-m",
                    "2G",
                    "-smp",
                    "2",
                    "-kernel",
                    "linux/arch/x86/boot/bzImage",
                    "-append",
                    "console=ttyS0 root=/dev/sda earlyprintk=serial net.ifnames=0 nokaslr",
                    "-drive",
                    f"file={temp_dir}/testbed-{i}.qcow2,format=qcow2",
                    "-virtfs",
                    "local,path=workspace,mount_tag=workspace,security_model=mapped-xattr,id=workspace",
                    "-net",
                    "nic,model=e1000",
                    "-net",
                    f"user,hostfwd=tcp:127.0.0.1:{port}-:22",
                    "-qmp",
                    f"unix:{temp_dir}/qemu-{i}.sock,server,nowait",
                ]
                + blockdev
                + ["-enable-kvm", "-nographic", "-pidfile", f"vm-{i}.pid"],
                f"vm-{i}.log",
            )
            time.sleep(3)
            if p.poll() is not None:
                continue
        if pool.snapshot_check(i):
            load_snapshot(i, pool)
            with open(f"vm-{i}.log") as f:
                f.seek(0, 2)
                log_offset = f.tell()
            init_testbed_env(i, target_name, pool)
            return log_offset
        ready, log_offset = check_testbed_ready(i, pool)
        if not ready:
            kill(p)
            continue
        time.sleep(2)
        if (
            ENABLE_SNAPSHOT
            and path.exists(f"{temp_dir}/qemu-{i}.sock")
            and path.exists(f"vm-{i}.pid")
            and check_pid_file(f"vm-{i}.pid")
        ):
            save_snapshot(i, pool)
        elif ENABLE_SNAPSHOT:
            logger.error(
                {
                    "type": "testbed",
                    "vm": i,
                    "message": "vm is not ready: retry",
                }
            )
            kill(p)
            continue
        init_testbed_env(i, target_name, pool)
        return log_offset
    raise RuntimeError(f"Failed to start vm-{i}")


def save_snapshot(i, pool: KnitAFLThreadPool):
    if pool.snapshot_check(i):
        return
    port = pool.get_ssh_port(i)
    s = qmp_socket(i)
    job_id = "snapshot-save-" + "".join(
        (random.choice(string.ascii_lowercase) for _ in range(8))
    )
    ssh(port, "umount /root/workspace")
    s.send(
        json.dumps(
            {
                "execute": "snapshot-save",
                "arguments": {
                    "job-id": job_id,
                    "tag": "knitfuzz-init",
                    "vmstate": "s0",
                    "devices": ["s0"],
                },
            }
        ).encode("utf-8")
    )
    logger.info({"type": "testbed", "vm": i, "message": "saving snapshot"})
    monitor_snapshot_job(i, s, job_id)
    ssh(port, "mount /root/workspace")
    pool.snapshot_save(i)
    logger.info({"type": "testbed", "vm": i, "message": "snapshot saved"})
    s.close()


def load_snapshot(i, pool: KnitAFLThreadPool):
    s = qmp_socket(i)
    port = pool.get_ssh_port(i)
    job_id = "snapshot-load-" + "".join(
        (random.choice(string.ascii_lowercase) for _ in range(8))
    )
    # No need to umount workspace since it's not mounted
    s.send(
        json.dumps(
            {
                "execute": "snapshot-load",
                "arguments": {
                    "job-id": job_id,
                    "tag": "knitfuzz-init",
                    "vmstate": "s0",
                    "devices": ["s0"],
                },
            }
        ).encode("utf-8")
    )
    logger.info({"type": "testbed", "vm": i, "message": "loading snapshot"})
    monitor_snapshot_job(i, s, job_id)
    ssh(port, "mount /root/workspace")
    logger.info({"type": "testbed", "vm": i, "message": "snapshot loaded"})
    s.close()


def qmp_socket(i) -> socket.socket:
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    retry = 0
    while True:
        try:
            s.connect(f"{temp_dir}/qemu-{i}.sock")
            break
        except ConnectionRefusedError:
            message = f"Could not connect to QMP socket qemu-{i}.sock"
            if not path.exists(f"{temp_dir}/qemu-{i}.sock"):
                message = f"QMP socket qemu-{i}.sock does not exist"
            logger.error(
                {
                    "type": "testbed",
                    "vm": i,
                    "message": message,
                }
            )
            retry += 1
            if retry > 10:
                raise RuntimeError(f"Failed to connect to QMP socket qemu-{i}.sock")
            time.sleep(retry * retry)
    res_str = s.recv(1024).decode("utf-8").strip()
    res: Dict = json.loads(res_str)
    if res.get("QMP", {}).get("version", {}).get("qemu", {}).get("major", 0) < 6:
        logger.error(
            {
                "type": "testbed",
                "vm": i,
                "message": "QEMU version must be >= 6 to enable snapshot",
            }
        )
        raise RuntimeError("QEMU version must be >= 6 to enable snapshot")
    s.send(b'{"execute":"qmp_capabilities","arguments":{"enable": ["oob"]}}')
    s.recv(1024)
    return s


def monitor_snapshot_job(i, s: socket.socket, job_id):
    while True:
        ress = s.recv(1024).decode("utf-8").strip().split("\r\n")
        concluded = False
        for res in ress:
            if res.find("return") != -1:
                continue
            res: dict = json.loads(res)
            if res.get("event") == "JOB_STATUS_CHANGE":
                data: dict = res.get("data", {})
                if data.get("status") == "aborting":
                    logger.error(
                        {
                            "type": "testbed",
                            "vm": i,
                            "message": f"QEMU job {job_id} failed",
                        }
                    )
                    s.settimeout(1)
                    s.recv(1024)
                    s.send(json.dumps({"execute": "query-jobs"}).encode("utf-8"))
                    print(s.recv(1024).decode("utf-8"))
                    raise RuntimeError(f"QEMU job {job_id} failed")
                if data.get("status") == "concluded" and data.get("id") == job_id:
                    concluded = True
                    break
        if concluded:
            time.sleep(0.3)
            break


def testbed_crash_check(i: int, log_offset: int, target_name: str) -> Tuple[bool, int]:
    crash_signs = (
        "Call Trace:",
        "call trace:",
        "RIP:",
        "Code:",
        "Badness",
        "WARNING:",
        "Warn",
        "BUG",
        "===========",
        "Oops",
        "stall",
        "Stall",
        "!!!",
    )
    if path.exists(f"vm-{i}.log"):
        with open(f"vm-{i}.log") as f:
            f.seek(log_offset)
            while line := f.readline():
                log_offset = f.tell()
                if any(sign in line for sign in crash_signs):
                    logger.info(
                        {
                            "type": "crash",
                            "vm": i,
                            "target": target_name,
                            "line": line,
                        }
                    )
                    return True, log_offset
            return False, log_offset
    logger.error({"type": "testbed", "vm": i, "message": f"vm-{i}.log not found"})
    raise FileNotFoundError(f"vm-{i}.log not found: {log_offset}")


def compile(parallel: int, source_files_glob: str, out_dir: str) -> Tuple[str]:
    source_files = glob.glob(source_files_glob)
    out_files = tuple(f.split("/")[-1].replace(".c", "") for f in source_files)
    sh(f"mkdir -p {out_dir}")
    with concurrent.futures.ThreadPoolExecutor(max_workers=parallel) as executor:
        for source_file in source_files:
            out_file = source_file.split("/")[-1].replace(".c", "")
            if (
                path.exists(f"{out_dir}/{out_file}")
                and os.stat(f"{out_dir}/{out_file}").st_mtime
                > os.stat(source_file).st_mtime
            ):
                continue
            executor.submit(
                shdocker,
                f"gcc -I/root/driver/include -o /root/{out_dir}/{out_file} -O3 /root/{source_file}",
            )
    return out_files


def save_coverage_files(i: int, target_name: str):
    rawcovfile = find_available_name(
        f"workspace/out/target-{target_name}/{target_name}", "raw.cov"
    )
    sh(f"cp workspace/out/vm-{i}/{target_name}.raw.cov {rawcovfile}")
    if ENABLE_SIGNAL:
        rawsignalfile = find_available_name(
            f"workspace/out/target-{target_name}/{target_name}", "raw.sig"
        )
        sh(f"cp workspace/out/vm-{i}/{target_name}.raw.sig {rawsignalfile}")


def get_input_dir(target_name: str) -> str:
    input_dirs = (
        f"workspace/inp/target-{target_name}",
        "workspace/inp/shared",
        "workspace/inp/init",
    )
    return next((d for d in input_dirs if path.exists(d)), "workspace/inp/init")


def fuzz_one_impl(i: int, target_name: str, pool: KnitAFLThreadPool):
    port = pool.get_ssh_port(i)
    log_offset = 0
    with open(f"vm-{i}.log") as f:
        f.read()
        log_offset = f.tell()
    input_dir = get_input_dir(target_name)
    afl_fuzz = f"AFL_KEEP_TIMEOUTS=1 AFL_AUTORESUME=1 /root/workspace/bin/afl-fuzz -M target-{target_name} -t 10000 -i /root/{input_dir} -o /root/workspace/out -- /root/workspace/bin/fuzzdriver -d"
    if DEBUG:
        afl_fuzz = f"mkdir -p /root/workspace/out/target-{target_name} && strace /root/workspace/bin/fuzzdriver -d"
    if NO_MUTATE:
        afl_fuzz = (
            "AFL_CUSTOM_MUTATOR_ONLY=1 AFL_CUSTOM_MUTATOR_LIBRARY=/root/workspace/lib/libnomutate.so "
            + afl_fuzz
        )
    if ENABLE_SIGNAL:
        afl_fuzz += " -s"
    afl_fuzz += f" -t /root/workspace/targets/{target_name}"
    logger.info({"type": "fuzz_start", "vm": i, "target": target_name})
    p = sshbg(port, afl_fuzz)
    time_start = time.time()
    time_limit = PROGRAM_TIME_LIMIT
    last_update = time_start
    last_cov_logging = time_start
    last_cov = 0
    execs = 0
    pool.wait_signal(10)
    while p.poll() is None:
        if pool.wait_signal(5):
            kill(p)
            return
        if logger.isEnabledFor(logging.DEBUG):
            err = p.stderr.read().decode("utf-8") if p.stderr else ""
            lines = err.split("\n")
            for line in lines:
                if not line.startswith("clock_nanosleep") and not line.startswith(
                    "wait4"
                ):
                    logger.debug(
                        {"type": "strace", "vm": i, "target": target_name, "line": line}
                    )
        testbed_crashed, log_offset = testbed_crash_check(i, log_offset, target_name)
        if testbed_crashed:
            save_coverage_files(i, target_name)
            save_crash(i, target_name)
            log_offset = run_testbed(i, target_name, pool)
            port = pool.get_ssh_port(i)
            p = sshbg(port, afl_fuzz)
            continue
        try:
            cov = int(
                sh(f"wc -l workspace/out/vm-{i}/{target_name}.raw.cov").split()[0]
            )
            execs = int(
                sh(f"grep '^execs_done' workspace/out/target-{target_name}/fuzzer_stats")
                .split()[2]
            )
        except Exception:
            pass
        if time.time() - time_start > time_limit:
            # Exceed time limit
            logger.info(
                {
                    "type": "fuzz_exit",
                    "vm": i,
                    "target": target_name,
                    "reason": "time_limit",
                    "time": time.time() - time_start,
                    "coverage": cov,
                    "execs": execs,
                }
            )
            break
        if cov > last_cov:
            last_update = time.time()
            if cov - last_cov > 200 and last_update - time_start > 5 * 60:
                save_as_seed(i, target_name)
                if cov - last_cov > 1000:
                    save_as_shared_seed(i, target_name)
            if time.time() - time_start > time_limit - 6 * 60:
                # Extend time limit if coverage is increasing and close to time limit
                if cov - last_cov > 100:
                    time_limit += 5 * 60
                else:
                    time_limit += 3 * 60
            last_cov = cov
            if last_update - last_cov_logging > 60:
                # Log coverage every 60 seconds
                last_cov_logging = last_update
                logger.info(
                    {
                        "type": "coverage",
                        "target": target_name,
                        "coverage": cov,
                        "execs": execs,
                    }
                )
                # Put the single run timer check here to avoid
                # too many exceptions happening in a short time
                if pool.end_time < time.time() and not pool.is_shutdown():
                    save_coverage_files(i, target_name)
                    sh(f"rm workspace/out/vm-{i}/{target_name}.raw.cov")
                    raise SingleRunTimerReached
        elif time.time() - last_update > 10 * 60:
            # No coverage increase in 10 minutes
            logger.info(
                {
                    "type": "fuzz_exit",
                    "vm": i,
                    "target": target_name,
                    "reason": "no_coverage_increase",
                    "time": time.time() - time_start,
                    "coverage": cov,
                    "execs": execs,
                }
            )
            break
    testbed_crashed, log_offset = testbed_crash_check(i, log_offset, target_name)
    if testbed_crashed:
        save_crash(i, target_name)
    if p.poll() is not None and p.returncode != 0:
        out, _ = p.communicate()
        out = out.decode("utf-8")
        error_seek = out.find("[-]")
        if error_seek != -1:
            out = out[error_seek:]
        if len(out) > 8192:
            out = "[Output truncated]\n" + out[-8192:]
        logger.warning(
            {
                "type": "fuzz_exit",
                "vm": i,
                "target": target_name,
                "reason": "afl_crash",
                "returncode": p.returncode,
                "stdout": out,
                "time": time.time() - time_start,
            }
        )
    kill(p)
    if path.exists(f"workspace/out/target-{target_name}") and path.exists(
        f"workspace/out/vm-{i}/{target_name}.raw.cov"
    ):
        save_coverage_files(i, target_name)
        sh(f"rm workspace/out/vm-{i}/{target_name}.raw.cov")
    else:
        logger.error(
            {
                "type": "fuzz_exit",
                "vm": i,
                "target": target_name,
                "reason": "afl_crash_immediately",
            }
        )


def save_as_seed(i: int, target_name: str, current_time: Optional[str] = None):
    if current_time is None:
        current_time = time.strftime("%Y-%m-%d-%H:%M:%S", time.localtime())
    sh(f"mkdir -p workspace/inp/target-{target_name}")
    sh(
        f"cp workspace/out/target-{target_name}/.cur_input workspace/inp/target-{target_name}/{current_time}.txt"
    )


def save_as_shared_seed(i: int, target_name: str, current_time: Optional[str] = None):
    if current_time is None:
        current_time = time.strftime("%Y-%m-%d-%H:%M:%S", time.localtime())
    sh("mkdir -p workspace/inp/shared")
    sh(
        f"cp workspace/out/target-{target_name}/.cur_input workspace/inp/shared/{target_name}-{current_time}.txt"
    )


def save_crash(i: int, target_name: str):
    current_time = time.strftime("%Y-%m-%d-%H:%M:%S", time.localtime())
    # Sleep for 2 second to allow the kernel to write the crash log
    time.sleep(2)
    if path.getsize(f"vm-{i}.log") > 800 * 1024:
        sh(
            f"head -n 2000 vm-{i}.log > workspace/out/target-{target_name}/{current_time}.crash"
        )
        sh(
            f"echo 'KnitAFL: Suppress Partial Log' >> workspace/out/target-{target_name}/{current_time}.crash"
        )
        sh(
            f"tail -n 3000 vm-{i}.log >> workspace/out/target-{target_name}/{current_time}.crash"
        )
    else:
        sh(f"cp vm-{i}.log workspace/out/target-{target_name}/{current_time}.crash")
    sh(
        f"cp workspace/out/target-{target_name}/.cur_input workspace/out/target-{target_name}/{current_time}.input"
    )
    if path.exists(f"workspace/inp/target-{target_name}"):
        # It means at least one working input exists
        save_as_seed(i, target_name, current_time)


def fuzz_one(target_name: str, pool: KnitAFLThreadPool):
    if pool.is_shutdown():
        return
    try:
        i = pool.get()
        while i is None:
            # This should not happen
            logger.error(
                {
                    "type": "testbed",
                    "vm": None,
                    "message": "No available testbed: wait",
                }
            )
            time.sleep(10)
            i = pool.get()
            if i is not None:
                logger.info(
                    {"type": "testbed", "vm": i, "message": "Testbed available"}
                )
        time.sleep(random.randint(0, pool.parallel) / 10)
        run_testbed(i, target_name, pool)
        if pool.is_shutdown():
            return
        fuzz_one_impl(i, target_name, pool)
    finally:
        pool.unset(i)


def is_tmpfs(path: str) -> bool:
    path = os.path.abspath(path)
    with open("/proc/mounts", "r") as f:
        mounts = f.readlines()
    mount_point = "/"
    fs_type = None
    for line in mounts:
        parts = line.split()
        if len(parts) < 3:
            continue
        mp, fstype = parts[1], parts[2]
        if path.startswith(mp) and len(mp) > len(mount_point):
            mount_point = mp
            fs_type = fstype
    return fs_type == "tmpfs"


def get_free_memory() -> int:
    with open("/proc/meminfo", "r") as f:
        lines = f.readlines()
    for line in lines:
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024  # Convert kB to bytes
    return 0


def setup_temp():
    global temp_dir
    if path.exists(temp_dir):
        sh(f"rm -rf {temp_dir}")
    # 2GB for images, snapshots and others
    needed = 2 * PARALLEL * 1024 * 1024 * 1024
    candidates = ("/dev/shm", "/tmp")
    for candidate in candidates:
        if path.exists(candidate):
            result = os.statvfs(candidate)
            if is_tmpfs(candidate) and get_free_memory() < 2 * needed:
                # Need 2GB extra for VM runtime in RAM
                continue
            if result.f_bavail * result.f_frsize > needed:
                temp_dir = tempfile.mkdtemp(prefix="knitafl-", dir=candidate)
                atexit.register(lambda: shutil.rmtree(temp_dir, ignore_errors=True))
                return
    raise RuntimeError("Not enough space left in /dev/shm and /tmp.")


def kill_vm_by_pidfile(vm_id):
    if check_pid_file(f"vm-{vm_id}.pid"):
        sh(f"kill $(cat vm-{vm_id}.pid) || true")
        time.sleep(0.01)
    if path.exists(f"vm-{vm_id}.pid"):
        sh(f"rm vm-{vm_id}.pid || true")


def overall_coverage_loop(pool: KnitAFLThreadPool):
    max_cov = 0
    max_sig = 0
    while True:
        if pool.wait_signal(60):
            logger.info({"type": "overall_coverage", "count": max_cov})
            if ENABLE_SIGNAL:
                logger.info({"type": "overall_signal", "count": max_sig})
            pool.shutdown_ok()
            return
        try:
            cov, sig = overall_coverage(pool)
        except Exception as e:
            logger.error(
                {
                    "type": "overall_loop_error",
                    "message": "failed to calculate overall coverage",
                    "error": str(e),
                }
            )
            continue
        if cov > max_cov:
            max_cov = cov
            logger.info({"type": "overall_coverage", "count": cov})
        if ENABLE_SIGNAL and sig > max_sig:
            max_sig = sig
            logger.info({"type": "overall_signal", "count": sig})


def overall_coverage(pool: KnitAFLThreadPool) -> Tuple[int, int]:
    coverage_map = dict()
    signal_map = dict()
    need_rerun = True
    while need_rerun:
        need_rerun = False
        for file in get_raw_coverage_files():
            try:
                if pool.is_shutdown():
                    return -1, -1
                with open(file) as f:
                    lines = f.readlines()
            except Exception:
                need_rerun = True
                break
            for line in lines:
                line = line.strip()
                if line in coverage_map:
                    coverage_map[line] += 1
                else:
                    coverage_map[line] = 1
        if ENABLE_SIGNAL:
            for file in get_raw_signal_files():
                try:
                    if pool.is_shutdown():
                        return -1, -1
                    with open(file) as f:
                        lines = f.readlines()
                except Exception:
                    need_rerun = True
                    break
                for line in lines:
                    line = line.strip()
                    if line in signal_map:
                        signal_map[line] += 1
                    else:
                        signal_map[line] = 1
    with open(f"{temp_dir}/overall.raw.cov", "w") as f:
        for k in coverage_map:
            f.write(f"{k}\n")
    with open(f"{temp_dir}/overall.sig", "w") as f:
        for k in signal_map:
            f.write(f"{k}\n")
    if pool.is_shutdown():
        return -1, -1
    # https://github.com/google/syzkaller/blob/master/docs/linux/coverage.md#addr2line
    sh(
        f"cat {temp_dir}/overall.raw.cov | addr2line -i -e linux/vmlinux > {temp_dir}/overall.cov"
    )
    if pool.is_shutdown():
        return -1, -1
    coverage_map = dict()
    with open(f"{temp_dir}/overall.cov") as f:
        lines = f.readlines()
    for line in lines:
        line = line.strip()
        if line in coverage_map:
            coverage_map[line] += 1
        else:
            coverage_map[line] = 1
    with open(f"{temp_dir}/overall.cov", "w") as f:
        f.truncate(0)
        for k in coverage_map:
            f.write(f"{k}\n")
    return len(coverage_map), len(signal_map)


def store_results(run_index: int):
    cov, sig = overall_coverage(KnitAFLThreadPool(1))
    print(f"Overall coverage: {cov}, {sig}")
    store_dir = f"workspace/results/{run_index}"
    sh(f"mkdir -p {store_dir}/out")
    for target_dir in glob.glob("workspace/out/target-*"):
        dirname = target_dir.split("/")[-1]
        if path.exists(f"{target_dir}/fuzzer_stats"):
            sh(f"mkdir -p {store_dir}/out/{dirname}")
            sh(f"cp {target_dir}/fuzzer_stats {store_dir}/out/{dirname}/")
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
    try:
        with open("fuzz.log") as f:
            lines = f.readlines()
            for line in lines:
                if '"type": "crash"' in line:
                    log = json.loads(line)
                    target = log["log"]["target"]
                    sh(f"mkdir -p {store_dir}/{target}")
                    sh(
                        f"cp workspace/out/target-{target}/*.crash {store_dir}/{target}",
                        timeout=360,
                    )
                    sh(
                        f"cp workspace/out/target-{target}/*.input {store_dir}/{target}",
                        timeout=360,
                    )
    except KeyboardInterrupt:
        print("KeyboardInterrupt: Skip crash processing")
    sh(f"cp fuzz.log {store_dir}/fuzz.log")
    sh(f"cp {temp_dir}/overall.raw.cov {store_dir}/overall.raw.cov")
    sh(f"cp {temp_dir}/overall.cov {store_dir}/overall.cov")
    sh(f"cp {temp_dir}/overall.sig {store_dir}/overall.sig")


def pre_cleanup_workspace():
    sh("rm -rf workspace/out/.affinity_lock")
    sh("rm -rf workspace/out/vm-*")


def post_cleanup_workspace():
    if path.exists("workspace/inp/shared"):
        sh("mkdir -p workspace/keep")
        sh("cp workspace/inp/shared/* workspace/keep/")
        sh("rm -rf workspace/inp/shared")
    sh("rm -rf workspace/inp/target-*")
    sh("rm -rf workspace/out/.affinity_lock")
    sh("rm -rf workspace/out/vm-*")
    sh("rm -rf workspace/out/target-*")


def shuffle(tpl: tuple) -> tuple:
    lst = list(tpl)
    random.shuffle(lst)
    return tuple(lst)


class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps(
            {
                "level": record.levelname,
                "time": self.formatTime(record),
                "log": record.msg,
            }
        )


def single_run(run_index: int):
    try:
        setup_temp()
        _, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        if hard < PARALLEL * 8192:
            print("Aborting: Increase open file limit to at least", PARALLEL * 8192)
            exit(1)
        # https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#Process%20Properties
        resource.setrlimit(resource.RLIMIT_NOFILE, (PARALLEL * 8192, hard))
        if path.exists("fuzz.log"):
            old_log = find_available_name("fuzz", "log")
            os.rename("fuzz.log", old_log)
        handler = logging.FileHandler("fuzz.log", mode="w")
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(LOG_LEVEL)
        logger.info({"type": "commit", "commit": sh("git rev-parse HEAD")})
        logger.info(
            {
                "type": "config",
                "parallel": PARALLEL,
                "log_level": LOG_LEVEL,
                "debug": DEBUG,
                "enable_snapshot": ENABLE_SNAPSHOT,
                "enable_signal": ENABLE_SIGNAL,
                "enable_remote": ENABLE_REMOTE,
                "no_mutate": NO_MUTATE,
                "time_limit": PROGRAM_TIME_LIMIT,
                "runs": RUNS,
            }
        )
        logger.info({"type": "temp_dir", "path": temp_dir})
        prepare(PARALLEL)
        target_files = compile(PARALLEL, "target_source_files/*.c", "workspace/targets")
        if len(target_files) == 0:
            raise RuntimeError("No target files found in target_source_files/*.c")
        # To be safe, we shuffle the target files to make sure all domains are covered almost equally
        # Because threadpool submit does not provide the guarantee that tasks are executed out of order
        target_files = shuffle(target_files)
        compile(PARALLEL, "peer_source_files/*.c", "workspace/peers")
        logger.info({"type": "target_count", "count": len(target_files)})
        control_pool = KnitAFLThreadPool(PARALLEL)
        pre_cleanup_workspace()
        threading.Thread(
            target=overall_coverage_loop, args=(control_pool,), daemon=True
        ).start()
        with concurrent.futures.ThreadPoolExecutor(max_workers=PARALLEL) as executor:
            tasks: set[concurrent.futures.Future] = set()
            while not control_pool.is_shutdown():
                try:
                    if len(tasks) < PARALLEL:
                        for target_file in target_files:
                            task = executor.submit(
                                fuzz_one,
                                target_file,
                                control_pool,
                            )
                            tasks.add(task)
                        logger.info(
                            {
                                "type": "scheduler",
                                "message": "A new batch of fuzzing tasks has been submitted",
                            }
                        )

                    done_futures, tasks = concurrent.futures.wait(
                        tasks,
                        timeout=300,
                        return_when=concurrent.futures.FIRST_EXCEPTION,
                    )
                    for future in done_futures:
                        future.result()
                except SingleRunTimerReached:
                    print("Single run time limit reached")
                    control_pool.shutdown()
                    control_pool.wait_shutdown_ok()
                except KeyboardInterrupt:
                    print("\nKeyboardInterrupt: Shutting down...")
                    control_pool.shutdown()
                    control_pool.wait_shutdown_ok()
                    raise KeyboardInterrupt
                except Exception as e:
                    from traceback import print_exception

                    print_exception(type(e), e, e.__traceback__)
                finally:
                    if control_pool.is_shutdown():
                        for task in tasks:
                            task.cancel()
                        print(f"Cleaning up Run {run_index}...")
                        for vm_id in range(PARALLEL):
                            kill_vm_by_pidfile(vm_id)
                        store_results(run_index)
    finally:
        time.sleep(0.1)
        post_cleanup_workspace()
        if path.exists(temp_dir):
            sh(f"rm -rf {temp_dir}")
        print(f"Run {run_index} complete.")


def taskset():
    start = PARALLEL * 2 * INSTANCE
    end = start + PARALLEL * 2
    expected_cpus = set(range(start, end))
    os.sched_setaffinity(0, expected_cpus)
    actual_cpus = os.sched_getaffinity(0)
    if actual_cpus != expected_cpus:
        raise RuntimeError(
            f"Failed to set CPU affinity to {start}-{end - 1}. "
            f"Actual CPUs: {actual_cpus}"
        )
    print(f"Setting CPU affinity to {start}-{end - 1}")


def main():
    fuzzer_lock = pathlib.Path(".lock")
    if fuzzer_lock.exists():
        return
    fuzzer_lock.write_text(str(os.getpid()))
    atexit.register(lambda: fuzzer_lock.unlink(missing_ok=True))
    taskset()
    try:
        for run in range(1, RUNS + 1):
            print(f"Run {run}/{RUNS}")
            single_run(run)
            time.sleep(20)
    except KeyboardInterrupt:
        print("KeyboardInterrupt: Exiting...")


if __name__ == "__main__":
    main()
