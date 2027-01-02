// All amounts are whole cents.

export const CURRENCIES = ["USD", "CAD", "EUR", "GBP", "AUD"] as const;
export const MAX_CENTS = 1_000_000_000; // ten million, safely inside a 32-bit column

/** Reads "1,234.5", "$12" or "12.34" as cents. Returns null if it is not a clear positive amount. */
export function parseAmount(input: string): number | null {
  const text = input.trim().replace(/^[$€£]\s*/, "");
  const match = /^(\d+|\d{1,3}(?:,\d{3})+)(?:\.(\d{1,2}))?$/.exec(text);
  if (!match) return null;
  const cents = Number(match[1].replaceAll(",", "")) * 100 + Number((match[2] ?? "").padEnd(2, "0"));
  return cents > 0 && cents <= MAX_CENTS ? cents : null;
}

export function formatMoney(cents: number, currency: string): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(cents / 100);
}

/** 1234 -> "12.34", for putting an amount back into a form field. */
export function centsToInput(cents: number): string {
  return `${Math.floor(cents / 100)}.${String(cents % 100).padStart(2, "0")}`;
}

/**
 * Splits an amount equally. Cents that do not divide go one each to the payer first
 * (if they are part of the split), then by member id, so the shares always add up.
 */
export function splitEqually(cents: number, memberIds: number[], payerId: number): Map<number, number> {
  if (!memberIds.length) throw new Error("nobody to split between");
  const order = [...new Set(memberIds)].sort((a, b) => Number(b === payerId) - Number(a === payerId) || a - b);
  const base = Math.floor(cents / order.length);
  const extra = cents % order.length;
  return new Map(order.map((id, i) => [id, base + (i < extra ? 1 : 0)]));
}
