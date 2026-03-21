import React, { useState } from 'react';
import { legacyFunc } from './utils.js';

export function App() {
    const [count, setCount] = useState(0);

    const handleClick = () => {
        legacyFunc(); // call.expr (külső hívás)
        setCount(count + 1); // call.expr
    };

    // Szabványos JSX szintaxis
    return (
        <div className="container">
            <h1>Hello JSX!</h1>
            <button onClick={handleClick}>Click me</button>
        </div>
    );
}