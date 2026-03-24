#pragma once
#include <string>
#include <vector>

namespace Tech {
    // interface - mert csak tisztán virtuális metódusai vannak
    class IProcessor {
    public:
        virtual void process() = 0;
        virtual ~IProcessor() {}
    };

    // abstractclass - van állapota és implementált metódusa is
    class BaseDevice {
    protected:
        std::string deviceId;
        int powerStatus; // attribute
    public:
        BaseDevice(std::string id) : deviceId(id), powerStatus(0) {}
        virtual void turnOn(); // method
        virtual bool isRunning() const = 0; // method
    };
}

// class - konkrét implementáció
class CoreEngine : public Tech::IProcessor {
private:
    std::vector<int> history; // attribute
public:
    void process() override; // method
    void diagnostic(); // method
};