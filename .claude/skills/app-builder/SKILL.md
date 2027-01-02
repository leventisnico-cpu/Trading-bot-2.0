---
name: app-builder
description: >-
  Builds a complete, working app from an idea: picks the stack, writes the
  code, runs it in a real browser, fixes what breaks, and hands over something
  the user can open. Covers web apps, dashboards, internal tools, SaaS
  products, landing pages with a working backend, APIs, and mobile apps. Use
  whenever the user wants software made or extended: "build me an app", "make
  a tool that...", "I have an idea for a SaaS", "turn this script or
  spreadsheet into an app", "add login / payments / a dashboard to my app",
  "make an MVP", "ship this", even if they never say the word "app". Not for
  a one-off script, a static document, or placing trades.
---

# App builder

The user brings the goal; you do the work. Success is an app that runs and does
its main job, which you have watched it do. Code that should work is not that.

`${CLAUDE_SKILL_DIR}` below is this skill's folder.

## 1. Pin down the app

Work out these four things from the request, and from the repo if there is one:

- **Who** uses it, and where: phone, desktop, or both.
- **The core loop**: the one thing a user does start to finish ("add an expense,
  see what is left this month"). Everything else is secondary.
- **What it remembers**: the data, and whether it belongs to one person or many.
- **What it touches outside itself**: payments, email, other APIs, AI models.

Ask only when two readings would lead to different apps, and ask everything in
one go. Otherwise choose, and state the choice. People react to a running app far
better than to a list of questions.

Then tell the user in a few lines what version 1 does, what it leaves out, and the
stack. Keep going without waiting, unless they asked to approve a plan first.

Version 1 is the core loop, finished. Three half-built features are worth less than
one that works, so park the rest in a "Next" list.

## 2. Choose the stack

An existing app keeps its stack and conventions: read its README, CLAUDE.md and
package files first. For a new app take the smallest row that fits:

| The app needs | Use |
|---|---|
| One person, one device, no secrets | A single `index.html` with plain JavaScript and `localStorage` |
| Rich interface, no shared data | Vite + React + TypeScript |
| Accounts, shared data, payments or secret keys | Next.js + TypeScript + Postgres |
| Python at its core: data, models, trading | FastAPI, serving a small web front end |
| App store presence, camera, push notifications | Expo (React Native) + TypeScript |

Read `references/stacks.md` for setup commands and known traps once you have
picked a row other than the first.

Every layer you add is something the user must host, pay for and keep alive. Move
down the table because the app needs it, not because it might one day.

Put a new app in its own folder (`apps/<name>/` in a shared repo) so that it cannot
break what is already there.

## 3. Build in working slices

1. **Skeleton**: the app starts and shows a page. Run it now, while there is little to debug.
2. **Core loop**: input, to storage, to what the user sees, with real persistence.
3. **The unhappy paths**: empty, loading, error, and bad input.
4. **Looks**: one accent colour, a consistent spacing scale, readable type, phone layout.

Run the app after every slice. A fault found one slice later costs minutes; found at
the end, it hides among everything else.

Rules that save a rebuild:

- **Nothing fake that looks real.** No invented numbers, no button that does nothing, no
  "success" message for work that did not happen. If a part needs a key you lack, build the
  real call, show a clear "not connected" state, and tell the user what to supply. Label
  sample data as sample data on screen.
- **The server decides.** Check input and permissions on the server, on every route. Anything
  in the browser can be changed by the person using it, prices and user ids included.
- **Secrets stay on the server**, in environment variables, with a `.env.example` listing the
  names only. Add `.env` to `.gitignore` before the first commit, because git remembers.
- **Money is stored in whole cents**, and times in UTC. Floating point loses pennies.

If the app has accounts, payments, uploads, an AI feature or other people's data, read
`references/security.md` before writing that part.

## 4. Prove it works

With the app running, check the page itself:

```bash
node "${CLAUDE_SKILL_DIR}/scripts/check_app.cjs" http://localhost:3000 --out <folder for screenshots>
```

Or let it start and stop the server, or open a file:

```bash
node "${CLAUDE_SKILL_DIR}/scripts/check_app.cjs" http://localhost:3000 --start "npm run dev" --cwd apps/foo --out apps/foo/shots
node "${CLAUDE_SKILL_DIR}/scripts/check_app.cjs" apps/foo/index.html --out shots
```

It loads each page at phone and desktop size, saves screenshots, and fails on script
errors, failed requests, sideways scrolling, controls with no name, and blank pages. Add
more pages with `--path /settings`. Pages behind a sign-in redirect, which counts as a failure:
sign in once with Playwright, save the session with `context.storageState({ path })`, and pass
that file as `--storage-state`. It holds a live login, so keep it out of git. Look at the screenshots yourself: it cannot tell
whether a page is ugly or confusing.

A clean load does not prove the app does its job. So also write one automated test, in the
app's own test folder, that drives the core loop as a user would: do the thing, reload, and
confirm that the result is still there. If people share data, use a separate browser context
for each user and check what each can and cannot see. Run it against the production build
with a throwaway database. Cover the calculations with unit tests, especially
money and dates.

When something fails, find the cause and fix it there. Do not remove the check or catch and
hide the error. If you cannot fix it, say so in the handover.

## 5. Hand it over

- A `README.md`: what it is, how to run it, the variables it needs, how to deploy it.
- Show the user the app: screenshots, and the single file or a link if there is one.
- If several people must use it and it is not hosted, open with that: it works, but nobody
  else can reach it yet. Recommend one host and say what it costs; look up current prices.
- Commit and push the way the repo or session instructions say.

Creating accounts, buying anything, or putting an app on the public internet needs the
user's go-ahead for that step. Prepare everything up to it.

Finish with a short message:

1. What it does now, and how to open it.
2. What you checked, and anything that is not working or not connected.
3. What only the user can do, such as supplying a key.
4. The one next step you recommend.

If the app is meant to earn money, make that step the quickest way to learn whether someone
will pay, which is usually putting the core loop in front of real users and not another feature.
Never promise revenue.
