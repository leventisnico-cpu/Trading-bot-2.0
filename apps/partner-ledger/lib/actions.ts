"use server";

import { createHash, randomBytes, timingSafeEqual } from "node:crypto";
import { revalidatePath } from "next/cache";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { and, eq, gt, isNull, sql } from "drizzle-orm";
import { getAuth, isSetUp, requireMember } from "./auth";
import { addDays, isDay, isMonth, isTimeZone, monthName, monthOf, todayIn } from "./dates";
import { getDb } from "./db";
import { listMembers, summariseMonths } from "./ledger";
import { CURRENCIES, parseAmount, splitEqually } from "./money";
import { business, expense, expenseShare, member, repayment, user } from "./schema";

export type FormState = { error?: string; saved?: string; link?: string; at?: number };

const INVITE_DAYS = 7;
const sha256 = (s: string) => createHash("sha256").update(s).digest();
const field = (data: FormData, name: string) => String(data.get(name) ?? "").trim();

// --- Accounts ---

/** Creates a login and signs the browser in. Called only after a setup code or invite is checked. */
async function createLogin(name: string, data: FormData): Promise<{ userId: string } | { error: string }> {
  const email = field(data, "email").toLowerCase();
  const password = String(data.get("password") ?? "");
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 200) return { error: "Enter a valid email address." };
  if (password.length < 10 || password.length > 128) return { error: "Use a password of 10 to 128 characters." };
  try {
    const result = await (await getAuth()).api.signUpEmail({ body: { name, email, password }, headers: await headers() });
    return { userId: result.user.id };
  } catch (e) {
    const status = (e as { statusCode?: number }).statusCode;
    if (status && status < 500) return { error: "That email cannot be used. Try another one." };
    throw e;
  }
}

const removeLogin = async (id: string) => void (await (await getDb()).delete(user).where(eq(user.id, id)));

export async function setUpBusiness(_: FormState, data: FormData): Promise<FormState> {
  const expected = process.env.SETUP_CODE;
  if (!expected) return { error: "SETUP_CODE is not set on the server. Add it, restart, and try again." };
  if (!timingSafeEqual(sha256(expected), sha256(field(data, "code")))) return { error: "That setup code is not right." };
  if (await isSetUp()) return { error: "This app is already set up. Sign in instead." };

  const name = field(data, "business");
  const people = ["you", "partner1", "partner2"].map((n) => field(data, n));
  const currency = field(data, "currency");
  const zone = field(data, "timeZone");
  if (!name || name.length > 80) return { error: "Enter a business name of up to 80 characters." };
  if (people.some((p) => !p || p.length > 40)) return { error: "Enter all three names, up to 40 characters each." };
  if (new Set(people.map((p) => p.toLowerCase())).size < 3) return { error: "Give each partner a different name." };
  if (!(CURRENCIES as readonly string[]).includes(currency)) return { error: "Choose a currency." };

  const login = await createLogin(people[0], data);
  if ("error" in login) return login;
  try {
    const db = await getDb();
    await db.transaction(async (tx) => {
      await tx.insert(business).values({ name, currency, timeZone: isTimeZone(zone) ? zone : "UTC" });
      await tx.insert(member).values(people.map((p, i) => ({ name: p, isOwner: i === 0, userId: i === 0 ? login.userId : null })));
    });
  } catch (e) {
    await removeLogin(login.userId);
    if (await isSetUp()) return { error: "This app is already set up. Sign in instead." };
    throw e;
  }
  redirect("/partners");
}

export async function createInvite(_: FormState, data: FormData): Promise<FormState> {
  const { me } = await requireMember();
  if (!me.isOwner) return { error: "Only the person who set up the app can invite partners." };
  const token = randomBytes(24).toString("base64url");
  const changed = await (await getDb())
    .update(member)
    .set({ inviteHash: sha256(token).toString("hex"), inviteExpiresAt: new Date(Date.now() + INVITE_DAYS * 86_400_000) })
    .where(and(eq(member.id, Number(data.get("memberId")) || 0), isNull(member.userId)))
    .returning({ id: member.id });
  if (!changed.length) return { error: "That partner already has a login." };
  return { link: `${process.env.BETTER_AUTH_URL!.replace(/\/$/, "")}/join/${token}` };
}

export async function joinBusiness(_: FormState, data: FormData): Promise<FormState> {
  const dead = { error: "This invite link is used or out of date. Ask for a new one." };
  const db = await getDb();
  const valid = and(
    eq(member.inviteHash, sha256(field(data, "token")).toString("hex")),
    gt(member.inviteExpiresAt, new Date()),
    isNull(member.userId),
  );
  const [invited] = await db.select().from(member).where(valid);
  if (!invited) return dead;
  const login = await createLogin(invited.name, data);
  if ("error" in login) return login;
  const claimed = await db
    .update(member)
    .set({ userId: login.userId, inviteHash: null, inviteExpiresAt: null })
    .where(valid)
    .returning({ id: member.id });
  if (!claimed.length) {
    await removeLogin(login.userId);
    return dead;
  }
  redirect("/");
}

export async function signOut() {
  await (await getAuth()).api.signOut({ headers: await headers() });
  redirect("/login");
}

// --- Expenses ---

async function readExpense(data: FormData, timeZone: string) {
  const description = field(data, "description");
  const cents = parseAmount(field(data, "amount"));
  const spentOn = field(data, "date");
  const paidBy = Number(field(data, "paidBy"));
  const sharedBy = data.getAll("sharedBy").map(Number);
  const ids = new Set((await listMembers()).map((m) => m.id));
  if (!description || description.length > 120) return { error: "Say what it was for, in up to 120 characters." };
  if (!cents) return { error: "Enter an amount such as 42.50." };
  if (!isDay(spentOn)) return { error: "Enter a valid date." };
  // One day of slack, for a partner whose clock is ahead of the business's.
  if (spentOn > addDays(todayIn(timeZone), 1)) return { error: "The date is in the future. Add it once it has been paid." };
  if (!ids.has(paidBy)) return { error: "Choose who paid." };
  if (!sharedBy.length || !sharedBy.every((id) => ids.has(id))) return { error: "Choose at least one person to split it between." };
  return { row: { description, cents, spentOn, paidBy }, shares: splitEqually(cents, sharedBy, paidBy) };
}

const shareRows = (expenseId: number, shares: Map<number, number>) =>
  [...shares].map(([memberId, cents]) => ({ expenseId, memberId, cents }));

export async function addExpense(_: FormState, data: FormData): Promise<FormState> {
  const { me, business } = await requireMember();
  const input = await readExpense(data, business.timeZone);
  if ("error" in input) return input;
  await (await getDb()).transaction(async (tx) => {
    const [{ id }] = await tx.insert(expense).values({ ...input.row, addedBy: me.id }).returning({ id: expense.id });
    await tx.insert(expenseShare).values(shareRows(id, input.shares));
  });
  revalidatePath("/");
  return { saved: `Saved to ${monthName(monthOf(input.row.spentOn))}.`, at: Date.now() };
}

export async function editExpense(_: FormState, data: FormData): Promise<FormState> {
  const { me, business } = await requireMember();
  const id = Number(data.get("id")) || 0;
  const input = await readExpense(data, business.timeZone);
  if ("error" in input) return input;
  const found = await (await getDb()).transaction(async (tx) => {
    const changed = await tx
      .update(expense)
      .set(input.row)
      .where(and(eq(expense.id, id), eq(expense.addedBy, me.id)))
      .returning({ id: expense.id });
    if (!changed.length) return false;
    await tx.delete(expenseShare).where(eq(expenseShare.expenseId, id));
    await tx.insert(expenseShare).values(shareRows(id, input.shares));
    return true;
  });
  if (!found) return { error: "Only the person who added this expense can change it." };
  revalidatePath("/");
  redirect(`/?month=${monthOf(input.row.spentOn)}`);
}

export async function deleteExpense(_: FormState, data: FormData): Promise<FormState> {
  const { me } = await requireMember();
  const gone = await (await getDb())
    .delete(expense)
    .where(and(eq(expense.id, Number(data.get("id")) || 0), eq(expense.addedBy, me.id)))
    .returning({ spentOn: expense.spentOn });
  if (!gone.length) return { error: "Only the person who added this expense can delete it." };
  revalidatePath("/");
  redirect(`/?month=${monthOf(gone[0].spentOn)}`);
}

// --- Settling up ---

export async function recordRepayment(_: FormState, data: FormData): Promise<FormState> {
  const { me } = await requireMember();
  const month = data.get("month");
  const fromId = Number(data.get("from"));
  const toId = Number(data.get("to"));
  const cents = Number(data.get("cents"));
  if (!isMonth(month)) return { error: "Unknown month." };
  if (me.id !== fromId && me.id !== toId) return { error: "Only the two people involved can mark this as paid." };
  const ok = await (await getDb()).transaction(async (tx) => {
    // One at a time, so a double click or two partners clicking together records it once.
    await tx.execute(sql`select pg_advisory_xact_lock(727002)`);
    const owed = (await summariseMonths(tx)).get(month)?.transfers ?? [];
    if (!owed.some((t) => t.from === fromId && t.to === toId && t.cents === cents)) return false;
    await tx.insert(repayment).values({ month, fromId, toId, cents, recordedBy: me.id });
    return true;
  });
  revalidatePath("/");
  return ok ? {} : { error: "The amounts have changed. Check the new figures and try again." };
}

export async function undoRepayment(_: FormState, data: FormData): Promise<FormState> {
  const { me } = await requireMember();
  const gone = await (await getDb())
    .delete(repayment)
    .where(and(eq(repayment.id, Number(data.get("id")) || 0), eq(repayment.recordedBy, me.id)))
    .returning({ id: repayment.id });
  revalidatePath("/");
  return gone.length ? {} : { error: "Only the person who recorded this payment can undo it." };
}
