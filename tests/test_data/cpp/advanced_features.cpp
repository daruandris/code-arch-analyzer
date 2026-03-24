#include "advanced_features.hpp"
#include <iostream>

namespace Architecture {

    // Komplex scope feloldás: Névtér + Osztály + Metódus [cite: 17-19]
    void SmartCache::log(const char* msg) {
        std::cout << "[CACHE LOG]: " << msg << std::endl;
    }

    void SmartCache::save(int item) {
        // Hívás az ősosztály (sablon) metódusára
        Storage::Repository<int>::save(item); // calls
        this->log("Item saved to cache"); // calls (belső metódus)
    }

    void SmartCache::remove() {
        this->items.clear(); // references (ősosztály attribútuma)
        this->log("Cache cleared"); // calls
    }

    void SmartCache::save(std::string item) {
        this->log("String item saved to cache"); // calls
    }
}

// Globális teszt függvény, ami sablonnal dolgozik
void processRepository(Architecture::Storage::Repository<int>& repo) {
    repo.save(42); // calls
}