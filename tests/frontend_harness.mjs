// Runs the real app.js against a stand-in page and server, then runs the steps given on stdin.
// Prints a JSON object with whatever the steps put in `out`.
import { readFileSync } from "node:fs";
import vm from "node:vm";
import { webcrypto } from "node:crypto";

const { steps, storage = {}, blocked = false, hash = "", replies = {} } = JSON.parse(readFileSync(0, "utf8"));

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
const refuse = () => { throw new Error("Storage is blocked"); };
const localStorage = blocked
  ? { getItem: refuse, setItem: refuse, removeItem: refuse }
  : { getItem: (key) => stored.get(key) ?? null, setItem: (key, value) => stored.set(key, String(value)), removeItem: (key) => stored.delete(key) };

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

const window = { localStorage, matchMedia: () => ({ matches: true, addEventListener() {} }), setTimeout: () => 0, clearTimeout() {}, cancelAnimationFrame() {}, requestAnimationFrame() {}, scrollBy() {} };
const context = vm.createContext({
  window, localStorage, fetch, crypto: webcrypto, console, URL, Blob, TextEncoder, TextDecoder, btoa, atob, performance, setTimeout,
  document: { querySelector: find, querySelectorAll: () => [], body: element("body"), documentElement: element("html"), createElement: element },
  location: { hash, origin: "https://speclint.example", pathname: "/" },
  history: { replaceState: (_, __, address) => addresses.push(address) },
  navigator: { clipboard: { writeText: async (text) => copied.push(text) } },
  FormData: class { constructor(form) { this.form = form; } get(name) { return this.form[name]; } },
  out: {}, replies, requests, copied, written, addresses, stored, find,
});
for (const name of ["strictnessSelect", "domainSelect"]) find(`#${name}`).value = name === "strictnessSelect" ? "balanced" : "general";
vm.runInContext(readFileSync(new URL("../frontend/static/app.js", import.meta.url), "utf8"), context);
await new Promise((resolve) => setTimeout(resolve, 20)); // the page's own first load
await vm.runInContext(`(async () => { ${steps} })()`, context);
process.stdout.write(JSON.stringify(context.out));
