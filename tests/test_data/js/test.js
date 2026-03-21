import { Foo, barConstant } from './foo.js';
import DefaultLib from 'some-external-lib';

class Vehicle extends Foo {
    constructor(wheels) {
        super();
        this.wheels = wheels;
    }

    startEngine() {
        function honk() { console.log("Beep"); }
        honk();
    }
}

class Garage {
    open() {
        const Tool = class { repair() {} };
        return new Tool();
    }
}

const arrowFunc = (a, b) => { return a + b; };
const expressionFunc = function(x) { return x * x; };
const maxSpeed = 200;

let myLib;
myLib = require("runtime-loaded-lib");


// 1. Nyílfüggvény (Arrow function) és kifejezés hívása
arrowFunc(barConstant, 10);
expressionFunc(5);

// 2. Objektum-példányokon keresztüli metódus hívások
const myVehicle = new Vehicle(4);
myVehicle.startEngine();

const myGarage = new Garage();
myGarage.open();

// 3. Külső alapértelmezett import (Default import) és require modul hívása
DefaultLib.initialize();
myLib.doMagic();