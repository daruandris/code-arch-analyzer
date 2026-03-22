#include <stdio.h>      // imports (extmodule)
#include "math_utils.h" // imports (internal)

// Globális változó (attribute a modul szintjén)
int call_count = 0;

// function
void log_operation(const char* msg) {
    printf("Log: %s\n", msg); // calls
    call_count++;             // references
}

// function (Entry point)
int main() {
    struct Point a = {1.0, 2.0};
    struct Point b = {4.0, 6.0};

    log_operation("Distance calculation started"); // calls (helyi)
    
    // calls - hívás a math_utils modulba
    double d = calculate_distance(a, b);
    
    printf("Distance: %f\n", d); // calls
    
    // calls
    reset_point(&a);
    
    return 0;
}