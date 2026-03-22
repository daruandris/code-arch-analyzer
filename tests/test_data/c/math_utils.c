#include "math_utils.h" // imports
#include <math.h>       // imports (extmodule)

// function
void reset_point(struct Point* p) {
    // references - közvetlen elérés struktúrán keresztül
    p->x = 0.0;
    p->y = 0.0;
}

// function
double calculate_distance(struct Point p1, struct Point p2) {
    double dx = p2.x - p1.x; // references
    double dy = p2.y - p1.y; // references
    
    // calls - hívás egy külső (standard) modulba
    return sqrt(dx*dx + dy*dy);
}