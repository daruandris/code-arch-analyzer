import { Named, BaseWorker, SHARED, helper } from "./support";

export class Worker extends BaseWorker implements Named {
  name = "worker";
  count = SHARED;

  run(): number {
    helper();
    return this.count;
  }
}
