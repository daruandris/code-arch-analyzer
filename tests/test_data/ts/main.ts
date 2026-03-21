import { IAnimal, AnimalType, AbstractCreature, Energy } from './types';
import * as fs from 'fs'; // Külső modul

export class Dog extends AbstractCreature implements IAnimal {
    type: AnimalType = AnimalType.MAMMAL; // public_field_definition
    status = "hungry"; // attribútum

    constructor(public name: string) {
        super();
        this.status = "full"; // ref.attribute
    }

    makeSound() {
        console.log("Woof!");
        this.breathe(); // call.expr (belső metódus hívás)
    }

    move(distance: number) {
        console.log(`${this.name} moved ${distance}m.`); // ref.attribute
    }

    breathe() {
        console.log("Panting...");
    }
}

// Generikus függvény
function identity<T>(arg: T): T {
    return arg;
}

// Nyílfüggvény (Arrow function)
const calculateDogYears = (humanYears: number) => humanYears * 7;

interface Box<T> {
    contents: T;
}

class Kennel implements Box<Dog> {
    contents: Dog;
    
    addDog(dog: Dog) {
        this.contents = dog; // ref.attribute
        dog.makeSound(); // call.expr (külső metódus hívás)
    }
}

// Globális hívások
const myDog = new Dog("Rex");
myDog.makeSound();
calculateDogYears(5);
fs.readFileSync("dummy.txt"); // Külső modul hívása