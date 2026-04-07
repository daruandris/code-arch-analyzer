#include "foo.hpp"
CoreEngine::CoreEngine() : cache(0) {}
void CoreEngine::tick() { helper(cache); }
int CoreEngine::id() { return state; }
void CoreEngine::process() { tick(); }
void CoreEngine::helper(int value) { cache = value; }
