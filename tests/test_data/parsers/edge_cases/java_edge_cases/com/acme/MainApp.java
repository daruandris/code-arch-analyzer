package com.acme;

import java.util.List;
import java.util.concurrent.*;

public class MainApp extends AbstractMachine {
    private static int instanceCount;

    static {
        instanceCount = 0;
    }

    public MainApp(String id) {
        this.machineId = id;
        instanceCount++;
    }

    public void process() {
        this.process(1);
    }

    public void process(int level) {
        Runnable r = () -> {
            System.out.println(level);
        };
        r.run();

        Base anon = new Base() {
            public void process() {
            }
        };
        anon.process();

        List<String> xs = java.util.List.of("a");
    }

    @Override
    public void runDiagnostics() {
    }
}

record Config(String path) {
}

enum Status {
    ACTIVE,
    INACTIVE
}
