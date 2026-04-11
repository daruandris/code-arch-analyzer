#include "math.hpp"

namespace demo {
void Worker::helper() {
    state = global_value;
}

void Worker::run() {
    helper();
    util();
    state = shared;
}
}
