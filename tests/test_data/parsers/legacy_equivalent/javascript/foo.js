const legacyLib = require('old-school-lib');
export class Foo { status = 'ok'; doSomething() { return this.status; } doAnotherThing() { return this.doSomething(); } }
