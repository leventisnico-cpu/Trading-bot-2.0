#!/usr/bin/env node
/* Load an app in a real browser at phone and desktop size and report what is broken.
 *
 *   node check_app.cjs <url | file.html> [--path /x]... [--out dir] [--start "cmd"] [--cwd dir] [--timeout s]
 *                     [--storage-state session.json]   a signed-in session saved by Playwright
 *
 * Exit code: 0 clean, 1 problems found, 2 could not run the check.
 */
const fs = require("fs");
const path = require("path");
const { spawn } = require("child_process");
const { pathToFileURL } = require("url");
const { createRequire } = require("module");

const USAGE = 'usage: check_app.cjs <url | file.html> [--path /x]... [--out dir] [--start "cmd"] [--cwd dir] [--timeout seconds] [--storage-state session.json]';
const SIZES = { phone: { width: 390, height: 844 }, desktop: { width: 1280, height: 800 } };

class CannotRun extends Error {}

function parseArgs(argv) {
  const o = { paths: [], out: "app-check", cwd: ".", timeout: 60 };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith("--")) {
      if (o.target) throw new CannotRun(`unexpected argument: ${a}\n${USAGE}`);
      o.target = a;
      continue;
    }
    const key = a.slice(2);
    const value = argv[++i];
    if (!["path", "out", "start", "cwd", "timeout", "storage-state"].includes(key) || value === undefined) {
      throw new CannotRun(`bad option: ${a}\n${USAGE}`);
    }
    if (key === "path") o.paths.push(value);
    else o[key] = key === "timeout" ? Number(value) : value;
  }
  if (!o.target) throw new CannotRun(USAGE);
  if (!(o.timeout > 0)) throw new CannotRun("--timeout must be a positive number of seconds");
  return o;
}

function loadPlaywright(cwd) {
  const local = createRequire(path.join(path.resolve(cwd), "package.json"));
  for (const req of [require, local]) {
    for (const name of ["playwright", "@playwright/test"]) {
      try { return req(name); } catch (e) { if (e.code !== "MODULE_NOT_FOUND") throw e; }
    }
  }
  throw new CannotRun("Playwright is not installed. In the app folder: npm i -D playwright && npx playwright install chromium");
}

async function answers(url) {
  try { await fetch(url, { signal: AbortSignal.timeout(3000) }); return true; } catch { return false; }
}

async function startServer(o) {
  // Without this, a leftover server on the port would be checked instead of the app.
  if (await answers(o.target)) throw new CannotRun(`${o.target} already answers; stop that server or drop --start`);
  let log = "";
  const child = spawn(o.start, { cwd: o.cwd, shell: true, detached: process.platform !== "win32" });
  child.stdout.on("data", (d) => (log += d));
  child.stderr.on("data", (d) => (log += d));
  child.on("error", (e) => (log += e.message));
  const stop = () => {
    try {
      if (process.platform === "win32") spawn("taskkill", ["/pid", child.pid, "/T", "/F"]);
      else process.kill(-child.pid, "SIGTERM");
    } catch { /* already gone */ }
  };
  const end = Date.now() + o.timeout * 1000;
  while (Date.now() < end) {
    if (await answers(o.target)) return stop;
    if (child.exitCode !== null) break;
    await new Promise((r) => setTimeout(r, 300));
  }
  stop();
  throw new CannotRun(`the app did not answer at ${o.target}. Its output:\n${log.slice(-3000)}`);
}

// Runs inside the page.
function inspect() {
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== "hidden";
  };
  const label = (el) => `<${el.tagName.toLowerCase()}${el.id ? "#" + el.id : ""}${el.name ? ` name=${el.name}` : ""}>`;
  const unnamed = [];
  for (const el of document.querySelectorAll("button, a[href], input:not([type=hidden]), select, textarea")) {
    if (!shown(el)) continue;
    const byId = (el.getAttribute("aria-labelledby") || "").split(/\s+/).filter(Boolean)
      .map((id) => document.getElementById(id)?.textContent || "").join("");
    const isField = /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName);
    const isButton = el.tagName === "INPUT" && /^(submit|button|reset)$/.test(el.type);
    const text = isButton ? el.value || (el.type !== "button" && el.type) : isField
      ? [...(el.labels || [])].map((l) => l.textContent).join("")
      : el.textContent + [...el.querySelectorAll("img[alt], svg title, [aria-label]")]
          .map((n) => n.getAttribute("alt") || n.getAttribute("aria-label") || n.textContent).join("");
    const name = [el.getAttribute("aria-label"), byId, text, el.title, el.alt].find((t) => t && t.trim());
    if (!name) unnamed.push(label(el));
  }
  const root = document.documentElement;
  // Not window.innerWidth: phones zoom out to fit wide content, which would hide the overflow.
  const width = root.clientWidth;
  const overflow = root.scrollWidth - width;
  const wide = overflow > 1
    ? [...document.querySelectorAll("body *")].filter((e) => e.getBoundingClientRect().right > width + 1).slice(0, 3).map(label)
    : [];
  const visual = [...document.querySelectorAll("img, svg, canvas, video, input, button")].some(shown);
  return {
    blank: !document.body.innerText.trim() && !visual,
    title: document.title.trim(),
    viewport: !!document.querySelector("meta[name=viewport]"),
    unnamed, overflow, wide,
  };
}

async function checkPage(browser, url, sizeName, shot, storageState) {
  const problems = [];
  const context = await browser.newContext({
    viewport: SIZES[sizeName], isMobile: sizeName === "phone", hasTouch: sizeName === "phone", deviceScaleFactor: 2, storageState,
  });
  const page = await context.newPage();
  page.on("pageerror", (e) => problems.push(`script error: ${e.message}`));
  page.on("console", (m) => {
    // Failed loads are reported below with their address.
    if (m.type() === "error" && !m.text().startsWith("Failed to load resource")) problems.push(`console error: ${m.text()}`);
  });
  page.on("response", (r) => {
    if (r.status() >= 400 && !r.url().endsWith("/favicon.ico")) problems.push(`HTTP ${r.status()}: ${r.url()}`);
  });
  page.on("requestfailed", (r) => {
    const why = r.failure()?.errorText || "";
    if (why !== "net::ERR_ABORTED") problems.push(`request failed: ${r.url()} ${why}`);
  });
  try {
    await page.goto(url, { waitUntil: "load", timeout: 30000 });
    // Apps with open connections never go idle, so this wait may run out harmlessly.
    await page.waitForLoadState("networkidle", { timeout: 5000 }).catch(() => {});
    const [asked, got] = [new URL(url), new URL(page.url())];
    const tidy = (u) => u.pathname.replace(/\/$/, "");
    // Otherwise a sign-in page would pass for every private page behind it.
    if (asked.origin !== got.origin || tidy(asked) !== tidy(got)) {
      problems.push(`redirected to ${got.href}, so this page was not checked (if it needs sign-in, pass --storage-state)`);
    }
    const r = await page.evaluate(inspect);
    if (r.blank) problems.push("the page is blank");
    if (!r.title) problems.push("the page has no <title>");
    if (!r.viewport) problems.push("no viewport meta tag, so phones show a shrunken desktop page");
    if (r.overflow > 1) problems.push(`scrolls sideways by ${r.overflow}px: ${r.wide.join(", ")}`);
    if (r.unnamed.length) problems.push(`controls with no name for screen readers (a placeholder does not count, add a label): ${r.unnamed.join(", ")}`);
    await page.screenshot({ path: shot, fullPage: true });
  } catch (e) {
    problems.push(`could not load: ${e.message.split("\n")[0]}`);
  } finally {
    await context.close();
  }
  return [...new Set(problems)];
}

function slug(url) {
  const u = new URL(url);
  const name = u.protocol === "file:" ? path.basename(u.pathname, ".html") : u.pathname + u.hash;
  return name.replace(/[^\w]+/g, "-").replace(/^-|-$/g, "").slice(0, 50) || "home";
}

async function main() {
  const o = parseArgs(process.argv.slice(2));
  const isUrl = /^https?:\/\//.test(o.target);
  if (!isUrl) {
    if (!fs.existsSync(o.target)) throw new CannotRun(`no such file: ${o.target}`);
    if (o.start || o.paths.length) throw new CannotRun("--start and --path need a URL, not a file");
  }
  const session = o["storage-state"];
  if (session && !fs.existsSync(session)) throw new CannotRun(`no such file: ${session}`);
  const { chromium } = loadPlaywright(o.cwd);
  const urls = !isUrl ? [pathToFileURL(path.resolve(o.target)).href]
    : [o.target, ...o.paths.map((p) => new URL(p, o.target).href)];
  fs.mkdirSync(o.out, { recursive: true });

  const stop = o.start ? await startServer(o) : () => {};
  process.on("SIGINT", () => { stop(); process.exit(130); });
  let bad = 0;
  try {
    const browser = await chromium.launch();
    try {
      for (const [i, url] of urls.entries()) {
        for (const size of Object.keys(SIZES)) {
          const shot = path.join(o.out, `${i + 1}-${slug(url)}-${size}.png`);
          const problems = await checkPage(browser, url, size, shot, session);
          bad += problems.length;
          console.log(`${problems.length ? "FAIL" : "ok  "} ${size.padEnd(7)} ${url}`);
          problems.forEach((p) => console.log(`       - ${p}`));
          if (fs.existsSync(shot)) console.log(`       ${shot}`);
        }
      }
    } finally { await browser.close(); }
  } finally { stop(); }
  console.log(bad ? `\n${bad} problem(s) found.` : "\nPages load cleanly. Now look at the screenshots and test the core loop.");
  return bad ? 1 : 0;
}

main().then((c) => process.exit(c)).catch((e) => {
  console.error(e instanceof CannotRun ? e.message : e);
  process.exit(2);
});
