import type { Metadata } from "next";
import Link from "next/link";
import { ActionForm } from "@/components/forms";
import { Card, Shell } from "@/components/shell";
import { createInvite } from "@/lib/actions";
import { requireMember } from "@/lib/auth";
import { listMembers } from "@/lib/ledger";

export const metadata: Metadata = { title: "Partners" };

export default async function PartnersPage() {
  const { me, business } = await requireMember();
  const people = await listMembers();
  return (
    <Shell business={business.name} me={me.name}>
      <p><Link href="/">← Back to expenses</Link></p>
      <h1>Partners</h1>
      <Card title="Who can log in">
        <ul className="rows">
          {people.map((p) => (
            <li key={p.id} className="partner">
              <strong>{p.name}{p.id === me.id && " (you)"}</strong>
              {p.userId ? <span className="muted">Has a login</span> : me.isOwner ? (
                <ActionForm action={createInvite} submit={`${p.inviteExpiresAt ? "New invite" : "Invite"} link for ${p.name}`} buttonClass="secondary">
                  <input type="hidden" name="memberId" value={p.id} />
                </ActionForm>
              ) : <span className="muted">Not joined yet</span>}
            </li>
          ))}
        </ul>
        <p className="muted">You can add expenses for everyone straight away, before they have joined.</p>
      </Card>
    </Shell>
  );
}
