package com.example;

public interface Base {
    void process();
}

abstract class AbstractMachine implements Base {
    protected String machineId; // attribute
    public abstract void runDiagnostics();
}