# Security, by feature

Read the part that matches what you are building.

## Accounts and other people's data

- Use a maintained auth library or service. Cookies: `HttpOnly`, `Secure`, `SameSite=Lax`.
- Decide who may create an account. Libraries often leave sign-up open. For a private group, close
  it, use single-use invite links, and protect creation of the first account with a setup code.
- Plan password resets before handover. With no email service connected, provide a command that
  the owner can run, and say so.
- Filter every query by the signed-in user: `where id = ? and owner_id = ?`. Fetching by id alone
  is the most common serious hole in new apps.
- For shared data, filter by group membership instead, and decide who may edit whose records.
- Test it: sign in as user B, request user A's record, expect 404.
- Limit repeated sign-in attempts, and test it: a library's limit may cover only its own web
  endpoint and not a login you call from the server. Give the same message for a wrong email and a wrong password.
- Collect only the data the app uses, and give users a way to delete it. In a
  shared ledger, remove the personal details and keep the entries that others rely on.

## Payments

- Use the provider's hosted checkout (Stripe Checkout, for example). Card numbers never touch
  your server.
- The browser sends a product id. The server looks up the price.
- Unlock access from the provider's **webhook**, with its signature verified, never from the
  "thank you" page, which anyone can open.
- Webhooks arrive twice and out of order. Record each event id and ignore repeats.
- Build in test mode. Switching to live keys is the user's step.

## Input, files and outside addresses

- Use parameterised queries; never build SQL from strings.
- Let the framework escape output. Avoid `innerHTML` and `dangerouslySetInnerHTML` with user text.
- Uploads: limit size, check the type on the server, generate the file name, store outside the
  web root.
- If the server fetches a URL that a user supplied, block private and internal addresses.

## AI features

- Call the model from the server. Look up current model names and API usage; do not rely on memory.
- Cap length per request and spend per user, or one visitor can run up the bill.
- Treat model output as untrusted input: escape it, validate any JSON, and do not let it trigger
  payments, deletions or messages without the user confirming.
- Text the model reads (web pages, emails, files) can contain instructions. Give the model only
  the tools and data that the current user is allowed to use.

## Before it goes public

- `git log -p | grep -iE "api[_-]?key|secret|password"` shows nothing real. If it does, replace the
  key: removing it from the code is not enough.
- `npm audit --omit=dev` or `pip-audit` has no serious finding left unexplained.
- Errors shown to users contain no stack traces.
- Backups exist for any data the user would miss.
