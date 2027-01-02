"use strict";
const main = document.getElementById("main");
const SOURCE = { chatgpt: "ChatGPT", claude: "Claude", file: "Note file", note: "Quick note" };

/** Build an element. Text always goes in as text, never as HTML, because imported words are untrusted. */
function el(tag, props = {}, ...children) {
  const svg = ["svg", "line", "circle", "text", "g"].includes(tag) || props.svg;
  const node = svg ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "svg" || value === false || value == null) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat().filter((c) => c != null && c !== false));
  return node;
}

async function api(path, { method = "GET", body, raw } = {}) {
  let response;
  try {
    response = await fetch(path, { method, headers: method === "GET" ? {} : { "X-Throughline": "1" },
      body: raw ?? (body && JSON.stringify(body)) });
  } catch {
    throw new Error("Throughline is not running. Start it again, then reload this page.");
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

const day = (at) => new Date(at * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
const plural = (n, one, many = one + "s") => `${n.toLocaleString()} ${n === 1 ? one : many}`;
const search = (params) => "#/?" + new URLSearchParams(params);
const topicLink = (topic) => "#/topic?" + new URLSearchParams({ name: topic });
const chips = (topics) => el("div", { class: "chips" }, topics.map((t) => el("a", { class: "chip", href: topicLink(t) }, t)));

function highlighted(text) {
  return text.split("\x02").flatMap((piece, i) => {
    if (i === 0) return [piece];
    const [hit, rest = ""] = piece.split("\x03");
    return [el("mark", {}, hit), rest];
  });
}

function card(hit) {
  const at = hit.passage_id ? `?at=${hit.passage_id}` : "";
  return el("article", { class: "card hit" },
    el("h3", {}, el("a", { href: `#/entry/${hit.id}${at}` }, hit.title)),
    el("div", { class: "soft small" }, `${SOURCE[hit.source]} · ${day(hit.at)}`,
      hit.matches > 1 ? ` · ${hit.matches} matching passages` : ""),
    hit.snippet && el("p", {}, el("span", { class: "soft" }, hit.author === "me" ? "You: " : "AI: "), highlighted(hit.snippet)),
    chips(hit.topics));
}

/** Each page returns what to show. */
const pages = {
  async ""(_, params) {
    const q = params.get("q") || "";
    const status = await api("/api/status");
    if (!status.total) {
      return [el("h1", {}, "Find anything you have ever worked out"),
        el("p", { class: "soft" }, "Throughline keeps your AI chats and notes in one private place on this computer, and lets you search them all at once."),
        el("div", { class: "card" }, el("p", {}, "Nothing here yet. Bring in a ChatGPT or Claude export, some notes, or write your first note."),
          el("a", { class: "button main", href: "#/add" }, "Add something"))];
    }
    const input = el("input", { type: "search", name: "q", value: q, placeholder: "What did I decide about…", "aria-label": "Search your record" });
    const source = el("select", { name: "source", "aria-label": "Where from" }, el("option", { value: "" }, "Everywhere"),
      status.sources.map((s) => el("option", { value: s.source, selected: params.get("source") === s.source }, SOURCE[s.source])));
    const mine = el("input", { type: "checkbox", name: "author", value: "me", checked: params.get("author") === "me" });
    const go = (e) => {
      e?.preventDefault();
      const next = { q: input.value.trim(), source: source.value, author: mine.checked ? "me" : "" };
      location.hash = search(Object.fromEntries(Object.entries(next).filter(([, v]) => v)));
    };
    source.addEventListener("change", go);
    mine.addEventListener("change", go);
    const form = el("form", { onsubmit: go, role: "search" },
      el("div", { class: "search" }, input, el("button", { class: "main" }, "Search")),
      el("div", { class: "filters" }, source, el("label", { class: "check" }, mine, "Only my words")));
    if (q) {
      const hits = await api("/api/search?" + params);
      return [el("h1", {}, "Search"), form,
        el("p", { class: "soft", role: "status" }, hits.length ? `${plural(hits.length, "result")}, best match first` : "Nothing matches. Try fewer or different words, or clear the filters."),
        hits.map(card)];
    }
    return [el("h1", {}, "Search"), form, el("p", { class: "soft" }, `${plural(status.total, "entry", "entries")} in your record, newest first`),
      await listing(params.get("source") ? { source: params.get("source") } : {})];
  },

  async topic(_, params) {
    return [el("h1", {}, params.get("name") || "Topic"),
      el("p", {}, el("a", { href: search({ q: `"${params.get("name")}"` }) }, "Search for every mention"), " · ", el("a", { href: "#/topics" }, "All topics")),
      await listing({ topic: params.get("name") || "" })];
  },

  async topics() {
    const { topics, links } = await api("/api/topics");
    if (topics.length < 3) {
      return [el("h1", {}, "Topics"), el("p", { class: "soft" }, "Topics appear once several of your entries share a subject. Add more chats or notes and they will show up here."),
        el("a", { class: "button main", href: "#/add" }, "Add something")];
    }
    return [el("h1", {}, "Topics"),
      el("p", { class: "soft" }, "Found in your chats and notes. Bigger means more entries, and a line means they come up together."),
      el("div", { class: "card" }, drawMap(topics, links)),
      el("h2", {}, "All of them"),
      el("div", { class: "chips" }, topics.map((t) => el("a", { class: "chip", href: topicLink(t.topic) }, `${t.topic} (${t.entries})`)))];
  },

  async entry(id, params) {
    const entry = await api(`/api/entries/${encodeURIComponent(id)}`);
    const remove = el("button", { class: "danger", onclick: async () => {
      if (!confirm(`Delete "${entry.title}" from your record? This cannot be undone.`)) return;
      try { await api(`/api/entries/${entry.id}`, { method: "DELETE" }); location.hash = "#/"; } catch (e) { alert(e.message); }
    } }, "Delete");
    const chat = entry.source === "chatgpt" || entry.source === "claude";
    return [el("h1", {}, entry.title), el("p", { class: "soft" }, `${SOURCE[entry.source]} · ${day(entry.created_at)}`), chips(entry.topics),
      entry.passages.map((p) => el("section", { class: `say ${p.author}${String(p.id) === params.get("at") ? " found" : ""}`, id: `p${p.id}` },
        chat && el("strong", { class: "small" }, p.author === "me" ? "You" : "AI"), el("div", { class: "text" }, p.text))),
      entry.related.length > 0 && el("h2", {}, "Related"),
      entry.related.map((r) => el("article", { class: "card hit" }, el("h3", {}, el("a", { href: `#/entry/${r.id}` }, r.title)),
        el("div", { class: "soft small" }, `${SOURCE[r.source]} · ${day(r.created_at)} · both about ${r.shared.join(", ")}`))),
      el("p", {}, remove)];
  },

  async add() {
    const status = await api("/api/status");
    const log = el("ul", { class: "log", "aria-live": "polite" });
    const files = el("input", { type: "file", id: "files", multiple: true, accept: ".zip,.json,.md,.markdown,.txt", onchange: (e) => bringIn([...e.target.files], log) });
    const folder = el("input", { type: "file", id: "folder", webkitdirectory: true, onchange: (e) => bringIn([...e.target.files], log) });
    const drop = el("div", { class: "drop",
      ondragover: (e) => { e.preventDefault(); drop.classList.add("over"); },
      ondragleave: () => drop.classList.remove("over"),
      ondrop: (e) => { e.preventDefault(); drop.classList.remove("over"); bringIn([...e.dataTransfer.files], log); } },
      el("p", {}, "Drop an export or notes here (.zip, .json, .md, .txt)"),
      el("div", { class: "row" }, files, el("label", { for: "files", class: "button main" }, "Choose files"), folder, el("label", { for: "folder", class: "button" }, "Choose a folder")));
    const text = el("textarea", { "aria-label": "New note", placeholder: "Write a note" });
    const problem = el("p", { class: "bad", role: "alert" });
    const save = el("form", { class: "card", onsubmit: async (e) => {
      e.preventDefault();
      try { location.hash = `#/entry/${(await api("/api/notes", { method: "POST", body: { text: text.value } })).id}`; } catch (err) { problem.textContent = err.message; }
    } }, text, problem, el("button", { class: "main" }, "Save note"));
    const erase = (s) => async () => {
      if (!confirm(`Delete all ${plural(s.n, "entry", "entries")} from ${SOURCE[s.source]}? This cannot be undone.`)) return;
      try { await api(`/api/sources/${s.source}`, { method: "DELETE" }); render(); } catch (e) { alert(e.message); }
    };
    return [el("h1", {}, "Add to your record"), drop, log,
      el("h2", {}, "Get your chats"),
      el("ol", {}, el("li", {}, "ChatGPT: Settings, then Data controls, then Export data."), el("li", {}, "Claude: Settings, then Privacy, then Export data."),
        el("li", {}, "Each sends you a download link. Drop the .zip here as it is. Import a newer one any time: only what changed is added.")),
      el("h2", {}, "Write a note"), save,
      status.total > 0 && [el("h2", {}, "In your record"),
        status.sources.map((s) => el("div", { class: "card row" }, el("div", {}, el("strong", {}, SOURCE[s.source]), el("div", { class: "soft small" }, `${plural(s.n, "entry", "entries")}, ${day(s.first)} to ${day(s.last)}`)),
          el("button", { class: "danger", onclick: erase(s), "aria-label": `Delete everything from ${SOURCE[s.source]}` }, "Delete"))),
        el("a", { class: "button", href: "/api/export", download: "throughline-export.zip" }, "Download everything as Markdown")],
      el("p", { class: "soft small" }, `Kept on this computer in ${status.folder}. It is not encrypted, so protect this computer with a password.`)];
  },

  async connect() {
    const status = await api("/api/status");
    const problem = el("p", { class: "bad", role: "alert" });
    const allow = el("input", { type: "checkbox", checked: status.assistants, onchange: async () => {
      try { allow.checked = (await api("/api/assistants", { method: "POST", body: { allowed: allow.checked } })).assistants; problem.textContent = ""; }
      catch (e) { allow.checked = !allow.checked; problem.textContent = e.message; }
    } });
    const config = JSON.stringify(status.config, null, 2);
    const copy = el("button", { onclick: async () => {
      try { await navigator.clipboard.writeText(config); copy.textContent = "Copied"; } catch { copy.textContent = "Select the text and copy it"; }
    } }, "Copy");
    return [el("h1", {}, "Connect an assistant"),
      el("p", { class: "soft" }, "Claude and other assistants that support MCP can search your record, so you can ask “what did I decide about pricing in March?” and get an answer from your own words."),
      el("div", { class: "card" }, el("label", { class: "check" }, allow, el("strong", {}, "Let connected assistants read my record")), problem,
        el("p", { class: "small soft" }, "Off until you turn it on. They can search and read but never change anything. The passages they read are sent to that assistant’s company.")),
      el("h2", {}, "Set up Claude Desktop"),
      el("ol", {}, el("li", {}, "In Claude Desktop, open Settings, then Developer, then Edit Config."), el("li", {}, "Paste this in and save. If the file already lists other servers, add only the “throughline” part beside them."), el("li", {}, "Close Claude Desktop completely and open it again.")),
      el("pre", { tabindex: "0", "aria-label": "Configuration" }, config), copy];
  },
};

async function listing(filter) {
  const list = el("div");
  const more = el("button", { onclick: () => load().catch((e) => alert(e.message)) }, "Show more");
  let offset = 0;
  async function load() {
    const batch = await api("/api/recent?" + new URLSearchParams({ ...filter, offset }));
    offset += batch.length;
    list.append(...batch.map(card));
    more.hidden = batch.length < 30;
    if (!offset) list.append(el("p", { class: "soft" }, "Nothing here."));
  }
  await load();
  return [list, more];
}

async function bringIn(files, log) {
  const usable = files.filter((f) => /\.(zip|json|md|markdown|txt)$/i.test(f.name) && !/(^|\/)\./.test(f.webkitRelativePath));
  const say = (text, bad) => { const li = el("li", { class: bad ? "bad" : "" }, text); log.append(li); return li; };
  if (!usable.length) return say("None of those are .zip, .json, .md or .txt files.", true);
  const progress = say("Starting…");
  const total = { added: 0, updated: 0, unchanged: 0, skipped: 0 };
  for (const [i, file] of usable.entries()) {
    const name = file.webkitRelativePath || file.name;
    progress.textContent = `Reading ${name} (${i + 1} of ${usable.length})…`;
    try {
      const query = new URLSearchParams({ name, modified: Math.floor(file.lastModified / 1000) });
      const result = await api("/api/import?" + query, { method: "POST", raw: file });
      for (const key in total) total[key] += result[key] || 0;
    } catch (e) { say(`${name}: ${e.message}`, true); }
  }
  progress.textContent = "Finding topics…";
  try { await api("/api/topics/rebuild", { method: "POST", body: {} }); } catch (e) { say(e.message, true); }
  progress.replaceChildren(`Done: ${total.added} added, ${total.updated} updated, ${total.unchanged} already here`,
    total.skipped ? `, ${total.skipped} skipped because they were empty or unreadable. ` : ". ", el("a", { href: "#/" }, "Search your record"));
}

/** A small force layout: linked topics pull together, all topics push apart. */
function drawMap(topics, links) {
  const narrow = innerWidth < 600;
  const W = narrow ? 420 : 800, H = narrow ? 620 : 560, most = topics[0].entries;
  // Spread to suit the room each topic has, so few topics do not fly to the edges.
  const room = Math.min(90, 0.5 * Math.sqrt(W * H / topics.length)), PUSH = room * room * 0.16;
  const nodes = topics.map((t, i) => {
    const angle = i * 2.4, reach = 24 * Math.sqrt(i + 1);
    return { ...t, x: W / 2 + Math.cos(angle) * reach * 1.6, y: H / 2 + Math.sin(angle) * reach, r: 7 + 19 * Math.sqrt(t.entries / most) };
  });
  const byName = new Map(nodes.map((n) => [n.topic, n]));
  const edges = links.map((l) => ({ a: byName.get(l.a), b: byName.get(l.b), n: l.entries }));
  for (let step = 0; step < 300; step++) {
    const heat = 1 - step / 300;
    for (const n of nodes) { n.dx = (W / 2 - n.x) * 0.016 * (narrow ? 1.6 : 1); n.dy = (H / 2 - n.y) * 0.02; }
    for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
      const a = nodes[i], b = nodes[j], x = a.x - b.x || 0.1, y = (a.y - b.y || 0.1) * 1.7, d2 = x * x + y * y, push = PUSH / Math.max(d2, 100);
      a.dx += x * push * 0.5; a.dy += y * push * 0.5; b.dx -= x * push * 0.5; b.dy -= y * push * 0.5;
    }
    for (const { a, b } of edges) {
      const x = b.x - a.x, y = b.y - a.y, pull = 0.008;
      a.dx += x * pull; a.dy += y * pull; b.dx -= x * pull; b.dy -= y * pull;
    }
    for (const n of nodes) {
      const size = Math.hypot(n.dx, n.dy) || 1, move = Math.min(size, 18 * heat);
      n.x = Math.max(70, Math.min(W - 70, n.x + n.dx / size * move));
      n.y = Math.max(30, Math.min(H - 40, n.y + n.dy / size * move));
    }
  }
  return el("svg", { class: "map", viewBox: `0 0 ${W} ${H}`, "aria-label": "Map of your topics" },
    edges.map(({ a, b, n }) => el("line", { x1: a.x, y1: a.y, x2: b.x, y2: b.y, "stroke-opacity": Math.min(0.6, 0.12 * n), "stroke-width": Math.min(5, n) })),
    nodes.map((n) => el("a", { svg: true, href: topicLink(n.topic), "aria-label": `${n.topic}, ${plural(n.entries, "entry", "entries")}` },
      el("circle", { cx: n.x, cy: n.y, r: n.r }), el("text", { x: n.x, y: n.y + n.r + 15 }, n.topic))));
}

let turn = 0;
async function render() {
  const mine = ++turn;
  const [path, query = ""] = location.hash.replace(/^#\/?/, "").split("?");
  const [name, arg] = path.split("/");
  const page = Object.hasOwn(pages, name) ? pages[name] : () => [el("h1", {}, "Page not found"), el("a", { href: "#/" }, "Go to search")];
  document.querySelectorAll("nav a").forEach((a) => {
    const here = a.getAttribute("href") === `#/${name === "topic" ? "topics" : name}`;
    here ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current");
  });
  let content;
  try { content = await page(arg, new URLSearchParams(query)); }
  catch (e) { content = [el("h1", {}, "That did not work"), el("p", { class: "bad" }, e.message)]; }
  if (mine !== turn) return; // the user has already moved on
  main.replaceChildren(...content.flat(3).filter(Boolean));
  document.title = `${main.querySelector("h1").textContent} · Throughline`;
  const found = main.querySelector(".found");
  found ? found.scrollIntoView({ block: "center" }) : scrollTo(0, 0);
}
addEventListener("hashchange", render);
render();
