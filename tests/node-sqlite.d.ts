// Types for Node's built-in SQLite (Node ≥ 22.13), used by tests/userData.test.ts. The project pins @types/node 20,
// which predates it; drop this file when @types/node moves to 22+.
declare module 'node:sqlite' {
  interface StatementSync {
    run(...params: unknown[]): { changes: number | bigint; lastInsertRowid: number | bigint };
    get(...params: unknown[]): unknown;
    all(...params: unknown[]): unknown[];
  }
  export class DatabaseSync {
    constructor(path: string);
    exec(sql: string): void;
    prepare(sql: string): StatementSync;
    close(): void;
  }
}
