// Reads ideas with the idea tool's own scripts, without a page. Takes [{ app, idea, taps }] on stdin and prints what it would ask.
import { readFileSync } from "node:fs";
import vm from "node:vm";

const STATIC = new URL("../frontend/static/", import.meta.url);
const read = (name) => readFileSync(new URL(name, STATIC), "utf8");
const context = vm.createContext({ atob });
// Everything the page loads before the part that touches the page, in its order, and then the two big files
const scripts = [...read("idea.html").matchAll(/<script src="\/static\/(idea\/[\w-]+\.js)"/g)].map((match) => match[1]);
for (const name of [...scripts.slice(0, scripts.indexOf("idea/decide.js") + 1), "idea/meaning.js", "idea/features.js"]) vm.runInContext(read(name), context, { filename: name });

const run = vm.runInContext(`(({ app, idea, taps = [] }) => {
  openFeatures();
  state = fresh(idea, app);
  let now = resolve();
  const first = now.mode === "which" ? now.which.ask : now.mode;
  const offered = [];
  for (const tap of taps) {
    if (now.mode === "which") {
      const [label, app, what] = now.which.picks.find(([label]) => label === tap);
      state.which = { label, what };
      if (app) state.fix.app = app;
    } else {
      offered.push(...now.ranks.map(({ e }) => e.name));
      const entry = now.ranks.find(({ e }) => e.name === tap)?.e;
      if (!entry && tap !== "None of these") throw new Error("Not offered: " + tap);
      state.entry = entry ? entry.id : null;
    }
    now = resolve();
  }
  if (now.mode === "ask") offered.push(...now.ranks.map(({ e }) => e.name));
  return { mode: now.mode, first, offered, app: now.s.app, twists: (now.twists || []).map(({ w }) => w.id), questions: now.list.map(({ card }) => ({ now: card.rank === 1, ask: words(card.ask, card, now), choices: card.choices.map((choice) => words(choice.label, card, now)) })) };
})`, context);
process.stdout.write(JSON.stringify(JSON.parse(readFileSync(0, "utf8")).map(run)));
