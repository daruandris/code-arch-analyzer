#pragma once
#include "utils.hpp"

namespace demo {
class IWorker {
public:
    virtual void run() = 0;
};

class BaseWorker {
public:
    virtual void helper() = 0;
    int shared;
};

class Worker : public BaseWorker, public IWorker {
public:
    int state;
    void helper() override;
    void run() override;
};

int global_value = 1;
}
