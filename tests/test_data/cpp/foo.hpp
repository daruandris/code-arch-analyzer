#pragma once
#include <string> // imports (extmodule)

// abstractclass / interface
class IAnimal {
public:
    virtual void makeSound() = 0; // Tisztán virtuális metódus
};

// class
class Foo {
protected:
    // attribute-ok
    std::string name; 
    int count;        

public:
    Foo();
    virtual void doSomething(); // method
    void doAnotherThing();      // method
};