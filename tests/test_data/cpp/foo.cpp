#include "foo.hpp"
#include <iostream>

namespace Tech {
    void BaseDevice::turnOn() {
        this->powerStatus = 1; // references (attribute)
        std::cout << "Device " << deviceId << " is now ON." << std::endl;
    }
}

void CoreEngine::process() {
    this->diagnostic(); // calls (belső metódus)
    this->history.push_back(1); // references (attribute)
}

void CoreEngine::diagnostic() {
    std::cout << "Running diagnostics on CoreEngine..." << std::endl;
}

// Global function - nem tartozik osztályhoz
void globalShutdown(CoreEngine* engine) {
    std::cout << "Global shutdown initiated." << std::endl;
    engine->process(); // calls (objektum metódus hívása)
}