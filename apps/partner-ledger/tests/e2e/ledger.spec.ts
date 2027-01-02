import { type Browser, expect, type Page, test } from "@playwright/test";
import { addMonths, lastDayOf, monthOf, todayIn } from "../../lib/dates";

test.describe.configure({ mode: "serial" });

const thisMonth = monthOf(todayIn("America/New_York"));
const lastMonth = addMonths(thisMonth, -1);
const password = "correct horse battery";
let alex: Page, sam: Page, jo: Page;

const open = async (browser: Browser) => {
  const page = await (await browser.newContext()).newPage();
  page.on("dialog", (d) => d.accept());
  return page;
};
const card = (page: Page, title: string | RegExp) => page.locator("section", { has: page.getByRole("heading", { name: title, level: 2 }) });

async function add(page: Page, e: { what: string; amount: string; date?: string; paidBy?: string; without?: string[] }) {
  const form = card(page, "Add an expense");
  await form.getByLabel("What was it for?").fill(e.what);
  await form.getByLabel("Amount").fill(e.amount);
  if (e.date) await form.getByLabel("Date").fill(e.date);
  if (e.paidBy) await form.getByLabel("Who paid?").selectOption({ label: e.paidBy });
  for (const name of e.without ?? []) await form.getByRole("checkbox", { name }).uncheck();
  await form.getByRole("button", { name: "Add expense" }).click();
}

test.beforeAll(async ({ browser }) => {
  [alex, sam, jo] = [await open(browser), await open(browser), await open(browser)];
});

test("a stranger cannot set up, sign up or look inside", async ({ page, request }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/setup$/);
  await fillSetup(page, "wrong-code");
  await expect(page.getByText("That setup code is not right.")).toBeVisible();
  await expect(page.getByLabel("Group name")).toHaveValue("Northside Studio"); // typing is kept
  const signUp = await request.post("/api/auth/sign-up/email", { data: { name: "X", email: "x@example.com", password } });
  expect(signUp.status()).toBe(404);
});

async function fillSetup(page: Page, code: string) {
  await page.getByLabel("Setup code").fill(code);
  await page.getByLabel("Group name").fill("Northside Studio");
  await page.getByLabel("Your name").fill("Alex");
  await page.getByLabel("Second person").fill("Sam");
  await page.getByLabel("Third person").fill("Jo");
  await page.getByLabel("Your email").fill("alex@example.com");
  await page.getByLabel("Choose a password").fill(password);
  await page.getByRole("button", { name: "Create ledger" }).click();
}

test("three people each get their own login", async ({ page }) => {
  await alex.goto("/setup");
  await fillSetup(alex, "test-code");
  await expect(alex).toHaveURL(/\/people$/);

  for (const [partner, name] of [[sam, "Sam"], [jo, "Jo"]] as const) {
    await alex.getByRole("button", { name: `link for ${name}` }).click();
    const input = alex.locator("li", { hasText: name }).getByLabel("Send them this link");
    const link = await input.inputValue();
    await partner.goto(link);
    await expect(partner.getByRole("heading", { name: `Welcome, ${name}` })).toBeVisible();
    await partner.getByLabel("Your email").fill(`${name.toLowerCase()}@example.com`);
    await partner.getByLabel("Choose a password").fill(password);
    await partner.getByRole("button", { name: "Create login" }).click();
    await expect(card(partner, "Who owes who")).toBeVisible();
    await page.goto(link);
    await expect(page.getByText("This link no longer works")).toBeVisible(); // works once
  }
});

test("expenses added by one person are still there, for everyone, after a reload", async () => {
  await alex.goto("/");
  await add(alex, { what: "Office rent", amount: "1,000.00" });
  await expect(alex.getByRole("status")).toContainText("Saved to");
  await sam.goto("/");
  await add(sam, { what: "Client lunch", amount: "90", without: ["Jo"] });
  await expect(sam.getByRole("status")).toContainText("Saved to");

  // Rent: Alex 333.34, Sam 333.33, Jo 333.33. Lunch: Alex 45, Sam 45.
  // Alex +621.66, Sam -288.33, Jo -333.33.
  for (const page of [alex, sam, jo]) await page.goto("/");
  await expect(card(alex, "Who owes who")).toContainText("Sam owes you $288.33");
  await expect(card(alex, "Who owes who")).toContainText("Jo owes you $333.33");
  await expect(card(sam, "Who owes who")).toContainText("You owe Alex $288.33");
  await expect(card(jo, "Who owes who")).toContainText("You owe Alex $333.33");
  await expect(card(jo, "$1,090.00 spent")).toBeVisible();
});

test("bad input is refused and what was typed is kept", async () => {
  await add(alex, { what: "Typo", amount: "12.345", paidBy: "Sam" });
  const form = card(alex, "Add an expense");
  await expect(form.getByRole("alert")).toHaveText("Enter an amount such as 42.50.");
  await expect(form.getByLabel("What was it for?")).toHaveValue("Typo");
  await expect(form.getByLabel("Who paid?").locator("option:checked")).toHaveText("Sam");
  await add(alex, { what: "Later", amount: "5", date: lastDayOf(addMonths(thisMonth, 1)) });
  await expect(form.getByRole("alert")).toContainText("in the future");
});

test("a person can only change what they added", async ({ browser }) => {
  await alex.goto("/");
  const url = (await alex.getByRole("link", { name: "Edit Office rent" }).getAttribute("href"))!;
  await expect(sam.getByRole("link", { name: "Edit Office rent" })).toHaveCount(0);
  expect((await sam.request.get(url)).status()).toBe(404);

  // Sam submits his own edit form with Alex's expense id put in by hand.
  await sam.goto("/");
  await sam.getByRole("link", { name: "Edit Client lunch" }).click();
  const id = sam.locator('input[name="id"]');
  await expect(id).toHaveCount(2);
  for (const i of [0, 1]) await id.nth(i).evaluate((el: HTMLInputElement, v) => (el.value = v), url.split("/").pop()!);
  await sam.getByRole("button", { name: "Save changes" }).click();
  await expect(sam.getByText("Only the person who added this expense can change it.")).toBeVisible();
  await sam.getByRole("button", { name: "Delete expense" }).click();
  await expect(sam.getByText("Only the person who added this expense can delete it.")).toBeVisible();

  const stranger = await open(browser);
  for (const path of ["/", url, "/people"]) {
    await stranger.goto(path);
    await expect(stranger).toHaveURL(/\/login$/);
  }
});

test("at month end, debts are shown, marked as paid once, and can be undone", async () => {
  await jo.goto(`/?month=${lastMonth}`);
  await add(jo, { what: "Insurance", amount: "300" }); // date defaults to that month
  await expect(jo.getByText(/^Saved to/)).toBeVisible(); // before anyone else looks
  await alex.goto("/");
  await alex.getByText("Still to settle").getByRole("link").click();
  await expect(alex).toHaveURL(new RegExp(`month=${lastMonth}`));
  const owes = card(alex, "Who owes who");
  await expect(owes).toContainText("This month is over");
  await expect(owes).toContainText("You owe Jo $100.00");
  await expect(owes).toContainText("Sam owes Jo $100.00");
  await expect(owes.getByRole("button", { name: "Mark as paid" })).toHaveCount(1); // not Sam's debt

  // Jo has the page open too. Both mark it: it must count once.
  await jo.goto(`/?month=${lastMonth}`);
  await owes.getByRole("button", { name: "Mark as paid" }).click();
  await expect(owes).toContainText("You paid Jo $100.00");
  await card(jo, "Who owes who").locator("li", { hasText: "Alex owes you" }).getByRole("button").click();
  await expect(card(jo, "Who owes who")).toContainText("Alex paid you $100.00");
  await alex.reload();
  await expect(owes.getByText("You paid Jo")).toHaveCount(1);
  await expect(owes).not.toContainText("You owe");

  await sam.goto(`/?month=${lastMonth}`);
  await sam.getByRole("button", { name: "Mark as paid" }).click();
  await expect(card(sam, "Who owes who")).toContainText("All square");
  await sam.goto("/");
  await expect(sam.getByText("Still to settle")).toHaveCount(0);
  await sam.goto(`/?month=${lastMonth}`);
  await sam.getByRole("button", { name: "Undo" }).click();
  await expect(card(sam, "Who owes who")).toContainText("You owe Jo $100.00");
});

test("an expense can be corrected and deleted by the person who added it", async () => {
  await sam.goto("/");
  await sam.getByRole("link", { name: "Edit Client lunch" }).click();
  await expect(sam.getByRole("heading", { name: "Edit expense" })).toBeVisible(); // the home page has an Amount field too
  await sam.getByLabel("Amount").fill("60");
  await sam.getByRole("button", { name: "Save changes" }).click();
  await expect(card(sam, "Who owes who")).toContainText("You owe Alex $303.33");
  await sam.getByRole("link", { name: "Edit Client lunch" }).click();
  await sam.getByRole("button", { name: "Delete expense" }).click();
  await expect(card(sam, "Who owes who")).toContainText("You owe Alex $333.33");
  await expect(card(sam, "Expenses")).not.toContainText("Client lunch");
});

test("signing out, signing back in, and guessing passwords", async () => {
  await jo.getByRole("button", { name: "Sign out" }).click();
  await expect(jo).toHaveURL(/\/login$/);
  await jo.goto("/people");
  await expect(jo).toHaveURL(/\/login$/);

  const signIn = async (email: string, pass: string) => {
    await jo.getByLabel("Email").fill(email);
    await jo.getByLabel("Password").fill(pass);
    const answered = jo.waitForResponse(/sign-in/);
    await jo.getByRole("button", { name: "Sign in" }).click();
    return (await answered).status();
  };
  expect(await signIn("nobody@example.com", "wrong password")).toBe(401);
  await expect(jo.locator("form").getByRole("alert")).toHaveText("That email and password do not match.");
  expect(await signIn("jo@example.com", "wrong password")).toBe(401);
  await expect(jo.locator("form").getByRole("alert")).toHaveText("That email and password do not match.");
  expect(await signIn("jo@example.com", password)).toBe(200);
  await expect(card(jo, "Who owes who")).toContainText("You owe Alex $333.33");

  let last = 0;
  for (let i = 0; i < 10; i++) last = (await jo.request.post("/api/auth/sign-in/email", { data: { email: "alex@example.com", password: "guess" + i } })).status();
  expect(last).toBe(429);
});
