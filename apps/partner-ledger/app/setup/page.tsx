import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { ActionForm } from "@/components/forms";
import { LoginFields, Narrow } from "@/components/shell";
import { setUpBusiness } from "@/lib/actions";
import { isSetUp } from "@/lib/auth";
import { CURRENCIES } from "@/lib/money";

export const metadata: Metadata = { title: "Set up" };
export const dynamic = "force-dynamic";

export default async function SetupPage() {
  if (await isSetUp()) redirect("/login");
  return (
    <Narrow title="Set up your ledger" intro="One of you does this once, then invites the other two.">
      <ActionForm action={setUpBusiness} submit="Create ledger" className="stack">
        <label>Setup code<input name="code" required autoComplete="off" aria-describedby="code" /><small id="code">The SETUP_CODE value from your server settings.</small></label>
        <label>Business name<input name="business" required maxLength={80} /></label>
        <label>Currency<select name="currency">{CURRENCIES.map((c) => <option key={c}>{c}</option>)}</select></label>
        <label>Your name<input name="you" required maxLength={40} autoComplete="given-name" /></label>
        <div className="pair">
          <label>Second partner<input name="partner1" required maxLength={40} /></label>
          <label>Third partner<input name="partner2" required maxLength={40} /></label>
        </div>
        <LoginFields />
        <input type="hidden" name="timeZone" value="" />
      </ActionForm>
    </Narrow>
  );
}
