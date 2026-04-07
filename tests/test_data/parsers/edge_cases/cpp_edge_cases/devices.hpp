#pragma once
#include <string>

namespace Tech {
class IProcessor {
public:
    virtual void process() = 0;
};

class BaseDevice {
public:
    virtual void ping() = 0;
    virtual void shared() {}

protected:
    int state;
};

class Controller : public BaseDevice, public IProcessor {
public:
    Controller();
    void process() override;
    void process(int level);
    void ping() override;
    int value;
};
}
