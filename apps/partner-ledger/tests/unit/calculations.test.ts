import { describe, expect, test } from "vitest";
import { addDays, addMonths, isDay, isMonth, lastDayOf, todayIn } from "../../lib/dates";
import { centsToInput, parseAmount, splitEqually } from "../../lib/money";
import { balanceOf, whoOwesWho } from "../../lib/settle";

describe("amounts", () => {
  test.each([["12", 1200], ["12.5", 1250], ["$1,234.56", 123456], [" 0.01 ", 1], ["1.10", 110], ["10000000", 1_000_000_000]])("%s", (text, cents) => {
    expect(parseAmount(text)).toBe(cents);
  });
  test.each(["", "0", "0.00", "-5", "1.234", "1,23", "12,50", "1e5", "abc", "10000000.01"])("refuses %j", (text) => {
    expect(parseAmount(text)).toBeNull();
  });
  test("goes back into a form unchanged", () => {
    for (const c of [1, 99, 100, 110, 123456]) expect(parseAmount(centsToInput(c))).toBe(c);
  });
});

describe("splitting", () => {
  test("the payer takes the odd cents", () => {
    expect([...splitEqually(1000, [1, 2, 3], 2)]).toEqual([[2, 334], [1, 333], [3, 333]]);
    expect([...splitEqually(1001, [1, 2, 3], 2)]).toEqual([[2, 334], [1, 334], [3, 333]]);
  });
  test("a payer outside the split gets no share", () => {
    expect([...splitEqually(101, [1, 3], 2)]).toEqual([[1, 51], [3, 50]]);
  });
  test("shares always add up, and nobody is counted twice", () => {
    for (let c = 1; c < 500; c++) expect([...splitEqually(c, [1, 2, 2, 3], 3).values()].reduce((a, b) => a + b)).toBe(c);
  });
});

describe("who owes who", () => {
  test("one person paid for everything", () => {
    expect(whoOwesWho(new Map([[1, 6000], [2, -3000], [3, -3000]]))).toEqual([{ from: 2, to: 1, cents: 3000 }, { from: 3, to: 1, cents: 3000 }]);
  });
  test("all square", () => expect(whoOwesWho(new Map([[1, 0], [2, 0], [3, 0]]))).toEqual([]));
  test("any set of balances is cleared exactly, in at most two payments", () => {
    for (let a = -50; a <= 50; a += 7)
      for (let b = -50; b <= 50; b += 3) {
        const left = new Map([[1, a], [2, b], [3, -a - b]]);
        const moves = whoOwesWho(left);
        expect(moves.length).toBeLessThanOrEqual(2);
        for (const m of moves) {
          expect(m.cents).toBeGreaterThan(0);
          left.set(m.from, left.get(m.from)! + m.cents);
          left.set(m.to, left.get(m.to)! - m.cents);
        }
        expect([...left.values()].every((v) => v === 0)).toBe(true);
      }
  });
  test("repayments reduce the balance", () => expect(balanceOf({ paid: 0, share: 3000, sent: 3000, received: 0 })).toBe(0));
});

describe("dates", () => {
  test("month ends follow the business's time zone", () => {
    const now = new Date("2027-02-01T03:00:00Z");
    expect(todayIn("America/New_York", now)).toBe("2027-01-31");
    expect(todayIn("UTC", now)).toBe("2027-02-01");
  });
  test("month arithmetic", () => {
    expect(addMonths("2027-01", -1)).toBe("2026-12");
    expect(addMonths("2026-12", 1)).toBe("2027-01");
    expect(lastDayOf("2028-02")).toBe("2028-02-29");
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
  });
  test("refuses days and months that do not exist", () => {
    expect(isDay("2027-02-29")).toBe(false);
    expect(isDay("2028-02-29")).toBe(true);
    expect(isMonth("2027-13")).toBe(false);
  });
});
