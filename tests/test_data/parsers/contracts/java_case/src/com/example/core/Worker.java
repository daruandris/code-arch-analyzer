package com.example.core;

import com.example.support.Support;

public class Worker extends AbstractWorker implements WorkerContract {
    private int state = Support.VALUE;

    public Worker() {
        this.state = Support.VALUE;
    }

    @Override
    public void run() {
        helper();
        Support.ping();
        new Support().touch();
        this.state = Support.VALUE;
    }

    @Override
    protected void helper() {
        this.state = Support.VALUE;
    }

    public void useLambda() {
        Runnable r = () -> helper();
        r.run();
    }
}
