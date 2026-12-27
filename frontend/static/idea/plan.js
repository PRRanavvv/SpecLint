// Puts it together: an action on something inside an app gets questions about exactly that.
// A whole new feature ("group chat", "leaderboard") gets the library. If neither is clear, it asks what is meant instead of guessing.

const STRONG = new Set([
  "cancel",
  "undo",
  "change",
  "delete",
  "pause",
  "extend",
  "schedule",
  "transfer",
  "hide",
  "approve",
  "limit",
  "export",
  "save",
  "repeat",
  "report",
  "combine",
]);
const CLAUSE =
  /\b(is|are|was|were|has|have|had|gets?|got|says?|said|starts?|ends?|comes?|arrives?|leaves?|repl(?:y|ies)|accepts?|approves?|agrees?|confirms?|opens?|picks?|pays?|reach(?:es)?|finish(?:es)?|goes|sees?|reads?|sends?|does|do|can|closes?|\w{3,}ed)\b/i;

function phrases(s) {
  const person = s.kind === "person";
  const t = s.thing || "thing";
  const an = /^[aeiou]/.test(t) && !/^(?:uni|user|one)/.test(t) ? "an" : "a";
  const loose = /^(someone|somebody|people|strangers?)$/.test(t);
  const mass =
    s.many ||
    /^(money|attendance|feedback|premium|data|progress|history|balance|status|cashback|last seen|online status|search history|watch history|identity|laundry)$/.test(
      t,
    );
  const the = loose ? "that person" : `the ${t}`;
  const c = s.conds[0];
  const cond = c ? (CLAUSE.test(c.clause) ? c.clause : c.type === "before" ? `${c.clause} has passed` : c.clause) : "";
  const own = {
    who: s.who,
    the,
    a: loose ? "someone" : mass ? t : `${an} ${t}`,
    their: loose ? "that person" : `their ${t}`,
    it: s.many ? "them" : person ? "that person" : "it",
    is: s.many ? "are" : "is",
    goes: s.many ? "go" : "goes",
    thing: loose ? "person" : t,
    things: mass ? t : plural(t),
    shop: s.shop,
    worker: s.worker,
    cond,
  };
  for (const key of Object.keys(own)) own[capital(key)] = capital(own[key]);
  return own;
}
const fill = (text, own) => text.replace(/\{(\w+)\}/g, (_, key) => own[key] ?? "");

const parse = (does = "") => ({
  adds: does
    .split(" ")
    .filter((d) => d[0] === "+")
    .map((d) => d.slice(1)),
  opens: does
    .split(" ")
    .filter((d) => d[0] === ">")
    .map((d) => d.slice(1)),
});

function make(s, own, from, [id, rank, ask, why, choices, when, opened]) {
  const list =
    choices === "LIFE"
      ? [...s.K.life.map((l) => [`Until ${l}`, `${capital(s.who)} can do this until ${l}.`]), ["Any time", `${capital(s.who)} can do this at any time.`]]
      : choices;
  return {
    id: `${from}.${id}`,
    from,
    part: "core",
    rank,
    ask: fill(ask, own),
    why: fill(why, own),
    opened: opened === "opened",
    ready: true,
    when,
    choices: list.map(([label, writes, does]) => ({ label: fill(label, own), writes: fill(writes, own), ...parse(does) })),
  };
}

function plan(text, app = "", fix = {}, answers = {}) {
  const s = understand(text, app, fix);
  const lib = readIdea(text);
  // Splitting a bill or booking a court is a feature of its own, even though it has a verb.
  const whole =
    !fix.action &&
    lib.moves.length &&
    (!STRONG.has(s.action) || (s.action === "combine" && lib.moves.includes("split")) || (s.action === "transfer" && lib.moves.includes("swap")));
  if (whole) {
    const list = deck({ ...lib, who: s.who }, { text, answers, fact: fix.fact });
    return { s, mode: "whole", moves: lib.moves, fact: lib.fact, vague: lib.vague, said: [], list };
  }
  if (s.action) {
    const own = phrases(s);
    const cards = DOES[s.action].map((c) => make(s, own, s.action, c));
    const limits = LIMITS.filter(([, , , , when]) => when(s))
      .filter(([id]) => id !== "know" || CLAUSE.test(s.conds[0].clause))
      .map(([id, ask, why, choices]) => make(s, own, "limit", [id, 1, ask, why, choices]));
    const usual = cards.filter((c) => !c.opened && (!c.when || c.when(s)));
    // What they wrote themselves comes early: it's what they care about.
    const main = usual.filter((c) => c.rank === 1);
    const mixed = [];
    for (let i = 0; i < Math.max(main.length, limits.length); i++) {
      if (main[i]) mixed.push(main[i]);
      if (limits[i]) mixed.push(limits[i]);
    }
    const order = [...mixed.slice(0, 7), ...mixed.slice(7).map((c) => ({ ...c, rank: 2 })), ...usual.filter((c) => c.rank === 2)];
    const list = [];
    const add = (card, because) => {
      list.push({ card, because });
      const a = answers[card.id];
      if (a?.choice != null)
        for (const next of card.choices[a.choice].opens) {
          const n = cards.find((c) => c.id === next);
          if (n && !list.some((l) => l.card.id === n.id)) add(n, { ask: card.ask, label: card.choices[a.choice].label });
        }
    };
    for (const card of order) if (!list.some((l) => l.card.id === card.id)) add(card);
    return { s, mode: "inside", moves: [], fact: "", vague: [], said: s.conds.map((c) => c.said), list, own };
  }
  // Nothing clear to go on. Only ask about a fact if they wrote one.
  const fact = fix.fact ?? lib.fact;
  return {
    s,
    mode: fact ? "fact" : "unclear",
    moves: [],
    fact,
    vague: [],
    said: [],
    list: fact ? deck({ ...lib, moves: [], facts: [] }, { text, answers, fact }) : [],
  };
}
