import asyncio
import os
import random
import string
import subprocess
import tempfile
from collections.abc import Iterable
from contextlib import contextmanager

from knitsock.clangd_fetcher import install_latest
from knitsock.clangd_wrapper import clangd_get_diagnostics
from knitsock.utils import get_project_root

helper_path = os.path.join(get_project_root(), "helper")


@contextmanager
def cd(path):
    """@private"""
    old_cwd = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old_cwd)


def sh(command, input: bytes | None = None):
    """@private"""
    try:
        if isinstance(command, list):
            command = " ".join(command)
        return 0, (
            subprocess.check_output(
                command, shell=True, stderr=subprocess.STDOUT, input=input
            )
            .decode("utf-8")
            .rstrip()
        )
    except subprocess.CalledProcessError as e:
        return e.returncode, e.output.decode("utf-8").rstrip()


def gcc(source: bytes | str, target: str):
    """@private"""
    if isinstance(source, str):
        source = source.encode("utf-8")
    return sh(f"gcc -I{helper_path} -pedantic-errors -x c -o {target} -", input=source)


def clang(source: bytes | str, target: str):
    """@private"""
    if isinstance(source, str):
        source = source.encode("utf-8")
    return sh(f"clang -I{helper_path} -x c -o {target} -", input=source)


async def clangd(source: str):
    clangd_exe = install_latest()
    gen = clangd_get_diagnostics(clangd_exe, source, helper_path)
    final_code = 0
    message = ""
    async for code, content in gen:
        if code == 1:
            final_code = 1
        if content != "":
            message += content + "\n"
    return final_code, message


def call_verifier(source: str, tmp_dir: str, functions: Iterable[str] | None = None):
    if functions is None:
        return 0, ""
    container = f"docker run --rm --hostname=call-verifier -v {tmp_dir}:/host -v {helper_path}:/helper -w /call-verifier call-verifier:llvm-13 "
    os.mkdir(f"{tmp_dir}/inputs")
    with open(f"{tmp_dir}/inputs/input_for_cc.c", "x") as f:
        f.write(source)
    code, message = sh(
        container
        + "/bin/clang-13 -I /helper -I /call-verifier/include -emit-llvm -c -O0 -Xclang -disable-O0-optnone /host/inputs/input_for_cc.c -o /host/inputs/input_for_cc.bc"
    )
    if code != 0:
        return code, f"Failed to compile input source to LLVM bitcode: {message}"
    missing = []
    for function in functions:
        _, message = sh(
            container
            + f"/call-verifier/build/bin/callverifier /host/inputs/input_for_cc.bc {function}"
        )
        if "yes" not in message:
            missing.append(function)
    if missing:
        return (
            1,
            f"""\
You are not following the previous requirements.
Please add missing function calls: {missing} to your generated program.
Do not declare these functions yourself. Use functions that are in the Linux C standard library.""",
        )
    return 0, ""


async def verify(
    source: str,
    functions: Iterable[str] | None = None,
):
    """@private"""
    tmp_dir = tempfile.mkdtemp(prefix="knitfuzz-out-")

    def random_name():
        return "".join(random.choices(string.ascii_lowercase, k=10))

    clangd_code, clangd_output = await clangd(source)
    # loose check
    if clangd_code != 0:
        sh(f"rm -rf {tmp_dir}")
        return clangd_code, clangd_output
    # # strict check
    # if clangd_output:
    #     sh(f"rm -rf {tmp_dir}")
    #     return 1, clangd_output
    gcc_code, gcc_output = gcc(source, f"{tmp_dir}/{random_name()}")
    if gcc_code != 0:
        if "undefined reference to" in gcc_output and "fuzz" in gcc_output:
            gcc_output += '\nPlease add #include "fuzz.h" in your code.'
        sh(f"rm -rf {tmp_dir}")
        return gcc_code, gcc_output
    clang_code, clang_output = clang(source, f"{tmp_dir}/{random_name()}")
    if clang_code != 0:
        if "undefined reference to" in gcc_output and "fuzz" in gcc_output:
            clang_output += '\nPlease add #include "fuzz.h" in your code.'
        sh(f"rm -rf {tmp_dir}")
        return clang_code, clang_output
    call_verifier_code, call_verifier_output = call_verifier(source, tmp_dir, functions)
    if call_verifier_code != 0:
        sh(f"rm -rf {tmp_dir}")
        return call_verifier_code, call_verifier_output
    sh(f"rm -rf {tmp_dir}")
    return 0, ""


async def main():
    code, output = await verify(
        r"""
#define _GNU_SOURCE
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <stdlib.h>
#include <fcntl.h>
#include <stddef.h>
#include "fuzz.h"

static const int socket_types[] = {
    SOCK_STREAM,
    SOCK_DGRAM,
    SOCK_SEQPACKET,
    SOCK_RAW,
#ifdef SOCK_RDM
    SOCK_RDM,
#endif
};

static const char *socket_type_name(int t) {
    switch(t) {
        case SOCK_STREAM: return "SOCK_STREAM";
        case SOCK_DGRAM: return "SOCK_DGRAM";
        case SOCK_SEQPACKET: return "SOCK_SEQPACKET";
        case SOCK_RAW: return "SOCK_RAW";
#ifdef SOCK_RDM
        case SOCK_RDM: return "SOCK_RDM";
#endif
        default: return "UNKNOWN";
    }
}

// Prepare sockaddr_un fixed abstract namespace name.
// No fuzzing here to avoid filesystem issues.
static void prepare_sockaddr_un(struct sockaddr_un *addr) {
    memset(addr, 0, sizeof(*addr));
    addr->sun_family = AF_UNIX;
    // Fixed abstract socket name (no randomization)
    // Abstract namespace indicated by leading '\0' byte
    // must be unique to avoid collision but fixed here for stability
    const char fixed_name[] = "\0af_unix_fixed_socket";
    memcpy(addr->sun_path, fixed_name, sizeof(fixed_name));
}

// Helper to dump buffer as hex for setsockopt option data output
static void hexdump(const void *buf, size_t len) {
    const unsigned char *p = (const unsigned char*)buf;
    for (size_t i = 0; i < len; i++) {
        printf("%02x ", p[i]);
    }
}

// We limit setsockopt calls made per socket to avoid verbosity
#define SETSOCKOPT_CALLS 5

int main(void) {
    printf("Enumerating AF_UNIX socket types and testing operations\n\n");

    for (size_t i = 0; i < sizeof(socket_types)/sizeof(socket_types[0]); i++) {
        int type = socket_types[i];
        printf("=== Testing socket type %s (%d) ===\n", socket_type_name(type), type);

        int s = socket(AF_UNIX, type, 0);
        if (s == -1) {
            printf("socket(AF_UNIX, %s, 0) failed with errno=%d (%s)\n",
                   socket_type_name(type), errno, strerror(errno));
            printf("\n");
            continue;
        }
        printf("socket() succeeded: fd=%d\n", s);

        // We fuzz level and optname and also optval buffer for setsockopt
        for (int so_i = 0; so_i < SETSOCKOPT_CALLS; so_i++) {
            int fuzz_level_optname[2];
            // Fill fuzz array with provided fuzz() function
            fuzz(fuzz_level_optname, (int)sizeof(fuzz_level_optname));

            int level = fuzz_level_optname[0];
            int optname = fuzz_level_optname[1];

            // Fuzz also optval buffer up to 64 bytes but limit to 16 bytes to keep output manageable
            unsigned char optval[16];
            fuzz(optval, sizeof(optval));

            socklen_t optlen = (socklen_t)(optval[0] & 0x0F) + 1; // [1..16] length

            int so_ret = setsockopt(s, level, optname, optval, optlen);
            if (so_ret == -1) {
                printf("setsockopt(level=%d, optname=%d, optlen=%u) failed errno=%d (%s)\n",
                       level, optname, (unsigned)optlen, errno, strerror(errno));
            } else {
                printf("setsockopt(level=%d, optname=%d, optlen=%u) succeeded; data: ", 
                       level, optname, (unsigned)optlen);
                hexdump(optval, optlen);
                printf("\n");
            }
        }

        // Try setting SO_RCVBUF to a fixed safe value to avoid fuzzing here
        int rcvbuf_val = 4096;
        if (setsockopt(s, SOL_SOCKET, SO_RCVBUF, &rcvbuf_val, sizeof(rcvbuf_val)) == -1) {
            printf("setsockopt(SO_RCVBUF) failed errno=%d (%s)\n", errno, strerror(errno));
        } else {
            printf("setsockopt(SO_RCVBUF) set to %d succeeded\n", rcvbuf_val);
        }

        // getsockopt SO_RCVBUF as a sanity check
        int rcvbuf_get = 0;
        socklen_t optlen = sizeof(rcvbuf_get);
        if (getsockopt(s, SOL_SOCKET, SO_RCVBUF, &rcvbuf_get, &optlen) == -1) {
            printf("getsockopt(SO_RCVBUF) failed errno=%d (%s)\n", errno, strerror(errno));
        } else {
            printf("getsockopt(SO_RCVBUF) returned %d (optlen=%u)\n", rcvbuf_get, (unsigned)optlen);
        }

        // Prepare fixed sockaddr_un with fixed address, no fuzzing here
        struct sockaddr_un addr;
        prepare_sockaddr_un(&addr);

        // Bind length calculation for abstract namespace: family(2) + string length + 1 (leading \0 included in sun_path)
        size_t bind_len = offsetof(struct sockaddr_un, sun_path) + strlen(addr.sun_path + 1) + 2;

        if (bind(s, (struct sockaddr*)&addr, (socklen_t)bind_len) == -1) {
            printf("bind() failed errno=%d (%s)\n", errno, strerror(errno));
        } else {
            printf("bind() succeeded\n");
        }

        // getsockname() on socket to obtain bound address
        struct sockaddr_un gs_addr;
        socklen_t gs_len = sizeof(gs_addr);
        if (getsockname(s, (struct sockaddr *)&gs_addr, &gs_len) == -1) {
            printf("getsockname() failed errno=%d (%s)\n", errno, strerror(errno));
        } else {
            printf("getsockname() succeeded: family=%d, length=%u\n",
                   gs_addr.sun_family, (unsigned)gs_len);
            if (gs_addr.sun_path[0] == '\0') {
                printf("  sun_path: '@");
                for (int j=1; j<(int)sizeof(gs_addr.sun_path) && gs_addr.sun_path[j] != '\0'; j++) {
                    putchar(gs_addr.sun_path[j]);
                }
                printf("'\n");
            } else {
                printf("  sun_path: '%s'\n", gs_addr.sun_path);
            }
        }

        // Prepare a buffer and src_addr, fuzz input to buffer for recvfrom use, but src_addr length fixed
        char buf[64];
        fuzz(buf, (int)sizeof(buf));

        struct sockaddr_un src_addr;
        socklen_t src_len = sizeof(src_addr);
        memset(&src_addr, 0, sizeof(src_addr)); // zero before recvfrom

        // Set non-blocking mode to avoid recvfrom blocking
        int flags_old = fcntl(s, F_GETFL, 0);
        if (flags_old == -1) {
            printf("fcntl(F_GETFL) failed errno=%d (%s)\n", errno, strerror(errno));
        } else {
            if (fcntl(s, F_SETFL, flags_old | O_NONBLOCK) == -1) {
                printf("fcntl(F_SETFL O_NONBLOCK) failed errno=%d (%s)\n", errno, strerror(errno));
            }
        }

        ssize_t recvd = recvfrom(s, buf, sizeof(buf), 0, (struct sockaddr *)&src_addr, &src_len);
        if (recvd == -1) {
            printf("recvfrom() returned -1 errno=%d (%s)\n", errno, strerror(errno));
        } else {
            printf("recvfrom() returned %zd bytes\n", recvd);
            if (src_addr.sun_family == AF_UNIX) {
                printf("  src_addr.sun_family: AF_UNIX\n");
                if (src_addr.sun_path[0] == '\0') {
                    printf("  src_addr.sun_path: '@");
                    for (int j = 1; j < (int)sizeof(src_addr.sun_path) && src_addr.sun_path[j] != '\0'; j++) {
                        putchar(src_addr.sun_path[j]);
                    }
                    printf("'\n");
                } else {
                    printf("  src_addr.sun_path: '%s'\n", src_addr.sun_path);
                }
            } else {
                printf("  src_addr.sun_family (not AF_UNIX): %d\n", src_addr.sun_family);
            }
        }

        // Restore blocking mode if changed
        if (flags_old != -1) {
            if (fcntl(s, F_SETFL, flags_old) == -1) {
                printf("fcntl(F_SETFL restore) failed errno=%d (%s)\n", errno, strerror(errno));
            }
        }

        close(s);
        printf("\n");
    }

    printf("Testing complete.\n");
    return 0;
}
""",
        ["setsockopt"],
    )
    print(code, output)


if __name__ == "__main__":
    asyncio.run(main())
