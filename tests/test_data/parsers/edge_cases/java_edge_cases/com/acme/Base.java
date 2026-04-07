package com.acme;

public interface Base {
    void process();
}

interface DerivedBase extends Base {
}

abstract class AbstractMachine implements Base {
    protected String machineId;

    public abstract void runDiagnostics();

    public void pingBase() {
    }
}

class NoCtor {
    void touch() {
    }
}
