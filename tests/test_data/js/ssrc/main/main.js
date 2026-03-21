import {Foo} from "../../foo.js"

class A extends Foo {
	helloWorld(){
        super.doSomething();
        this.internalMethod();
    }

    internalMethod() {
        console.log("Internal call");
    }
}

const aInstance = new A();
aInstance.helloWorld();