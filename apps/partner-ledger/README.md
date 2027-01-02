# Partner Ledger

Three business partners log in, record who paid for what, and see who owes who each month.

- Each expense is split equally between the partners you tick. Odd cents go to whoever paid.
- Every calendar month is settled on its own. An unpaid past month stays flagged until it is marked as paid.
- Only the person who added an expense can change or delete it.
- Only the two people in a debt can mark it as paid. The app records payments; it does not move money.

## Run it on one computer

Needs Node 22 or newer.

```bash
npm install
npm run init       # creates .env.local and prints your setup code
npm run build
npm start          # http://localhost:3000
```

Open the page, enter the setup code, and name the three partners. Then create an invite link for
each of the others. Data is saved in `./data/db`. Use `npm run dev` while changing the code.

## Settings

| Variable | What it is |
|---|---|
| `BETTER_AUTH_SECRET` | 32 or more random characters that sign logins |
| `BETTER_AUTH_URL` | The exact address people open, such as `https://ledger.example.com` |
| `SETUP_CODE` | Needed once, to create the first account |
| `DATABASE_URL` | Postgres connection string. Empty means the local `./data/db` folder |

## Put it online

Your partners can only log in from their own devices once it is hosted. Any host that runs Node 22 works,
with a Postgres database from the same or another provider.

1. Create a Postgres database and turn on its daily backups.
2. Set the four variables above on the host. Use fresh values, not the ones from `.env.local`.
3. Build with `npm ci && npm run build`, start with `npm start`. Tables are created on first start.
4. Open the address straight away and finish setup.

The host must pass the visitor's address in `X-Forwarded-For`, as hosting platforms normally do. Login
attempts are limited per address; without it, all visitors share one limit.

## Forgotten password

The app sends no email, so whoever runs it resets passwords:

```bash
npm run reset-password -- someone@example.com
```

It prints a new random password and signs that person out everywhere. Stop the app first if you use the
local database. For the hosted one, run it with `DATABASE_URL` set.

## Tests

```bash
npm test            # calculations
npx playwright install chromium   # once
npm run test:e2e    # three partners using the real app, on a throwaway database
```

Set `TEST_DATABASE_URL` to an **empty** Postgres database to run the browser tests against Postgres.

## After changing `lib/schema.ts`

Run `npm run db:generate` and commit the new file in `drizzle/`. The app applies it on the next start.

## Next

Email reminder at month end, unequal splits, receipt photos, spreadsheet export, adding or removing partners.
