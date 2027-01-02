import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { LoginForm } from "@/components/forms";
import { Narrow } from "@/components/shell";
import { currentMember, isSetUp } from "@/lib/auth";

export const metadata: Metadata = { title: "Sign in" };
export const dynamic = "force-dynamic";

export default async function LoginPage() {
  if (!(await isSetUp())) redirect("/setup");
  if (await currentMember()) redirect("/");
  return <Narrow title="Sign in" intro="New here? Use the invite link your partner sent you."><LoginForm /></Narrow>;
}
