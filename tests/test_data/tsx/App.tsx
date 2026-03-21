import React from 'react';
import { Dog } from '../ts/main'; // Importálunk egy külső osztályt

export function App() {
    // Példányosítunk és hívunk
    const myDog = new Dog("Bodri");
    myDog.makeSound();

    // JSX szintaxis, ami a sima TS parser-t kiakasztaná
    return (
        <div className="app">
            <h1>Hello World</h1>
        </div>
    );
}