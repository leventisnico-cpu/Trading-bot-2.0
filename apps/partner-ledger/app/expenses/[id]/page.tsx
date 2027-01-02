import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ExpenseFields } from "@/components/expense-fields";
import { ActionForm } from "@/components/forms";
import { Card, Shell } from "@/components/shell";
import { deleteExpense, editExpense } from "@/lib/actions";
import { requireMember } from "@/lib/auth";
import { monthOf } from "@/lib/dates";
import { listMembers, ownExpense } from "@/lib/ledger";
import { centsToInput } from "@/lib/money";

export const metadata: Metadata = { title: "Edit expense" };

export default async function EditExpensePage({ params }: { params: Promise<{ id: string }> }) {
  const { me, business } = await requireMember();
  const { id } = await params;
  const e = /^\d{1,9}$/.test(id) ? await ownExpense(Number(id), me.id) : null;
  if (!e) notFound();
  return (
    <Shell business={business.name} me={me.name}>
      <p><Link href={`/?month=${monthOf(e.spentOn)}`}>← Back to expenses</Link></p>
      <h1>Edit expense</h1>
      <Card title={e.description}>
        <ActionForm action={editExpense} submit="Save changes" className="stack">
          <input type="hidden" name="id" value={e.id} />
          <ExpenseFields people={await listMembers()} meId={me.id} currency={business.currency} values={{ description: e.description, amount: centsToInput(e.cents), date: e.spentOn, paidBy: e.paidBy, sharedBy: e.sharedBy }} />
        </ActionForm>
        <ActionForm action={deleteExpense} submit="Delete expense" buttonClass="danger" confirm="Delete this expense for everyone?">
          <input type="hidden" name="id" value={e.id} />
        </ActionForm>
      </Card>
    </Shell>
  );
}
