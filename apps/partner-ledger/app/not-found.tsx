import Link from "next/link";
import { Narrow } from "@/components/shell";

export default function NotFound() {
  return <Narrow title="Not found" intro="That page does not exist, or is not yours to change."><Link href="/">Back to expenses</Link></Narrow>;
}
