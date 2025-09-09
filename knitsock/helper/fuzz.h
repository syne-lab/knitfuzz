#include <stdlib.h>

void fuzz(void * buffer, int size);

inline void fuzz(void * buffer, int size) {
    for (int i = 0; i < size; i++) {
        ((char *)buffer)[i] = rand() % 256;
    }
}
