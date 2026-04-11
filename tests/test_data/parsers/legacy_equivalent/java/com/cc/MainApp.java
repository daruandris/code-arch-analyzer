package com.cc;
import java.util.List;
public class MainApp extends AbstractMachine {
    static int instanceCount = 0;
    record Config(String name) {}
    enum Status { ON, OFF }
    public void process() { this.process(1); instanceCount++; }
    public void process(int value) { helper(); }
    public Runnable makeAnon() { return new Runnable() { public void run() { process(); } }; }
}
