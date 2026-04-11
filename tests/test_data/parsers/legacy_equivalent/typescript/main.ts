import { IAnimal, AnimalType, AbstractCreature, Energy } from './types';
import * as fs from 'fs';
export class Dog extends AbstractCreature implements IAnimal {
  type: AnimalType = AnimalType.MAMMAL;
  status = 'hungry';
  constructor(public name: string) { super(); this.status = 'full'; }
  makeSound() { this.breathe(); }
  move(distance: number) { return `${this.name} moved ${distance}`; }
  breathe() { return 'pant'; }
}
function identity<T>(arg: T): T { return arg; }
const calculateDogYears = (humanYears: number) => humanYears * 7;
interface Box<T> { contents: T; }
class Kennel implements Box<Dog> { contents: Dog; addDog(dog: Dog) { this.contents = dog; dog.makeSound(); } }
const myDog = new Dog('Rex');
myDog.makeSound();
calculateDogYears(5);
fs.readFileSync('dummy.txt');
