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
https://github.com/cloudflare/cloudflare-blog/blob/master/2019-07-kernel-fuzzing/src/kcov.c
*/

#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

#include "common.h"

#define KCOV_INIT_TRACE _IOR('c', 1, unsigned long)
#define KCOV_ENABLE     _IO('c', 100)
#define KCOV_DISABLE    _IO('c', 101)
#define COVER_SIZE      (16 << 20)

#define KCOV_TRACE_PC  0
#define KCOV_TRACE_CMP 1

struct kcov {
    int fd;
    uint64_t* cover;
};

struct kcov* kcov_new(void) {
    int fd = open("/sys/kernel/debug/kcov", O_RDWR);
    if (fd == -1) {
        PFATAL("open(/sys/kernel/debug/kcov)");
    }

    /* Setup trace mode and trace size. */
    int r = ioctl(fd, KCOV_INIT_TRACE, COVER_SIZE);
    if (r != 0) {
        PFATAL("ioctl(KCOV_INIT_TRACE)");
    }

    /* Mmap buffer shared between kernel- and user-space. */
    unsigned long* cover = (unsigned long*)mmap(
        NULL, COVER_SIZE * sizeof(unsigned long), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);

    if ((void*)cover == MAP_FAILED) {
        PFATAL("mmap(/sys/kernel/debug/kcov)");
    }
    struct kcov* kcov = calloc(1, sizeof(struct kcov));
    kcov->fd = fd;
    kcov->cover = cover;
    return kcov;
}

void kcov_enable(struct kcov* kcov) {
    /* reset counter */
    __atomic_store_n(&kcov->cover[0], 0, __ATOMIC_RELAXED);

    int r = ioctl(kcov->fd, KCOV_ENABLE, KCOV_TRACE_PC);
    if (r != 0) {
        PFATAL("ioctl(KCOV_ENABLE)");
    }
}

uint64_t kcov_disable(struct kcov* kcov) {
    /* Stop counter */
    __sync_synchronize();

    uint64_t kcov_len = __atomic_load_n(&kcov->cover[0], __ATOMIC_RELAXED);

    /* Stop actual couting. */
    ioctl(kcov->fd, KCOV_DISABLE, 0);
    return kcov_len;
}

void kcov_free(struct kcov* kcov) {
    close(kcov->fd);
    kcov->fd = -1;
    munmap(kcov->cover, COVER_SIZE * sizeof(unsigned long));
    kcov->cover = MAP_FAILED;
}

uint64_t* kcov_cover(struct kcov* kcov) {
    return kcov->cover;
}
