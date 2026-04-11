export class Base {
  ping() {
    return 1;
  }

  pingBase() {
    return this.ping();
  }
}

export const SHARED_CONST = 7;
export function sharedHelper() {
  return SHARED_CONST;
}
