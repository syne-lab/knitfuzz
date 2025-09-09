#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#define PFATAL(x...)                                                                       \
    do {                                                                                   \
        fprintf(stderr, "[-] SYSTEM ERROR : " x);                                          \
        fprintf(stderr, "\n\tLocation : %s(), %s:%u\n", __FUNCTION__, __FILE__, __LINE__); \
        perror("      OS message ");                                                       \
        fprintf(stderr, "\n");                                                             \
        exit(EXIT_FAILURE);                                                                \
    } while (0)

void fuzz(void* buffer, int size);

inline void fuzz(void* buffer, int size) {
    /* Load input from AFL (stdin) */
    char buf[8 * 1024];
    int buf_len = read(0, buf, size);
    if (buf_len < 0) {
        PFATAL("read(stdin)");
    }
    for (int i = 0; i < size; i++) {
        // read from stdin
        ((char*)buffer)[i] = buf[i];
    }
}
