export interface Named {
  run(): void;
}

export abstract class BaseWorker {
  abstract run(): void;

  baseOnly() {
    return 1;
  }
}

export const SHARED = 11;

export function helper() {
  return SHARED;
}

export type EnergyAlias = "Food" | "Solar";
export enum Mode {
  FAST,
  SLOW,
}
