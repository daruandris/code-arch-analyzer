#include "foo.hpp" // imports (internal)
#include <exception> // imports (extmodule)

// extclass származtatás (std::exception egy külső node lesz)
class MyException : public std::exception { // inherits (extclass)
public:
    const char* what() const noexcept override { // method
        return "My Custom Exception";
    }
};

// Többszörös öröklődés: inherits (Foo) és implements (IAnimal)
class Vehicle : public Foo, public IAnimal {
private:
    int wheels; // attribute

public:
    Vehicle(int w) {
        this->wheels = w; // references
    }

    void makeSound() override {
        this->doSomething(); // calls (ősosztály metódusának hívása)
    }

    void startEngine() {
        this->makeSound(); // calls
    }
};

// function (globális függvény)
int calculateSpeed(int a, int b) {
    return a * b;
}

// function (belépési pont)
int main() {
    Vehicle myVehicle(4);
    myVehicle.startEngine(); // calls (objektumon keresztüli hívás)

    int speed = calculateSpeed(10, 20); // calls (globális függvény hívása)
    
    return 0;
}