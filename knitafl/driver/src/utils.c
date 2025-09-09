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
https://github.com/cloudflare/cloudflare-blog/blob/master/2019-07-kernel-fuzzing/src/utils.c
*/

#include <getopt.h>
#include <stdlib.h>
#include <string.h>

const char* optstring_from_long_options(const struct option* opt) {
    static char optstring[256] = {0};
    char* osp = optstring;

    for (; opt->name != NULL; opt++) {
        if (opt->flag == 0 && opt->val > 0 && opt->val < 256) {
            *osp++ = opt->val;
            switch (opt->has_arg) {
            case optional_argument:
                *osp++ = ':';
                *osp++ = ':';
                break;
            case required_argument:
                *osp++ = ':';
                break;
            }
        }
    }
    *osp++ = '\0';

    if (osp - optstring >= (int)sizeof(optstring)) {
        abort();
    }

    return optstring;
}

int is_crash(const char* msg) {
    const char* keywords[] = {"Call Trace:",
                              "Call trace:",
                              "RIP:",
                              "Code:",
                              "Badness",
                              "WARNING",
                              "Warn",
                              "BUG",
                              "===========",
                              "Oops",
                              "stall",
                              "Stall",
                              "!!!"};
    size_t num_keywords = sizeof(keywords) / sizeof(keywords[0]);
    for (size_t i = 0; i < num_keywords; i++) {
        if (strstr(msg, keywords[i]) != NULL) {
            return 1;
        }
    }
    return 0;
}
