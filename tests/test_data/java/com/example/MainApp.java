package com.example;

import java.util.concurrent.*; // Wildcard import -> extmodule
import java.util.List;         // Explicit import -> extmodule + extclass

public class MainApp extends AbstractMachine {
    private static int instanceCount; // attribute

    // Statikus blokk (<clinit>)
    static {
        instanceCount = 0;
    }

    // Konstruktor (<init>)
    public MainApp(String id) {
        this.machineId = id; // references
        instanceCount++;     // references
    }

    // Metódus túlterhelés
    public void process() {
        this.process(1); // calls
    }

    public void process(int level) {
        // Lambda kifejezés
        Runnable r = () -> {
            System.out.println("Lambda fut...");
        };
        r.run(); // calls

        // Anonim belső osztály
        Base anon = new Base() {
            public void process() {}
        };
        anon.process(); // calls
    }

    @Override
    public void runDiagnostics() {}
}

// Újabb Java elemek
record Config(String path) {}
enum Status { ACTIVE, INACTIVE }