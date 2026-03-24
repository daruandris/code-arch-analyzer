#pragma once
#include <vector>
#include <string>

namespace Architecture {
    namespace Storage {
        // Sablon osztály (Template class)
        template <typename T>
        class Repository {
        protected:
            std::vector<T> items; // attribute
        public:
            virtual void save(T item) { items.push_back(item); } // method
            virtual size_t count() const { return items.size(); } // method
        };
    }

    // Interfész-szerű absztrakt osztályok
    class ILogger {
    public:
        virtual void log(const char* msg) = 0;
    };

    class IDeletable {
    public:
        virtual void remove() = 0;
    };

    // Többszörös öröklődés + Sablon példányosításból való származtatás
    // inherits (Repository<int>), implements (ILogger, IDeletable)
    class SmartCache : public Storage::Repository<int>, 
                       public ILogger, 
                       public IDeletable {
    private:
        // Beágyazott osztály (Nested class)
        class CacheNode {
            int data; // attribute
        };
    public:
        void log(const char* msg) override; // method
        void remove() override; // method
        void save(int item) override;
        void save(std::string item); // method (felüldefiniálás)
    };
}