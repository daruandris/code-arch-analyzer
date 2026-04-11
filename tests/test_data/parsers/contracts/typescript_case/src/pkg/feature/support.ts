export interface Named {
  name: string;
}

export abstract class BaseWorker {
  abstract run(): number;
}

export const SHARED = 4;

export function helper(): number {
  return SHARED;
}
