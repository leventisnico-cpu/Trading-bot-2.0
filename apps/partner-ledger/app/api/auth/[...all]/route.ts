import { getAuth } from "@/lib/auth";

// Sign-in is the only library endpoint this app exposes. Accounts are created in
// lib/actions.ts, after an invite is checked, so open sign-up must stay unreachable.
export async function POST(request: Request) {
  if (new URL(request.url).pathname !== "/api/auth/sign-in/email") return new Response("Not found", { status: 404 });
  return (await getAuth()).handler(request);
}
