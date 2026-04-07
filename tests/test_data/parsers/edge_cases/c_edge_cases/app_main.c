#include "math_utils.h"

int global_value = 1;

static int helper_local(int x) {
    return x + global_value;
}

int main() {
    Point p = {0};
    log_operation("x");
    global_value = add(1, 2);
    return helper_local(p.x);
}
