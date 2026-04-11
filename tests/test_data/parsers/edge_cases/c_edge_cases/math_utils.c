#include "math_utils.h"
#include <stdio.h>

int call_count = 0;

int add(int a, int b) {
    return a + b;
}

void log_operation(const char* msg) {
    printf("%s", msg);
    call_count++;
}
