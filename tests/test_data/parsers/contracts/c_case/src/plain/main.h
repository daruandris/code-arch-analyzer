#ifndef MAIN_H
#define MAIN_H

#include "utils.h"

typedef struct Payload {
    int value;
} Payload;

int helper(Payload* payload);
extern int global_value;

#endif
