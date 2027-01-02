// Creates .env.local with fresh secrets. Never overwrites an existing one.
import { randomBytes } from "node:crypto";
import { existsSync, writeFileSync } from "node:fs";

if (existsSync(".env.local")) {
  console.log(".env.local already exists, leaving it alone.");
} else {
  const code = randomBytes(9).toString("base64url");
  writeFileSync(
    ".env.local",
    `BETTER_AUTH_SECRET=${randomBytes(32).toString("base64url")}\nBETTER_AUTH_URL=http://localhost:3000\nSETUP_CODE=${code}\nDATABASE_URL=\n`,
    { mode: 0o600 },
  );
  console.log(`Created .env.local. Your setup code is: ${code}`);
}
