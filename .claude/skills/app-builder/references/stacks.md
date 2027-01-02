# Stacks: setup and traps

Versions move. Let the official starter choose them, and read the installed package's own
docs when an API does not behave as you remember.

- [Vite + React](#vite--react--typescript)
- [Next.js](#nextjs--typescript--database)
- [FastAPI](#fastapi)
- [Expo](#expo)
- [Working in a cloud container](#working-in-a-cloud-container)

## Vite + React + TypeScript

```bash
npm create vite@latest <name> -- --template react-ts
cd <name> && npm install
npm install -D vitest @testing-library/react jsdom
npm run dev            # port 5173
npm run build && npm run preview
```

- Variables starting `VITE_` are compiled into the page. Anyone can read them, so never a secret.
- Hosted under a subfolder, it needs `base` set in `vite.config.ts`, or it loads blank.
- Keep calculations in plain `.ts` files with no React, so they can be tested alone.

## Next.js + TypeScript + database

```bash
npx create-next-app@latest <name> --typescript --eslint --app --use-npm --disable-git --yes
npm install -D vitest  # on a peer conflict, raise @types/node to the version it asks for
npm run dev            # port 3000
npm run build && npm start
```

- **Database**: use an ORM with migrations, such as Drizzle or Prisma, and commit the
  migrations. Use Postgres from the start, because an app for several people always gets hosted
  and most serverless hosts discard local files. With no Postgres server to hand, PGlite runs
  it inside the app for local work. Only one process may open a PGlite folder at a time.
- `next build` runs pages that look static, and can open your database. Read `headers()` or
  `cookies()` first on per-user pages, and check that the build passes with no database.
- The starter's `.gitignore` has `.env*`, which hides `.env.example` too. Add `!.env.example`.
- The starter may turn on caching options that do not suit private pages. Read its config, and
  the docs it ships in `node_modules/next/dist/docs`.
- **Accounts**: use a maintained library or hosted service. Do not write password storage.
- Server Actions and route handlers are public endpoints. Each one checks the user itself;
  a check in the layout or middleware alone is not enough.
- `NEXT_PUBLIC_` variables are visible to everyone.
- Pages can be cached at build time. If data looks stale in production only, check that first.

## FastAPI

```bash
python -m venv .venv && . .venv/bin/activate
pip install "fastapi[standard]" pytest httpx
fastapi dev app/main.py   # port 8000, docs at /docs
```

- Describe inputs as Pydantic models, so bad input is refused before your code runs.
- For a small interface, serve one HTML page from FastAPI. That avoids a second server and CORS.
- A blocking call inside `async def` freezes every user. Use plain `def` for blocking work.
- Move slow work (over a few seconds) to a background job and let the page poll for it.

## Expo

```bash
npx create-expo-app@latest <name>
npx expo start --web   # checks most of the interface in a browser
npx expo install <pkg> # picks the version that matches the SDK
```

- A browser preview does not test camera, notifications or native gestures. Say so in the
  handover, and have the user open it on a phone.
- Anything inside the app can be extracted. Secret keys belong on a server.
- The app stores need the user's own paid developer accounts and a review. Say so early.

## Working in a cloud container

- The user cannot open `localhost` there. Show screenshots, or the page itself if it is one file.
- Files vanish with the container, so commit and push. A local database does not survive either.
- If an install fails on a blocked host, report the host instead of turning off security checks.
- If Playwright and a browser are already installed, use them. Do not download another.
