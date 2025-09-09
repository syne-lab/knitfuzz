#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "common.h"
#include "khash.h"

KHASH_MAP_INIT_INT64(m64, char);

struct cov_writer {
    int coverfile;
    khash_t(m64) * h;
    char* buf;
    int buf_len;
    int write_attempt;
    int write_attempt_limit;
};

#define INITIAL_WRITE_ATTEMPT_LIMIT 10000
#define MAX_WRITE_ATTEMPT_LIMIT     100000

struct cov_writer* cw_new(const char* coverfile_path) {
    struct cov_writer* cov_writer = malloc(sizeof(struct cov_writer));
    cov_writer->h = kh_init(m64);
    cov_writer->coverfile = open(coverfile_path, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    cov_writer->buf = malloc(8192 * sizeof(char));
    cov_writer->buf_len = 0;
    cov_writer->write_attempt = 0;
    cov_writer->write_attempt_limit = INITIAL_WRITE_ATTEMPT_LIMIT;
    if (cov_writer->coverfile == -1) {
        PFATAL("open(%s)", coverfile_path);
    }
    return cov_writer;
}

int cw_write(struct cov_writer* w, uint64_t current_loc) {
    w->write_attempt++;
    khint64_t k = kh_get(m64, w->h, current_loc);
    if (k == kh_end(w->h)) {
        int ret;
        kh_put(m64, w->h, current_loc, &ret);
        char current_loc_buf[18];
        sprintf(current_loc_buf, "%lx\n", current_loc);
        int current_loc_buf_len = strlen(current_loc_buf);
        if (w->buf_len + current_loc_buf_len > 8192) {
            write(w->coverfile, w->buf, w->buf_len);
            w->buf_len = 0;
            w->write_attempt = 0;
        }
        memcpy(w->buf + w->buf_len, current_loc_buf, current_loc_buf_len);
        w->buf_len += current_loc_buf_len;
        return 1;
    }
    if (w->write_attempt >= w->write_attempt_limit) {
        if (w->buf_len > 0) {
            write(w->coverfile, w->buf, w->buf_len);
            w->buf_len = 0;
            w->write_attempt_limit = INITIAL_WRITE_ATTEMPT_LIMIT;
        } else {
            w->write_attempt_limit = w->write_attempt_limit * 2 > MAX_WRITE_ATTEMPT_LIMIT
                                         ? MAX_WRITE_ATTEMPT_LIMIT
                                         : w->write_attempt_limit * 2;
        }
        w->write_attempt = 0;
    }
    return 0;
}

void cw_close(struct cov_writer* w) {
    close(w->coverfile);
}

void cw_free(struct cov_writer* w) {
    write(w->coverfile, w->buf, w->buf_len);
    char size_str[18];
    sprintf(size_str, "%d\n", kh_size(w->h));
    write(w->coverfile, size_str, strlen(size_str));
    kh_destroy(m64, w->h);
    close(w->coverfile);
    free(w->buf);
    free(w);
}
