import Link from "next/link";
import { ExpenseFields } from "@/components/expense-fields";
import { ActionForm } from "@/components/forms";
import { Card, Shell } from "@/components/shell";
import { addExpense, recordRepayment, undoRepayment } from "@/lib/actions";
import { requireMember } from "@/lib/auth";
import { addMonths, isMonth, lastDayOf, monthName, monthOf, shortDay, todayIn } from "@/lib/dates";
import { getDb } from "@/lib/db";
import { listExpenses, listMembers, listRepayments, summariseMonths } from "@/lib/ledger";
import { formatMoney } from "@/lib/money";
import { balanceOf } from "@/lib/settle";

export default async function MonthPage({ searchParams }: { searchParams: Promise<{ month?: string | string[] }> }) {
  const { me, business } = await requireMember();
  const today = todayIn(business.timeZone);
  const thisMonth = monthOf(today);
  const asked = (await searchParams).month;
  const month = isMonth(asked) && asked <= thisMonth ? asked : thisMonth;
  const over = month < thisMonth;

  const people = await listMembers();
  const months = await summariseMonths(await getDb());
  const expenses = await listExpenses(month);
  const repayments = await listRepayments(month);
  const summary = months.get(month);
  const unsettled = [...months].filter(([m, s]) => m < thisMonth && m !== month && s.transfers.length).map(([m]) => m).sort();

  const money = (cents: number) => formatMoney(cents, business.currency);
  const name = (id: number) => people.find((p) => p.id === id)?.name ?? "Unknown";
  const who = (id: number) => (id === me.id ? "You" : name(id));

  return (
    <Shell business={business.name} me={me.name}>
      <div className="month">
        <Link href={`/?month=${addMonths(month, -1)}`} aria-label="Previous month">←</Link>
        <h1>{monthName(month)}</h1>
        {over ? <Link href={`/?month=${addMonths(month, 1)}`} aria-label="Next month">→</Link> : <span className="off" aria-hidden>→</span>}
      </div>

      <a href="#add" className="jump">Add an expense</a>

      {unsettled.length > 0 && (
        <p className="notice">
          Still to settle: {unsettled.map((m, i) => <span key={m}>{i > 0 && ", "}<Link href={`/?month=${m}`}>{monthName(m)}</Link></span>)}
        </p>
      )}

      <div className="columns">
        <div>
          <Card title="Who owes who">
            {!summary ? <p className="muted">No expenses in {monthName(month)}.</p> : summary.transfers.length === 0 ? <p className="settled">All square. Nobody owes anything.</p> : (
              <>
                <p className="muted">{over ? "This month is over. Time to settle up." : `So far this month. Final once ${monthName(month)} ends.`}</p>
                <ul className="rows">
                  {summary.transfers.map((t) => (
                    <li key={`${t.from}-${t.to}-${t.cents}`} className="debt">
                      <span>{who(t.from)} {t.from === me.id ? "owe" : "owes"} {t.to === me.id ? "you" : name(t.to)} <strong>{money(t.cents)}</strong></span>
                      {(t.from === me.id || t.to === me.id) && (
                        <ActionForm action={recordRepayment} submit="Mark as paid" buttonClass="secondary" confirm={`Record that ${name(t.from)} paid ${name(t.to)} ${money(t.cents)}? This app does not move any money.`}>
                          <input type="hidden" name="month" value={month} />
                          <input type="hidden" name="from" value={t.from} />
                          <input type="hidden" name="to" value={t.to} />
                          <input type="hidden" name="cents" value={t.cents} />
                        </ActionForm>
                      )}
                    </li>
                  ))}
                </ul>
              </>
            )}
            {repayments.length > 0 && (
              <>
                <h3>Paid back</h3>
                <ul className="rows">
                  {repayments.map((r) => (
                    <li key={r.id} className="debt">
                      <span>{who(r.fromId)} paid {r.toId === me.id ? "you" : name(r.toId)} {money(r.cents)}</span>
                      {r.recordedBy === me.id ? (
                        <ActionForm action={undoRepayment} submit="Undo" buttonClass="link" confirm="Undo this payment?"><input type="hidden" name="id" value={r.id} /></ActionForm>
                      ) : <span className="muted">marked by {name(r.recordedBy)}</span>}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </Card>

          {summary && (
            <Card title={`${money(summary.spent)} spent`}>
              <table>
                <thead><tr><th>Partner</th><th>Paid</th><th>Fair share</th><th>Balance</th></tr></thead>
                <tbody>
                  {people.map((p) => {
                    const t = summary.totals.get(p.id)!;
                    const b = balanceOf(t);
                    return <tr key={p.id}><th scope="row">{p.name}</th><td>{money(t.paid)}</td><td>{money(t.share)}</td><td className={b < 0 ? "minus" : b > 0 ? "plus" : ""}>{b > 0 ? "+" : ""}{money(b)}</td></tr>;
                  })}
                </tbody>
              </table>
              <p className="muted">Plus means owed money, minus means owing it. Repayments are counted.</p>
            </Card>
          )}

          <Card title="Expenses">
            {expenses.length === 0 ? <p className="muted">Nothing here yet. Add the first one.</p> : (
              <ul className="rows">
                {expenses.map((e) => (
                  <li key={e.id} className="expense">
                    <div>
                      <strong>{e.description}</strong>
                      <span className="muted">{shortDay(e.spentOn)} · {who(e.paidBy)} paid · {e.sharedBy.length === people.length ? "split by all" : `for ${e.sharedBy.map(name).join(", ")}`}{e.addedBy !== e.paidBy && ` · added by ${name(e.addedBy)}`}</span>
                    </div>
                    <div className="amount">
                      <strong>{money(e.cents)}</strong>
                      {e.addedBy === me.id && <Link href={`/expenses/${e.id}`} aria-label={`Edit ${e.description}`}>Edit</Link>}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>

        <aside id="add">
          <Card title="Add an expense">
            <ActionForm key={month} action={addExpense} submit="Add expense" busy="Saving…" className="stack">
              <ExpenseFields people={people} meId={me.id} currency={business.currency} values={{ date: over ? lastDayOf(month) : today, paidBy: me.id, sharedBy: people.map((p) => p.id) }} />
            </ActionForm>
          </Card>
        </aside>
      </div>
    </Shell>
  );
}
