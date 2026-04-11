#include "main.h"

int global_value = 3;

int helper(Payload* payload) {
    payload->value = global_value;
    return payload->value + util();
}

int call_helper(Payload* payload) {
    return helper(payload);
}
