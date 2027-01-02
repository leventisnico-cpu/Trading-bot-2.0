import Link from "next/link";
import type { ReactNode } from "react";
import { signOut } from "@/lib/actions";

export function Shell({ business, me, children }: { business: string; me: string; children: ReactNode }) {
  return (
    <>
      <header className="top">
        <Link href="/" className="brand">{business}</Link>
        <nav>
          <Link href="/partners">Partners</Link>
          <form action={signOut}><button className="link">Sign out {me}</button></form>
        </nav>
      </header>
      <main>{children}</main>
    </>
  );
}

export function Card({ title, children }: { title: string; children: ReactNode }) {
  return <section className="card"><h2>{title}</h2>{children}</section>;
}

export function Narrow({ title, intro, children }: { title: string; intro?: ReactNode; children: ReactNode }) {
  return <main className="narrow"><div className="card"><h1>{title}</h1>{intro && <p className="muted">{intro}</p>}{children}</div></main>;
}

export function LoginFields() {
  return (
    <>
      <label>Your email<input name="email" type="email" autoComplete="email" required maxLength={200} /></label>
      <label>Choose a password<input name="password" type="password" autoComplete="new-password" required minLength={10} maxLength={128} aria-describedby="pw" /><small id="pw">At least 10 characters.</small></label>
    </>
  );
}
