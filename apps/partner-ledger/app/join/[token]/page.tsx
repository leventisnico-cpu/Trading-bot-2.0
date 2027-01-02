import type { Metadata } from "next";
import { createHash } from "node:crypto";
import { and, eq, gt, isNull } from "drizzle-orm";
import { ActionForm } from "@/components/forms";
import { LoginFields, Narrow } from "@/components/shell";
import { joinBusiness } from "@/lib/actions";
import { getDb } from "@/lib/db";
import { business, member } from "@/lib/schema";

export const metadata: Metadata = { title: "Join" };

export default async function JoinPage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  const db = await getDb();
  const [invited] = await db
    .select({ name: member.name })
    .from(member)
    .where(and(eq(member.inviteHash, createHash("sha256").update(token).digest("hex")), gt(member.inviteExpiresAt, new Date()), isNull(member.userId)));
  if (!invited) {
    return <Narrow title="This link no longer works" intro="Invite links work once and last 7 days. Ask your partner for a new one."><a href="/login">Go to sign in</a></Narrow>;
  }
  const [b] = await db.select({ name: business.name }).from(business);
  return (
    <Narrow title={`Welcome, ${invited.name}`} intro={`Create your login for ${b.name}.`}>
      <ActionForm action={joinBusiness} submit="Create login" className="stack">
        <input type="hidden" name="token" value={token} />
        <LoginFields />
      </ActionForm>
    </Narrow>
  );
}
