import "server-only";
import { cache } from "react";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { betterAuth } from "better-auth";
import { drizzleAdapter } from "better-auth/adapters/drizzle";
import { nextCookies } from "better-auth/next-js";
import { eq } from "drizzle-orm";
import { type Db, getDb } from "./db";
import * as schema from "./schema";

/** The address people open. Vercel supplies its own, so there it need not be set by hand. */
export function appUrl(): string | undefined {
  const { BETTER_AUTH_URL: url, VERCEL_PROJECT_PRODUCTION_URL: vercel } = process.env;
  return url?.replace(/\/$/, "") || (vercel && `https://${vercel}`) || undefined;
}

function createAuth(db: Db) {
  const secret = process.env.BETTER_AUTH_SECRET;
  const baseURL = appUrl();
  if (!secret || secret.length < 32 || !baseURL) {
    throw new Error("BETTER_AUTH_SECRET (32+ characters) and BETTER_AUTH_URL must be set. Run `npm run init`.");
  }
  return betterAuth({
    secret,
    baseURL,
    database: drizzleAdapter(db, { provider: "pg", schema }),
    emailAndPassword: { enabled: true, minPasswordLength: 10, maxPasswordLength: 128 },
    rateLimit: {
      enabled: true,
      storage: "database",
      customRules: { "/sign-in/email": { window: 60, max: 8 } },
    },
    plugins: [nextCookies()],
  });
}

const store = globalThis as unknown as { ledgerAuth?: ReturnType<typeof createAuth> };
export const getAuth = async () => (store.ledgerAuth ??= createAuth(await getDb()));

/** The signed-in partner and their business, or null. Looked up once per request. */
export const currentMember = cache(async () => {
  const requestHeaders = await headers(); // first, so `next build` stops here and never opens the database
  const session = await (await getAuth()).api.getSession({ headers: requestHeaders });
  if (!session) return null;
  const db = await getDb();
  const [me] = await db.select().from(schema.member).where(eq(schema.member.userId, session.user.id));
  const [business] = await db.select().from(schema.business);
  return me && business ? { me, business, email: session.user.email } : null;
});

/** Every private page and every action starts here. */
export async function requireMember() {
  return (await currentMember()) ?? redirect("/login");
}

export async function isSetUp() {
  return (await (await getDb()).select({ id: schema.business.id }).from(schema.business)).length > 0;
}
