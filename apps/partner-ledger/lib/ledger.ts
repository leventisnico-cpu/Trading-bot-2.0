import "server-only";
import { and, desc, eq, gte, lte, sql } from "drizzle-orm";
import { type Db, getDb } from "./db";
import { lastDayOf } from "./dates";
import { expense, expenseShare, member, repayment } from "./schema";
import { balanceOf, noTotals, type Totals, type Transfer, whoOwesWho } from "./settle";

export type MonthSummary = { totals: Map<number, Totals>; transfers: Transfer[]; spent: number };

export async function listMembers() {
  const db = await getDb();
  return db
    .select({ id: member.id, name: member.name, userId: member.userId, isOwner: member.isOwner, inviteExpiresAt: member.inviteExpiresAt })
    .from(member)
    .orderBy(member.id);
}

/** What each person paid, owed and repaid, for every month that has any activity. */
export async function summariseMonths(db: Pick<Db, "select">): Promise<Map<string, MonthSummary>> {
  const month = sql<string>`to_char(${expense.spentOn}, 'YYYY-MM')`;
  const sum = (column: typeof expense.cents | typeof expenseShare.cents | typeof repayment.cents) =>
    sql<string>`sum(${column})`.mapWith(Number);

  const people = await db.select({ id: member.id }).from(member);
  const paid = await db.select({ month, id: expense.paidBy, cents: sum(expense.cents) }).from(expense).groupBy(month, expense.paidBy);
  const shares = await db
    .select({ month, id: expenseShare.memberId, cents: sum(expenseShare.cents) })
    .from(expenseShare)
    .innerJoin(expense, eq(expense.id, expenseShare.expenseId))
    .groupBy(month, expenseShare.memberId);
  const repaid = await db
    .select({ month: repayment.month, from: repayment.fromId, to: repayment.toId, cents: sum(repayment.cents) })
    .from(repayment)
    .groupBy(repayment.month, repayment.fromId, repayment.toId);

  const months = new Map<string, MonthSummary>();
  const totals = (m: string, id: number) => {
    if (!months.has(m)) months.set(m, { totals: new Map(people.map((p) => [p.id, noTotals()])), transfers: [], spent: 0 });
    return months.get(m)!.totals.get(id)!;
  };
  for (const r of paid) totals(r.month, r.id).paid += r.cents;
  for (const r of shares) totals(r.month, r.id).share += r.cents;
  for (const r of repaid) {
    totals(r.month, r.from).sent += r.cents;
    totals(r.month, r.to).received += r.cents;
  }
  for (const s of months.values()) {
    s.transfers = whoOwesWho(new Map([...s.totals].map(([id, t]) => [id, balanceOf(t)])));
    s.spent = [...s.totals.values()].reduce((n, t) => n + t.paid, 0);
  }
  return months;
}

export async function listExpenses(month: string) {
  const db = await getDb();
  const inMonth = and(gte(expense.spentOn, `${month}-01`), lte(expense.spentOn, lastDayOf(month)));
  const rows = await db.select().from(expense).where(inMonth).orderBy(desc(expense.spentOn), desc(expense.id));
  const shares = await db
    .select({ expenseId: expenseShare.expenseId, memberId: expenseShare.memberId })
    .from(expenseShare)
    .innerJoin(expense, eq(expense.id, expenseShare.expenseId))
    .where(inMonth)
    .orderBy(expenseShare.memberId);
  return rows.map((e) => ({ ...e, sharedBy: shares.filter((s) => s.expenseId === e.id).map((s) => s.memberId) }));
}

/** An expense, only if this member added it. */
export async function ownExpense(id: number, memberId: number) {
  const db = await getDb();
  const [row] = await db.select().from(expense).where(and(eq(expense.id, id), eq(expense.addedBy, memberId)));
  if (!row) return null;
  const shares = await db.select({ id: expenseShare.memberId }).from(expenseShare).where(eq(expenseShare.expenseId, id));
  return { ...row, sharedBy: shares.map((s) => s.id) };
}

export async function listRepayments(month: string) {
  return (await getDb()).select().from(repayment).where(eq(repayment.month, month)).orderBy(repayment.id);
}
