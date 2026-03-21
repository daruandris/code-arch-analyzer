import { ExternalClass } from "./koala.js";

export class Foo {
  // 1. Explicit attribútum deklaráció (decl.attribute)
  status = "active";

  constructor() { 
      // 2. Attribútum hivatkozás (ref.attribute)
      this.name = "Foo"; 
  }
  
  doSomething() { 
      console.log(this.status); // ref.attribute
  }
  
  doAnotherThing() {
      this.doSomething(); // call.expr
  }
}

const legacyLib = require("old-school-lib");
export const barConstant = 42;

ExternalClass.setup();
legacyLib.runLegacyCode();