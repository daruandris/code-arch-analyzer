import { Named, BaseWorker, SHARED, helper } from '../../../../types';
import * as fs from 'fs';

export class Worker extends BaseWorker implements Named {
  count = 0;

  constructor(public name: string) {
    super();
    this.count = SHARED;
  }

  run() {
    helper();
    this.baseOnly();
    console.log(this.count);
    console.log(this.name);
  }
}

export class DerivedNoCtor extends BaseWorker implements Named {
  name = 'fallback';

  run() {
    return helper();
  }
}

const arrowAssigned = (x: number) => x + SHARED;
const exprAssigned = function exprAssigned() {
  return arrowAssigned(1);
};
const PLAIN_CONST = 9;

interface Box<T> {
  contents: T;
}

class Warehouse implements Box<Worker> {
  contents: Worker;

  put(w: Worker) {
    this.contents = w;
    w.run();
  }
}

fs.readFileSync('dummy.txt');
