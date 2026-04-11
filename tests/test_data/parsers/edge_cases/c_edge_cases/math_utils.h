#ifndef MATH_UTILS_H
#define MATH_UTILS_H

typedef struct Point {
    int x;
    int y;
} Point;

extern int call_count;
int add(int a, int b);
void log_operation(const char* msg);

#endif
