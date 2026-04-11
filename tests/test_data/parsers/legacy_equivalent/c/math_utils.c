#include "math_utils.h"
int GLOBAL_COUNT = 0;
int add(int a, int b) { GLOBAL_COUNT = GLOBAL_COUNT + 1; return a + b; }
void log_operation(int value) { GLOBAL_COUNT = value; }
