/* Drives the app in a real browser: import, search, read, reload, note, connect, delete.
 *   node tests/e2e.cjs [screenshot folder]     (needs Playwright; set PYTHON if python3 is not the name) */
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const assert = require("assert");
const fs = require("fs"), os = require("os"), path = require("path");

const shots = process.argv[2], PORT = 8799, url = `http://localhost:${PORT}/`;
const home = fs.mkdtempSync(path.join(os.tmpdir(), "throughline-"));
const at = Date.UTC(2026, 2, 1) / 1000;
// Sample chats, invented for this test.
const SAMPLE = [
  ["Pricing the booking tool", "What should I charge dental clinics for the booking tool?", "Start with one monthly price of $49 per clinic and raise it once ten clinics have paid. Dental clinics compare it with a receptionist hour."],
  ["Cold email to dental clinics", "Write a cold email to dental clinics about missed calls.", "Lead with missed calls: each one is a lost patient. Offer a two week trial of the booking tool."],
  ["Booking tool launch plan", "Plan the booking tool launch for March.", "Week one: five dental clinics you already know. Week two: cold email. Keep a list of missed calls as proof."],
  ["Sourdough keeps going flat", "Why is my sourdough flat?", "Your sourdough starter is probably weak. Feed the starter twice a day and use warm water."],
  ["Reviving a sourdough starter", "My sourdough starter smells like acetone. <img src=x onerror=alert(1)>", "It is hungry. Discard half the starter, then feed it flour and warm water."],
  ["Marathon training block", "Build me a marathon training plan around a sore knee.", "Keep the long run under ninety minutes until the knee settles, then add hill repeats."],
  ["Knee pain after long run", "My knee hurts after every long run.", "Cut the long run by a third and add hill repeats later. See a physio if it lasts two weeks."],
].map(([name, q, a], i) => ({ uuid: `u${i}`, name, created_at: new Date((at + i * 864000) * 1000).toISOString(), chat_messages: [
  { sender: "human", text: q }, { sender: "assistant", text: a }] }));

(async () => {
  const app = spawn(process.env.PYTHON || "python3", [path.join(__dirname, ".."), "serve", "--no-browser", "--port", PORT],
    { env: { ...process.env, THROUGHLINE_HOME: home }, stdio: "inherit" });
  let browser;
  try {
    for (let i = 0; i < 50 && !(await fetch(url).catch(() => null)); i++) await new Promise((r) => setTimeout(r, 100));
    browser = await chromium.launch();
    const page = await browser.newPage({ viewport: { width: 1100, height: 760 }, deviceScaleFactor: 2 });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    const snap = (name) => shots && page.screenshot({ path: path.join(shots, `${name}.png`), fullPage: true });
    if (shots) fs.mkdirSync(shots, { recursive: true });

    await page.goto(url);
    await page.getByText("Nothing here yet").waitFor();
    await page.getByRole("link", { name: "Add something" }).click();
    await page.setInputFiles("#files", { name: "conversations.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(SAMPLE)) });
    await page.getByText("7 added").waitFor();
    await snap("add");

    await page.getByRole("link", { name: "Search", exact: true }).click();
    await page.getByLabel("Search your record").fill("what price did we pick for clinics?");
    await page.keyboard.press("Enter");
    await page.getByText("best match first").waitFor();
    assert.equal(await page.locator(".hit h3").first().textContent(), "Pricing the booking tool");
    await snap("search");
    await page.reload();
    await page.locator(".hit h3 a").first().click();
    await page.getByText("$49 per clinic").waitFor();
    await page.getByRole("heading", { name: "Related" }).waitFor();
    await snap("entry");

    await page.goto(url + "#/topics");
    await page.locator("svg.map").waitFor();
    await snap("topics");
    await page.locator(".chips a").first().click();
    await page.locator(".hit").first().waitFor();

    await page.goto(url + "#/add");
    await page.getByLabel("New note").fill("Decided: launch in Lisbon");
    await page.getByRole("button", { name: "Save note" }).click();
    await page.getByRole("heading", { name: "Decided: launch in Lisbon" }).waitFor();
    page.once("dialog", (d) => d.accept());
    await page.getByRole("button", { name: "Delete" }).click();
    await page.getByText("7 entries in your record").waitFor();

    await page.goto(url + "#/connect");
    const allow = page.getByLabel("Let connected assistants read my record");
    assert.equal(await allow.isChecked(), false, "assistant access must start off");
    const saved = page.waitForResponse("**/api/assistants");
    await allow.check();
    await saved;
    await page.reload();
    await allow.waitFor();
    assert.equal(await allow.isChecked(), true);
    await snap("connect");

    await page.setViewportSize({ width: 390, height: 844 });
    for (const view of ["", "topics", "add", "connect"]) {
      await page.goto(url + "#/" + view);
      await page.locator("h1").waitFor();
      await page.waitForTimeout(200);
      if (view === "topics") await page.reload(); // the map is drawn for the width it opens at
      await page.locator(view === "topics" ? "svg.map" : "h1").waitFor();
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth), `#/${view} scrolls sideways on a phone`);
      await snap(`phone-${view || "search"}`);
    }
    assert.deepEqual(errors, []);
    console.log("e2e passed");
  } finally {
    await browser?.close();
    app.kill();
    await new Promise((r) => app.once("exit", r));
    fs.rmSync(home, { recursive: true, force: true });
  }
})().catch((e) => { console.error(e); process.exitCode = 1; });
