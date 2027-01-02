export type Totals = { paid: number; share: number; sent: number; received: number };
export type Transfer = { from: number; to: number; cents: number };

export const noTotals = (): Totals => ({ paid: 0, share: 0, sent: 0, received: 0 });

/** Positive: this person is owed money. Negative: this person owes. */
export const balanceOf = (t: Totals) => t.paid - t.share + t.sent - t.received;

/** The payments that bring everyone to zero: at most one fewer than the number of people. */
export function whoOwesWho(balances: Map<number, number>): Transfer[] {
  const bySize = (a: { left: number; id: number }, b: { left: number; id: number }) => b.left - a.left || a.id - b.id;
  const people = [...balances].map(([id, balance]) => ({ id, balance }));
  const owed = people.filter((p) => p.balance > 0).map((p) => ({ id: p.id, left: p.balance })).sort(bySize);
  const owing = people.filter((p) => p.balance < 0).map((p) => ({ id: p.id, left: -p.balance })).sort(bySize);
  const transfers: Transfer[] = [];
  let i = 0;
  let j = 0;
  while (i < owing.length && j < owed.length) {
    const cents = Math.min(owing[i].left, owed[j].left);
    transfers.push({ from: owing[i].id, to: owed[j].id, cents });
    owing[i].left -= cents;
    owed[j].left -= cents;
    if (!owing[i].left) i++;
    if (!owed[j].left) j++;
  }
  return transfers;
}
