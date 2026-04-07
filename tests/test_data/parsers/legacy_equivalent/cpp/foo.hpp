#pragma once
namespace Tech {
class BaseDevice { public: virtual void tick() = 0; virtual int id() = 0; protected: int state; };
class IProcessor { public: virtual void process() = 0; };
}
class CoreEngine : public Tech::BaseDevice, public Tech::IProcessor { public: CoreEngine(); void tick() override; int id() override; void process() override; void helper(int value); private: int cache; };
