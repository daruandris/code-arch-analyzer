#include "foo.hpp" // imports (internal)
#include <iostream> // imports (extmodule)

Foo::Foo() {
    this->name = "Foo"; // references (this->name)
    this->count = 0;    // references (this->count)
}

void Foo::doSomething() {
    // Külső hívás
    std::cout << "Foo.doSomething" << std::endl; 
}

void Foo::doAnotherThing() {
    this->doSomething(); // calls (belső metódus hívása)
    this->count++;       // references
}