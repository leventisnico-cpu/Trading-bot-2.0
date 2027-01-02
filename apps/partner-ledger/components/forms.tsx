"use client";

import { type ReactNode, startTransition, useActionState, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import type { FormState } from "@/lib/actions";

type Action = (state: FormState, data: FormData) => Promise<FormState>;

/**
 * A form that keeps what was typed when the server refuses it, and empties itself
 * after a save. (React clears a form after every action, mistakes included.)
 */
export function ActionForm(props: { action: Action; submit: string; busy?: string; confirm?: string; buttonClass?: string; className?: string; children?: ReactNode }) {
  const [state, dispatch, pending] = useActionState(props.action, {});
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => {
    if (state.saved) form.current?.reset();
  }, [state]);
  return (
    <form
      ref={form}
      action={dispatch}
      className={props.className}
      onSubmit={(e) => {
        e.preventDefault();
        if (pending || (props.confirm && !window.confirm(props.confirm))) return;
        const data = new FormData(e.currentTarget);
        if (data.has("timeZone")) data.set("timeZone", Intl.DateTimeFormat().resolvedOptions().timeZone);
        startTransition(() => dispatch(data));
      }}
    >
      {props.children}
      <button className={props.buttonClass ?? "primary"} disabled={pending}>
        {pending ? (props.busy ?? "Working…") : props.submit}
      </button>
      {state.error && <p role="alert" className="error">{state.error}</p>}
      {state.saved && !pending && <p role="status" className="saved">{state.saved}</p>}
      {state.link && <InviteLink link={state.link} />}
    </form>
  );
}

function InviteLink({ link }: { link: string }) {
  const [copied, setCopied] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  return (
    <div className="invite">
      <label>
        Send them this link. It works once, for 7 days.
        <input ref={input} readOnly value={link} onFocus={(e) => e.currentTarget.select()} />
      </label>
      <button
        type="button"
        className="secondary"
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(link);
            setCopied(true);
          } catch {
            input.current?.select(); // clipboard blocked: leave it selected for a manual copy
          }
        }}
      >
        {copied ? "Copied" : "Copy link"}
      </button>
    </div>
  );
}

export function LoginForm() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <form
      method="post"
      className="stack"
      onSubmit={async (e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        setBusy(true);
        setError("");
        try {
          const res = await fetch("/api/auth/sign-in/email", {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: JSON.stringify({ email: String(data.get("email")).trim(), password: data.get("password") }),
          });
          if (res.ok) return router.replace("/");
          setError(
            res.status === 429
              ? "Too many attempts. Wait a minute and try again."
              : res.status < 500
                ? "That email and password do not match."
                : "The server had a problem. Try again shortly.",
          );
        } catch {
          setError("Could not reach the server. Check your connection.");
        }
        setBusy(false);
      }}
    >
      <label>Email<input name="email" type="email" autoComplete="email" required /></label>
      <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
      <button className="primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      {error && <p role="alert" className="error">{error}</p>}
    </form>
  );
}
