#include "devices.hpp"

namespace Tech {
Controller::Controller() {
    this->value = 0;
}

void Controller::process() {
    this->process(1);
    this->ping();
}

void Controller::process(int level) {
    this->state = level;
}

void Controller::ping() {
}
}

int free_helper() {
    return 1;
}
