# KnitAFL

This project aims to utilize AFL to fuzz the network stack in kernel.

## Prerequisites

Dependencies name may vary depending on the distribution you are using. Consult your distribution's package list for the exact names.

## Linux Dependencies

- `bc`
- `flex`
- `bison`
- `openssl`
- `elfutils`
- `ncurses`

## Project Dependencies

- `git`
- `wget`
- `binutils` (for `addr2line`)
- `Docker` or `Podman`
- `QEMU >= 6.0.0`
- `sudo` (for creating rootfs. after creating rootfs, you can run without sudo)
- `meson`
- `ninja`
- `make`
- `gcc`
- `g++`
- `python3 >= 3.12`
- `go >= 1.23.1`
- `debootstrap`

# Usage

## Sample config

Create a config file called `config.toml` in the root directory of the project.

```toml
log_level = "INFO"
enable_snapshot = true
enable_remote = true
no_mutate = false
enable_signal = true
runs = 3
program_time_limit = 900
single_run_time_limit = 86400
```

## Run on a machine with sudo access:

Make sure you have sudo access, before running commands below,
otherwise you cannot create a rootfs or clean up vm's rootfs.

```bash
# Create testbed
make testbed
```

```bash
# Run the fuzzing
# PARALLEL < min(cpu core count / 2, memory size in GB / 5)
PARALLEL=64 python run.py
```

> `run.py` only uses python standard library, so you don't need to install any third-party python packages.

```bash
# Clean up the VM testbed
make clean
```

## Run on another machine without sudo access:

First, create a rootfs on a machine with sudo access:

```bash
make image
```

Export the rootfs to a tarball:

```bash
make image/context/knitafl-rootfs.tar.gz
```

Copy the image and tarball to the machine without sudo access:

```bash
rsync -avtpc --progress --exclude image/$(cat image/release).img --exclude workspace  ./ <username>@<machine>:~/knitafl/
```

Then, follow the steps on the machine with sudo access to run the fuzzing.

## Use custom addr2line to speed up fuzzing

It has been reported that `addr2line` can run very slowly in several issues ([flamegraph-rs/flamegraph#74](https://github.com/flamegraph-rs/flamegraph/issues/74), [flamegraph-rs/flamegraph#199](https://github.com/flamegraph-rs/flamegraph/issues/199), [flamegraph-rs/flamegraph#294][https://github.com/flamegraph-rs/flamegraph/issues/294]). One solution is to use [gimli-rs/addr2line](https://github.com/gimli-rs/addr2line) instead of the system `addr2line` binary. You can follow the steps below to set it up:

```bash
cargo install addr2line --features=bin
```
