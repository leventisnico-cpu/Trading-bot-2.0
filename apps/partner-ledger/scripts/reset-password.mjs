// Gives one partner a new random password and signs them out everywhere.
// Stop the app first when using the local database: only one program can open it.
import { randomBytes } from "node:crypto";
import { existsSync } from "node:fs";
import { hashPassword } from "better-auth/crypto";

const email = process.argv[2]?.trim().toLowerCase();
if (!email) {
  console.error("usage: npm run reset-password -- someone@example.com");
  process.exit(2);
}
if (existsSync(".env.local")) process.loadEnvFile(".env.local");

let db;
let close;
if (process.env.DATABASE_URL) {
  const { default: pg } = await import("pg");
  db = new pg.Pool({ connectionString: process.env.DATABASE_URL });
  close = () => db.end();
} else {
  const appUrl = process.env.BETTER_AUTH_URL;
  if (appUrl && (await fetch(appUrl).then(() => true, () => false))) {
    console.error(`The app is running at ${appUrl}. Stop it first, or the local database could be damaged.`);
    process.exit(1);
  }
  const { PGlite } = await import("@electric-sql/pglite");
  db = await PGlite.create(process.env.DATA_DIR || "./data/db");
  close = () => db.close();
}

const password = randomBytes(12).toString("base64url");
const { rows } = await db.query(
  `update "account" set "password" = $1, "updated_at" = now()
   where "provider_id" = 'credential' and "user_id" = (select "id" from "user" where "email" = $2)
   returning "user_id"`,
  [await hashPassword(password), email],
);
if (rows.length) {
  await db.query(`delete from "session" where "user_id" = $1`, [rows[0].user_id]);
  console.log(`New password for ${email}: ${password}`);
} else {
  console.error(`No account uses ${email}.`);
  process.exitCode = 1;
}
await close();
