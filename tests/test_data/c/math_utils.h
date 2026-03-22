#ifndef MATH_UTILS_H
#define MATH_UTILS_H

// struct - a modellben 'class' vagy 'struct' típusként jelenik meg
struct Point {
    double x; // attribute
    double y; // attribute
};

// Függvény deklarációk (function)
double calculate_distance(struct Point p1, struct Point p2);
void reset_point(struct Point* p);

#endif