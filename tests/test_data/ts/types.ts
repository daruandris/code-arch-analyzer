export interface IAnimal {
    makeSound(): void;
    move(distance: number): void;
}

export enum AnimalType {
    MAMMAL,
    REPTILE,
    BIRD
}

export type Energy = "Food" | "Solar" | "Battery";

export abstract class AbstractCreature {
    abstract breathe(): void;
    
    sleep() {
        console.log("Zzz...");
    }
}