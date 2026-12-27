// Writes backend/app/notes.json from the idea tool's own questions. Run it after changing twists.js or AI_PARTS in ask.js:
// node scripts/build_notes.mjs
//
// The page only sends the ids of the questions it would ask, and the server looks their words up in this file. So a
// visitor can't put words of their own into what the AI service is told.
import { readFileSync, writeFileSync } from "node:fs";
import vm from "node:vm";

const from = (path) => readFileSync(new URL(`../${path}`, import.meta.url), "utf8");
const context = vm.createContext({});
vm.runInContext(from("frontend/static/idea/twists.js"), context);
const twists = vm.runInContext("TWISTS", context);
const parts = vm.runInContext(from("frontend/static/idea/ask.js").match(/const AI_PARTS = (\[[^\]]*\])/)[1], context);

const situations = {};
for (const { id, name, cards } of twists) {
  const questions = Object.fromEntries(cards.map((card) => [card.id, card.ask.replaceAll("{period}", "month")]));
  if (situations[id] || Object.keys(questions).length !== cards.length) throw new Error(`Two situations or questions share an id: ${id}`);
  situations[id] = { name: name[0].toUpperCase() + name.slice(1), questions };
}

const text = `${JSON.stringify({ parts, situations }, null, 1)}\n`;
if (process.argv.includes("--print")) process.stdout.write(text);
else writeFileSync(new URL("../backend/app/notes.json", import.meta.url), text);
