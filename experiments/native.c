#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
static int counter = 7;
int main(void) {
    int local = 3;
    void *block = malloc(64);
    if (!block) return 1;
    printf("pid=%ld global=%p stack=%p allocation=%p\n", (long)getpid(), (void *)&counter, (void *)&local, block);
    free(block);
    return 0;
}
