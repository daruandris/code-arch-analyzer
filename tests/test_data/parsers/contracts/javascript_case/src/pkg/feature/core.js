import { helper, VALUE, BaseService } from "./util.js";
const fs = require("fs");
const pathJoin = require("path").join;

export const LOCAL_CONST = 1;
export const makeValue = () => helper();

export class Service extends BaseService {
  cache = VALUE;

  run() {
    helper();
    return this.cache + LOCAL_CONST;
  }

  callSelf() {
    return this.run();
  }
}

export function createService() {
  const service = new Service();
  return service.run() + pathJoin("a", "b").length + Boolean(fs);
}
