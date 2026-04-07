import { Base, sharedHelper, SHARED_CONST } from "../../../../core/base.js";
import * as fs from "fs";
const legacy = require("legacy-lib");

const fnAsArrow = (x) => x + SHARED_CONST;
const fnAsExpr = function exprAssigned() {
  return sharedHelper();
};
const TOP_LEVEL_VALUE = 1;
const DATA = { ok: true };

export class Feature extends Base {
  fieldOne = 1;

  constructor() {
    super();
    this.state = "ok";
    this.fieldOne = TOP_LEVEL_VALUE;
  }

  run() {
    const innerLocal = 5;
    sharedHelper();
    this.localCall();
    super.ping();
    console.log(this.state);
    console.log(TOP_LEVEL_VALUE);
    return innerLocal;
  }

  localCall() {
    return fnAsExpr();
  }
}

export class NoCtor extends Base {
  ping2() {
    return SHARED_CONST;
  }
}

export function plainFunc() {
  return fnAsArrow(1);
}

legacy.bootstrap();
fs.readFileSync("dummy.txt");
