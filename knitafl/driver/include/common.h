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
https://github.com/cloudflare/cloudflare-blog/blob/master/2019-07-kernel-fuzzing/src/common.h
*/


#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define PFATAL(x...)                                                                       \
    do {                                                                                   \
        fprintf(stderr, "[-] SYSTEM ERROR : " x);                                          \
        fprintf(stderr, "\n\tLocation : %s(), %s:%u\n", __FUNCTION__, __FILE__, __LINE__); \
        perror("      OS message ");                                                       \
        fprintf(stderr, "\n");                                                             \
        exit(EXIT_FAILURE);                                                                \
    } while (0)

#define likely(x)   __builtin_expect(!!(x), 1)
#define unlikely(x) __builtin_expect(!!(x), 0)

/* siphash.c */
uint32_t hsiphash_static(const void* src, unsigned long src_sz);

/* cw.c */
struct cov_writer;
struct cov_writer* cw_new(const char* coverfile_path);
int cw_write(struct cov_writer* w, uint64_t current_loc);
void cw_close(struct cov_writer* w);
void cw_free(struct cov_writer* w);

/* kcov.c */
struct kcov;
struct kcov* kcov_new(void);
void kcov_enable(struct kcov* kcov);
uint64_t kcov_disable(struct kcov* kcov);
void kcov_free(struct kcov* kcov);
uint64_t* kcov_cover(struct kcov* kcov);

/* forksrv.c */
struct forksrv;
struct forksrv* forksrv_new(void);
int forksrv_on(struct forksrv* forksrv);
void forksrv_welcome(struct forksrv* forksrv);
int32_t forksrv_cycle(struct forksrv* forksrv, uint32_t child_pid);
void forksrv_status(struct forksrv* forksrv, uint32_t status);
uint8_t* forksrv_area_ptr(struct forksrv* forksrv);
void forksrv_free(struct forksrv* forksrv);

/* utils.c */
struct option;
const char* optstring_from_long_options(const struct option* opt);
int is_crash(const char* msg);

/* namespace.c */
int netns_new_named(const char* name);
int netns_del_named(const char* name);
int netns_get_from_name(const char* name);
int netns_use(int fd);

#ifdef __cplusplus
}
#endif
