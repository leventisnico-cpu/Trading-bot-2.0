# Shared Ledger

Three people who share costs log in, record who paid for what, and see who owes who each month.

- Each expense is split equally between the people you tick. Odd cents go to whoever paid.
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

Open the page, enter the setup code, and name the three people. Then create an invite link for
each of the others. Data is saved in `./data/db`. Use `npm run dev` while changing the code.

## Settings

| Variable | What it is |
|---|---|
| `BETTER_AUTH_SECRET` | 32 or more random characters that sign logins |
| `BETTER_AUTH_URL` | The exact address people open, such as `https://ledger.example.com`. Not needed on Vercel |
| `SETUP_CODE` | Needed once, to create the first account |
| `DATABASE_URL` | Postgres connection string. Empty means the local `./data/db` folder |
| `DATABASE_URL_UNPOOLED` | Only if `DATABASE_URL` goes through a connection pooler: the direct address |

## Put it online, free

For personal use this runs on Vercel's free plan with a free Neon Postgres database. Vercel's free plan
does not allow business use.

1. Sign in at vercel.com with GitHub, choose **Add New > Project**, and import this repository.
2. Set **Root Directory** to `apps/partner-ledger`. Leave the build settings alone.
3. Under **Environment Variables** add two:
   - `BETTER_AUTH_SECRET`: 40 or more random characters from a password generator.
   - `SETUP_CODE`: a code you make up. You type it once, in step 6.
4. Deploy. Pages show an error until the next step is done.
5. In the project open **Storage**, create a **Neon** Postgres database on the free plan, and connect it to the
   project. That sets `DATABASE_URL` and `DATABASE_URL_UNPOOLED`. Then open **Deployments** and redeploy the latest.
6. Open the project's `.vercel.app` address straight away, enter the setup code, and name the three people.
   Then create an invite link for each of the others.

The app creates its own tables. If you later add your own domain, set `BETTER_AUTH_URL` to it and redeploy.

The free database sleeps when idle, so the first page after a quiet spell is slower. It can be restored only
a few hours back, so keep your own copy now and then: `pg_dump "$DATABASE_URL_UNPOOLED" > ledger.sql`.

Any other host that runs Node 22 works too: set all four variables, build with `npm ci && npm run build`, and start
with `npm start`. It must pass the visitor's address in `X-Forwarded-For`, because login attempts are limited per address.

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
npm run test:e2e    # three people using the real app, on a throwaway database
```

Set `TEST_DATABASE_URL` to an **empty** Postgres database to run the browser tests against Postgres.

## After changing `lib/schema.ts`

Run `npm run db:generate` and commit the new file in `drizzle/`. The app applies it on the next start.

## Next

Email reminder at month end, unequal splits, receipt photos, spreadsheet export, adding or removing people.
