import "server-only";
import { mkdirSync } from "node:fs";
import path from "node:path";
import type { PgDatabase, PgQueryResultHKT } from "drizzle-orm/pg-core";
import * as schema from "./schema";

export type Db = PgDatabase<PgQueryResultHKT, typeof schema>;

const migrationsFolder = path.join(process.cwd(), "drizzle");

/** Opens the database and brings its tables up to date. */
async function open(): Promise<Db> {
  if (process.env.DATABASE_URL) {
    const { Pool } = await import("pg");
    const { drizzle } = await import("drizzle-orm/node-postgres");
    const { migrate } = await import("drizzle-orm/node-postgres/migrator");
    const pool = new Pool({ connectionString: process.env.DATABASE_URL, max: 5 });
    pool.on("error", (e) => console.error("database connection lost:", e.message));
    // The lock stops two copies of the app, started together, from both creating the tables.
    const client = await pool.connect();
    try {
      await client.query("select pg_advisory_lock(727001)");
      await migrate(drizzle(client), { migrationsFolder });
      await client.query("select pg_advisory_unlock(727001)");
    } catch (e) {
      client.release(true);
      await pool.end();
      throw e;
    }
    client.release();
    return drizzle(pool, { schema });
  }
  // No DATABASE_URL: Postgres running inside this process, saved to a folder.
  const { PGlite } = await import("@electric-sql/pglite");
  const { drizzle } = await import("drizzle-orm/pglite");
  const { migrate } = await import("drizzle-orm/pglite/migrator");
  const dir = path.resolve(/*turbopackIgnore: true*/ process.env.DATA_DIR || "data/db");
  mkdirSync(dir, { recursive: true });
  const db = drizzle(await PGlite.create(dir), { schema });
  await migrate(db, { migrationsFolder });
  return db;
}

// Kept on globalThis because dev mode reloads this file on every edit.
const store = globalThis as unknown as { ledgerDb?: Promise<Db> };

export function getDb(): Promise<Db> {
  store.ledgerDb ??= open().catch((e) => {
    store.ledgerDb = undefined;
    throw e;
  });
  return store.ledgerDb;
}
