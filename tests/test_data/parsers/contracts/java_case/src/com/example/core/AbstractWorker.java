package com.example.core;

public abstract class AbstractWorker {
    protected int counter;

    static {
        int ignored = 0;
    }

    public AbstractWorker() {
    }

    protected abstract void helper();
}
