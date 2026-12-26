// Runs the real app.js against a stand-in page and server, then runs the steps given on stdin.
// Prints a JSON object with whatever the steps put in `out`.
import { readFileSync } from "node:fs";
import vm from "node:vm";
import { webcrypto } from "node:crypto";

const { steps, storage = {}, session = {}, blocked = false, hash = "", replies = {}, page = {} } = JSON.parse(readFileSync(0, "utf8"));

const elements = new Map();
const written = []; // everything that reaches innerHTML
function element(name) {
  const own = {
    name, value: "", textContent: "", className: "", dataset: {}, style: { setProperty() {} }, checked: false,
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    setAttribute() {}, removeAttribute() {}, addEventListener() {}, focus() {}, scrollIntoView() {}, closest: () => null, click() {}, querySelector: () => null, getBoundingClientRect: () => ({ top: 0, bottom: 0 }),
    setSelectionRange(start, end) { own.selected = own.value.slice(start, end); },
  };
  return new Proxy(own, {
    set(target, key, value) {
      if (key === "innerHTML") written.push(String(value));
      target[key] = value;
      return true;
    },
  });
}
const find = (selector) => elements.get(selector) || elements.set(selector, element(selector)).get(selector);
const stored = new Map(Object.entries(storage));
const handedOver = new Map(Object.entries(session));
const refuse = () => { throw new Error("Storage is blocked"); };
const storageOn = (map) => blocked
  ? { getItem: refuse, setItem: refuse, removeItem: refuse }
  : { getItem: (key) => map.get(key) ?? null, setItem: (key, value) => map.set(key, String(value)), removeItem: (key) => map.delete(key) };
const localStorage = storageOn(stored);
const sessionStorage = storageOn(handedOver);

const requests = [];
const copied = [];
const addresses = [];
async function fetch(url, options = {}) {
  const method = options.method || "GET";
  requests.push({ url, method, headers: { ...options.headers }, body: options.body ?? null });
  const path = url.split("?")[0];
  const match = Object.keys(replies).find((pattern) => new RegExp(`^${pattern}$`).test(`${method} ${path}`));
  const { status = 200, body = [], offline = false } = match ? replies[match] : {};
  if (offline) throw new TypeError("Failed to fetch");
  return { ok: status < 400, status, json: async () => structuredClone(body) };
}

// The page's own timers only run when a step calls `await tick(milliseconds)`.
const timers = new Map();
let clock = 0;
let lastTimer = 0;
const settle = () => new Promise((resolve) => setTimeout(resolve, 0));
async function tick(milliseconds) {
  const end = clock + milliseconds;
  await settle();
  for (;;) {
    const [id, timer] = [...timers].filter(([, { at }]) => at <= end).sort(([, one], [, two]) => one.at - two.at)[0] || [];
    if (!timer) break;
    timers.delete(id);
    clock = timer.at;
    timer.run();
    await settle();
  }
  clock = end;
}
const window = { localStorage, sessionStorage, matchMedia: () => ({ matches: true, addEventListener() {} }), setTimeout: (run, wait = 0) => { timers.set(++lastTimer, { run, at: clock + wait }); return lastTimer; }, clearTimeout: (id) => timers.delete(id), cancelAnimationFrame() {}, requestAnimationFrame() {}, scrollBy() {} };
const context = vm.createContext({
  window, localStorage, fetch, crypto: webcrypto, console, URL, Blob, TextEncoder, TextDecoder, btoa, atob, performance, setTimeout,
  document: { querySelector: find, querySelectorAll: () => [], body: element("body"), documentElement: element("html"), createElement: element },
  location: { hash, origin: "https://speclint.example", pathname: "/" },
  history: { replaceState: (_, __, address) => addresses.push(address) },
  AbortController, tick,
  navigator: { onLine: true, clipboard: { writeText: async (text) => copied.push(text) } },
  FormData: class { constructor(form) { this.form = form; } get(name) { return this.form[name]; } },
  out: {}, replies, requests, copied, written, addresses, stored, handedOver, find,
});
for (const name of ["strictnessSelect", "domainSelect"]) find(`#${name}`).value = name === "strictnessSelect" ? "balanced" : "general";
// What the visitor's browser has in the form when the script starts: the page's own text, unless a test says otherwise.
const html = readFileSync(new URL("../frontend/static/index.html", import.meta.url), "utf8");
find("#specInput").value = html.match(/<textarea id="specInput"[^>]*>([^]*?)<\/textarea>/)[1];
find("#titleInput").value = html.match(/id="titleInput"[^>]*value="([^"]*)"/)[1];
for (const [selector, value] of Object.entries(page)) find(selector).value = value;
vm.runInContext(readFileSync(new URL("../frontend/static/sample.js", import.meta.url), "utf8"), context);
vm.runInContext(readFileSync(new URL("../frontend/static/app.js", import.meta.url), "utf8"), context);
await new Promise((resolve) => setTimeout(resolve, 20)); // the page's own first load
await vm.runInContext(`(async () => { ${steps} })()`, context);
process.stdout.write(JSON.stringify(context.out));
