/*
<BSD License>
Copyright (c) 2015-2017 Cloudflare, Inc. All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are
met:

* Redistributions of source code must retain the above copyright
notice, this list of conditions and the following disclaimer.
* Redistributions in binary form must reproduce the above
copyright notice, this list of conditions and the following disclaimer
in the documentation and/or other materials provided with the
distribution.
* Neither the name of the Cloudflare, Inc. nor the names of its
contributors may be used to endorse or promote products derived from
this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
"AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR
A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT
HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

Original location:
https://github.com/cloudflare/cloudflare-blog/blob/master/2019-07-kernel-fuzzing/src/fuzznetlink.c

Adapted by knitfuzz authors.
*/

#define _GNU_SOURCE
#include <fcntl.h>
#include <getopt.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <unistd.h>

#include "common.h"

struct state {
    int one_run;
    int verbose;
    int dump;
    int no_kcov;
    int signal;
    char* user_dmesg;
    char* target;
};

static void usage(const char* command) {
    fprintf(stderr,
            "Usage:\n"
            "\n"
            "    %s [options]\n"
            "\n"
            "Options:\n"
            "\n"
            "  -v --verbose       Print stuff to stderr\n"
            "  -r --one-run       Exit after first data read\n"
            "  -d --dump          Dump KCOV offsets\n"
            "  -k --no-kcov       Don't attempt to run KCOV\n"
            "  -s --signal        Enable signal (edge) coverage\n"
            "  -t --target=FILE   Target binary to fuzz\n"
            "\n",
            command);
}

int main(int argc, char** argv) {
    static struct option long_options[] = {{"verbose", no_argument, 0, 'v'},
                                           {"one-run", no_argument, 0, 'r'},
                                           {"dump", no_argument, 0, 'd'},
                                           {"help", no_argument, 0, 'h'},
                                           {"no-kcov", no_argument, 0, 'k'},
                                           {"signal", no_argument, 0, 's'},
                                           {"target", required_argument, 0, 't'},
                                           {NULL, 0, 0, 0}};

    const char* optstring = optstring_from_long_options(long_options);

    struct state* state = calloc(1, sizeof(struct state));

    optind = 1;
    while (1) {
        int option_index = 0;
        int arg = getopt_long(argc, argv, optstring, long_options, &option_index);
        if (arg == -1) {
            break;
        }

        switch (arg) {
        case 0:
            fprintf(stderr, "Unknown option: %s", argv[optind]);
            exit(-1);
            break;
        case 'h':
            usage(argv[0]);
            exit(0);
            break;
        case '?':
            exit(-1);
            break;
        case 'v':
            state->verbose++;
            break;
        case 'r':
            state->one_run++;
            break;
        case 'd':
            state->dump++;
            break;
        case 'k':
            state->no_kcov++;
            break;
        case 's':
            state->signal++;
            break;
        case 't':
            state->target = optarg;
            break;
        default:
            fprintf(stderr, "Unknown option %c: %s\n", arg, argv[optind]);
            exit(-1);
        }
    }

    uint32_t fake_child_pid = fork();
    if (fake_child_pid < 0) {
        PFATAL("fork()");
    } else if (fake_child_pid == 0) {
        exit(0);
    }

    struct forksrv* forksrv = forksrv_new();
    forksrv_welcome(forksrv);
    uint8_t* afl_area_ptr = forksrv_area_ptr(forksrv);

    struct kcov* kcov = NULL;
    uint64_t* kcov_cover_buf = NULL;
    if (state->no_kcov == 0) {
        kcov = kcov_new();
        kcov_cover_buf = kcov_cover(kcov);
    }

    if (state->verbose) {
        fprintf(stderr, "[.] Starting v=%d r=%d\n", state->verbose, state->one_run);
    }

    /* Read on dmesg /dev/kmsg for crashes. */
    int dmesg_fs = -1;
    dmesg_fs = open("/dev/kmsg", O_RDONLY | O_NONBLOCK);
    if (dmesg_fs < 0) {
        PFATAL("open(/dev/kmsg)");
    }
    lseek(dmesg_fs, 0, SEEK_END);

    int vmid_f = open("/etc/vm.id", O_RDONLY);
    if (vmid_f < 0) {
        PFATAL("open(/etc/vm.id)");
    }
    char vmid_buffer[16];
    int r = read(vmid_f, vmid_buffer, sizeof(vmid_buffer));
    if (r < 0) {
        PFATAL("read(/etc/vm.id)");
    }
    if (r == 0) {
        PFATAL("read(/etc/vm.id) empty");
    }
    close(vmid_f);

    char coverfile_base_path[64] = "/root/workspace/out/vm-";
    // remove newline
    strncat(coverfile_base_path, vmid_buffer, r - 1);
    strcat(coverfile_base_path, "/");
    strcat(coverfile_base_path, state->target + 24);
    char coverfile_path[64];
    strcpy(coverfile_path, coverfile_base_path);
    strcat(coverfile_path, ".raw.cov");

    // Use the network namespace "fuzz"
    int netns = netns_get_from_name("fuzz");
    if (netns != -1) {
        netns_use(netns);
    }

    struct cov_writer* cov_w = cw_new(coverfile_path);

    struct cov_writer* sig_w = NULL;
    if (state->signal) {
        char sigfile_path[64];
        strcpy(sigfile_path, coverfile_base_path);
        strcat(sigfile_path, ".raw.sig");
        sig_w = cw_new(sigfile_path);
    }

    int s = socket(AF_UNIX, SOCK_STREAM, 0);

    struct sockaddr_un addr;
    memset(&addr, 0, sizeof(addr));
    addr.sun_family = AF_UNIX;
    strcpy(addr.sun_path, "/tmp/dummy.sock");
    if (s >= 0) {
        int e = connect(s, (struct sockaddr*)&addr, sizeof(addr));
        if (e < 0) {
            close(s);
            s = -1;
        }
    }

    /* MAIN LOOP */
    while (1) {
        /* Convince AFL we started a child. */
        forksrv_cycle(forksrv, fake_child_pid);

        int kcov_len = 0;

        int target_pid = fork();
        if (unlikely(target_pid < 0)) {
            PFATAL("fork()");
        } else if (target_pid == 0) {
            // Close cov writer in the child to avoid messing up the file
            cw_close(cov_w);
            if (state->signal) {
                cw_close(sig_w);
            }
            close(STDOUT_FILENO);
            close(STDERR_FILENO);
            open("/dev/null", O_WRONLY);
            open("/dev/null", O_WRONLY);
            /* START coverage collection on the current task. */
            // Enable KCOV again in the child
            // https://docs.kernel.org/dev-tools/kcov.html
            if (likely(kcov)) {
                kcov_enable(kcov);
            }
            char* args[] = {state->target, NULL};
            execvp(args[0], args);
            PFATAL("execvp(%s)", state->target);
        }

        if (likely(s >= 0)) {
            write(s, &target_pid, sizeof(target_pid));
        }

        int cnt = 0;
        int status;
        do {
            // poll for 0.001 seconds
            usleep(1000);

            int w = waitpid(target_pid, &status, WNOHANG);
            if (unlikely(w == -1)) {
                PFATAL("waitpid()");
            }
            if (w) {
                if (WIFEXITED(status) || WIFSIGNALED(status)) {
                    break;
                }
            }
        } while (cnt++ < 500);

        // Timeout after 0.5 seconds
        if (!WIFEXITED(status)) {
            kill(target_pid, SIGKILL);
        }

        /* STOP coverage */
        if (likely(kcov)) {
            kcov_len = kcov_disable(kcov);
        }

        /* Read recorded %rip */
        int i;
        uint64_t afl_prev_loc = 0;
        uint64_t prev_loc = 0;
        for (i = 0; i < kcov_len; i++) {
            uint64_t current_loc = kcov_cover_buf[i + 1];
            uint64_t hash = hsiphash_static(&current_loc, sizeof(uint64_t));
            uint64_t mixed = (hash & 0xffff) ^ afl_prev_loc;
            afl_prev_loc = (hash & 0xffff) >> 1;
            uint64_t edge_id = hash ^ prev_loc;
            prev_loc = hash >> 1;

            uint8_t* s = &afl_area_ptr[mixed];
            int r = __builtin_add_overflow(*s, 1, s);
            if (r) {
                /* Boxing. AFL is fine with overflows,
                 * but we can be better. Drop down to
                 * 128 on overflow. */
                *s = 128;
            }

            if (likely(state->dump)) {
                cw_write(cov_w, current_loc);
                if (state->signal) {
                    cw_write(sig_w, edge_id);
                }
            }
        }

        if (unlikely(state->verbose)) {
            fprintf(stderr, "[.] %d measurements\n", kcov_len);
        }

        char cbuf[8192];

        while (1) {
            // /dev/kmsg gives us one line per read
            int r = read(dmesg_fs, cbuf, sizeof(cbuf) - 1);
            if (r <= 0) {
                break;
            }

            cbuf[r] = '\x00';
            if (unlikely(is_crash(cbuf))) {
                // Sleep for 10 seconds so that outside manager can read the dmesg
                sleep(10);
            }
        }
        // drain the stdin
        while (1) {
            int r = read(STDIN_FILENO, cbuf, sizeof(cbuf));
            if (r <= 0) {
                break;
            }
        }

        // Always no crash.
        // Crashes are handled by the external manager outside the vm.
        forksrv_status(forksrv, 0);

        if (unlikely(state->one_run)) {
            break;
        }
    }

    if (s >= 0) {
        close(s);
    }

    cw_free(cov_w);
    if (state->signal) {
        cw_free(sig_w);
    }

    if (netns != -1) {
        close(netns);
    }

    forksrv_free(forksrv);
    if (kcov) {
        kcov_free(kcov);
    }
    return 0;
}
