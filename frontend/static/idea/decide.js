// Works out what the idea is, which questions belong to it, and what has to be built. Nothing here touches the page.

const project = { ideas: [], have: new Set(), same: {}, team: 1, app: "" };
let state = null;
let LIB = null; // the features it knows, ready to be searched
// meaning.js and features.js are big, so they are only loaded when the page has to ask its own questions
function openFeatures() {
  if (LIB) return;
  readMeaning();
  LIB = index(LIBRARY.map((e, n) => ({ ...e, id: `e${n}` })));
}
// It goes ahead by itself only when it is very sure. On phrases it hadn't seen, that was right 64 times in 69.
// Otherwise it asks which feature is meant, and below MAYBE it doesn't guess at all.
const SURE = 0.85,
  GAP = 0.2,
  MAYBE = 0.5;
// The library's own phrases, read the same way as what the student types
const readings = new Map();
function readingOf(e) {
  if (!readings.has(e.id))
    readings.set(
      e.id,
      [e.name, ...e.say].map((t) => understand(t, e.app)),
    );
  return readings.get(e.id);
}
let found = { key: "", list: [] };
function rank(text, s) {
  const key = `${s.app}|${s.action}|${s.kind}|${text}`;
  if (found.key === key) return found.list;
  const share = (all, test) => all.filter(test).length / all.length;
  const list = closest(LIB, text, s.app)
    .slice(0, 25)
    .map(({ e, score }) => {
      const all = readingOf(e);
      return { e, score: score + (s.action ? 0.15 * share(all, (o) => o.action === s.action) : 0) + (s.kind ? 0.1 * share(all, (o) => o.kind === s.kind) : 0) };
    })
    .sort((x, y) => y.score - x.score)
    .slice(0, 4);
  found = { key, list };
  return list;
}
// Questions about a cut-off are already answered when the idea says "before ..." or "within ..."
const CUTOFF =
  /^(?:until when|until what moment|when is it too late|till when|by when|how late can|how long after|how soon must|how early must|what's the last moment|how long can they keep changing|how long does the sender have)/i;

// The same words need other questions for a gym, a streaming app and a tiffin box. Asked only when nobody said what it's for.
const WHICH = {
  sub: [
    "What kind of subscription is it?",
    [
      ["Shows, music or an app", "media", ""],
      ["Something delivered", "food", "delivery"],
      ["A gym, class or club", "fitness", ""],
      ["Software for a team", "", "team"],
    ],
  ],
  booking: [
    "What's being booked?",
    [
      ["A ticket for an event", "event", ""],
      ["A cab or a bus seat", "ride", ""],
      ["A room, court or machine", "college", ""],
      ["Someone's time, like a doctor or tutor", "", "person"],
    ],
  ],
  order: [
    "What kind of order is it?",
    [
      ["Food or groceries", "food", ""],
      ["Something from a shop", "shop", ""],
      ["Something made for them", "", "custom"],
    ],
  ],
  request: [
    "Who is it for?",
    [
      ["A college", "college", ""],
      ["A hostel", "hostel", ""],
      ["A company", "jobs", ""],
    ],
  ],
};
const APP_LABEL = {
  food: "Food or groceries",
  ride: "Rides",
  shop: "Shopping",
  chat: "Chat",
  social: "Social",
  college: "College",
  hostel: "Hostel",
  study: "Studying",
  money: "Payments",
  media: "Music or video",
  event: "Events",
  fitness: "Fitness or habits",
  list: "Lists and plans",
  jobs: "Jobs",
};
// Words such as "money" or "event" turn up in every kind of app, so they don't say which one it is
const WEAK = new Set(["money", "college", "event", "shop", "study"]);
function whichKind(s, ranks) {
  if (state.app || state.fix.app != null || state.which || state.entry !== undefined) return null;
  if (s.app && !WEAK.has(s.app)) return null;
  if (WHICH[s.kind]) return { ask: WHICH[s.kind][0], picks: WHICH[s.kind][1] };
  const apps = [...new Set([s.app, ...ranks.filter((r) => r.score >= MAYBE + 0.12).map((r) => r.e.app)].filter(Boolean))];
  const picks = [...new Set([...apps, "shop", "food", "event", "college", "study"])].slice(0, 5).map((id) => [APP_LABEL[id], id, ""]);
  return { ask: "What kind of app is it for?", picks };
}

// Two questions that ask the same thing in other words
const gist = new Map();
function gistOf(text) {
  if (!gist.has(text)) gist.set(text, [new Set([...bag(text).keys()].filter((w) => w[0] !== "=")), sense(text, LIB.often)]);
  return gist.get(text);
}
function sameQuestion(a, b) {
  const [x, m] = gistOf(a),
    [y, n] = gistOf(b);
  const both = [...x].filter((w) => y.has(w)).length;
  const share = both / (x.size + y.size - both || 1);
  return (both > 1 && share > 0.5) || (both > 1 && share >= 0.34 && alike(m, n) > 0.92);
}
// Asked in quite different words, but the same decision
const TWIN = {
  "seen~until": CUTOFF,
  "seen~saved": /gallery|screenshot|saved cop/i,
  "seen~alert": /lock screen/i,
  "restart~long": /how long can a pause/i,
  "restart~works": /still use/i,
  "restart~start": /how does it start/i,
  "scarce~noshow": /don't (?:come|turn up)|no-?show/i,
  "splitcost~unequal": /aren't equal|split equally/i,
  "leaves~owes": /leaves? .*owing/i,
  "remind~early": /how early/i,
  "undo~until": CUTOFF,
  "changed~until": CUTOFF,
};
// The same decision in two situations: the first one shown is enough
const PAIRS = [
  ["aboutme~others", "leaves~theirs"],
  ["seen~saved", "aboutme~copies", "access~copies", "expires~kept"],
  ["midway~round", "splitcost~round"],
  ["noshow~next", "scarce~next", "reply~order"],
  ["noshow~just", "reply~just"],
  ["offline~clock", "day~late", "expires~clock"],
  ["noshow~again", "scarce~noshow"],
  ["newphone~old", "devices~lost"],
  ["sources~twice", "devices~counted"],
  ["together~same", "truth~differ"],
  ["passon~wrong", "outsider~forward"],
  ["reward~cheat", "trial~again", "price~abuse"],
  ["restart~works", "trial~work"],
  ["silence~off", "offline~stale"],
  ["owed~part", "cash~less"],
  ["owed~entry", "onesided~see"],
  ["behalf~told", "formany~agree"],
  ["behalf~change", "formany~two"],
  ["held~done", "cash~says"],
  ["proof~honest", "strict~mistake", "allowed~wrongno"],
  ["proof~keep", "allowed~know"],
  ["punish~gang", "proof~checks"],
  ["reply~none", "approval~silent", "mutual~one"],
  ["scarce~three", "formany~one"],
  ["guess~wrong", "number~wrong"],
  ["later~changed", "repeats~changed"],
  ["later~fails", "repeats~fails"],
  ["leaves~boss", "charge~gone"],
  ["moneyback~much", "cutoff~full"],
  ["moneyback~used", "cutoff~hours"],
  ["closed~gap", "number~old", "rates~old", "stock~old"],
];
const twins = (a, b) => PAIRS.some((set) => set.includes(a) && set.includes(b));
// The questions a situation brings come first, then the ones about the feature. Eight at once is plenty; the rest can wait.
const FIRST = 8;
function mixIn(found, base, answers, room = FIRST) {
  const never = found.map((o) => o.w.never).filter(Boolean);
  const keep = [];
  for (const item of base) {
    const { card } = item;
    if (!never.length || !card.choices.length) {
      keep.push(item);
      continue;
    }
    const left = card.choices.filter((c) => !never.some((rx) => rx.test(`${c.label} ${c.writes}`)));
    if (left.length === card.choices.length) {
      keep.push(item);
      continue;
    }
    if (left.length === 1 && !answers[card.id]) answers[card.id] = { own: left[0].writes, said: true };
    if (left.length) keep.push({ ...item, card: { ...card, choices: left } });
  }
  const rows = found.slice(0, 3).map(twistCards);
  const mine = [];
  // The strongest situation gets most of the room, unless two are about equally strong
  const even = found[1] && found[0].score - found[1].score < 1;
  const turns = even ? [0, 1, 0, 1, 0, 1, 2, 0, 0, 1, 2, 1, 0, 1, 0, 1, 2, 0, 1] : [0, 0, 0, 1, 0, 0, 1, 0, 2, 0, 1, 0, 1, 2, 0, 1, 0];
  const at = [0, 0, 0];
  for (const row of turns) {
    const card = rows[row]?.[at[row]++];
    if (
      card &&
      !mine.some((c) => twins(c.id, card.id) || sameQuestion(c.ask, card.ask)) &&
      !keep.some((k) => sameQuestion(k.card.ask, card.ask) || TWIN[card.id]?.test(k.card.ask))
    )
      mine.push(card);
  }
  const main = keep.filter((k) => k.card.rank === 1),
    rest = keep.filter((k) => k.card.rank !== 1);
  const list = [],
    theirs = [...main],
    ours = mine.map((card) => ({ card }));
  while (ours.length || theirs.length) {
    list.push(...ours.splice(0, 2), ...theirs.splice(0, 1));
  }
  let n = 0;
  return [...list.map((item) => (answers[item.card.id]?.said || item.because || n++ < room ? item : { ...item, card: { ...item.card, rank: 2 } })), ...rest];
}
function twistsFor(s) {
  const all = twistsIn(state.text, state.app, s, { kind: state.which?.what }).filter((o) => !state.noTwist.has(o.w.id));
  const added = [...state.addTwist]
    .filter((id) => !all.some((o) => o.w.id === id))
    .map((id) => ({ w: TWISTS.find((w) => w.id === id), x: twistContext(state.text, state.app, s, { kind: state.which?.what }), score: 9 }));
  return [...added, ...all].slice(0, 3);
}

const fresh = (text, app) => ({
  which: null,
  noTwist: new Set(),
  addTwist: new Set(),
  text,
  app,
  answers: {},
  open: null,
  off: new Set(),
  on: new Set(),
  fact: null,
  fix: {},
  entry: undefined,
  ok: false,
});

function fromLibrary(e) {
  return e.ask.map(([ask, why, choices], n) => ({
    id: `${e.id}.${n}`,
    from: "lib",
    part: "core",
    rank: 1,
    ready: true,
    ask,
    why,
    choices: choices.map(([label, writes, does]) => ({ label, writes, ...parse(does) })),
  }));
}

// What the idea is, and which questions belong to it
function resolve(answers = state.answers) {
  if (state.ai?.on) {
    const { list, head, kind, not, waiting } = state.ai;
    const s = { ...understand(state.text, state.app), who: "people" };
    const base = { s, ai: state.ai, ranks: [], said: [], moves: [], fact: "", vague: [], twists: [], list: [] };
    if (not) return { ...base, mode: "not" };
    if (kind) return { ...base, mode: "which", which: { ask: kind.ask, picks: kind.picks.map((p) => [p, "", ""]) } };
    if (waiting && !list.length) return { ...base, mode: "wait" };
    return { ...base, mode: "ai", head, list: list.map((card) => ({ card })) };
  }
  const s = understand(state.text, state.app, state.fix);
  const ranks = rank(state.text, state.app && !s.app ? { ...s, app: "other" } : s);
  const best = ranks[0];
  const which = whichKind(s, ranks);
  if (which) return { s, mode: "which", which, ranks, said: [], moves: [], fact: "", vague: [], list: [], twists: [] };
  const twists = twistsFor(s);
  const chosen = state.entry && state.entry !== "none" ? LIB.entries.find((e) => e.id === state.entry) : null;
  // Two entries that fit equally well are a reason to ask, not to pick one.
  const clear = best && best.score >= SURE && (!ranks[1] || best.score - ranks[1].score >= GAP);
  const entry = chosen || (state.entry === undefined && clear ? best.e : null);
  // Once the hard part is known, a so-so guess at the feature only gets in the way
  const floor = (s.app ? MAYBE : MAYBE + 0.12) + (twists.length ? 0.08 : 0);
  const said = s.conds.filter((c) => c.type !== "cause").map((c) => c.said);
  if (entry) {
    const own = phrases(s);
    const extra = LIMITS.filter(([id, , , , when]) => ["after", "reach"].includes(id) && when(s)).map(([id, ask, why, choices]) =>
      make(s, own, "limit", [id, 1, ask, why, choices]),
    );
    const mine = fromLibrary(entry);
    const limit = s.conds.find((c) => c.type === "before" || c.type === "span");
    // "before a driver is assigned" also means nobody has to ask about a driver who already set off
    const nobody =
      limit?.type === "before" && /\b(driver|rider|restaurant|kitchen|shop|teacher|warden|owner|seller|admin)\b/i.exec(limit.clause)?.[1].toLowerCase();
    if (nobody) mine.splice(0, mine.length, ...mine.filter((card) => !(card.ask.toLowerCase().includes(nobody) && /\balready\b/i.test(card.ask))));
    if (limit) for (const card of mine) if (CUTOFF.test(card.ask) && !answers[card.id]) answers[card.id] = { own: `${capital(limit.said)}.`, said: true };
    const base = [...mine.slice(0, 3), ...extra.slice(0, 1), ...mine.slice(3)].map((card) => ({ card }));
    return { s, mode: "entry", entry, ranks, said, twists, moves: [], fact: "", vague: [], list: twists.length ? mixIn(twists, base, answers) : base };
  }
  const p = plan(state.text, state.app, { ...state.fix, fact: state.fact ?? undefined }, answers);
  const near = best && best.score >= floor ? ranks.filter((r) => r.score >= Math.max(floor, best.score * 0.7)) : [];
  if (state.entry === undefined && !state.on.size && (near.length || (p.mode === "whole" && p.moves.length && !twists.length))) {
    // What it would say without the library is one of the answers too
    const own =
      p.mode === "whole"
        ? p.moves
            .filter((id) => !p.moves.some((o) => (COVERS[o] || []).includes(id)))
            .slice(0, 2)
            .map((id, i) => {
              const { name } = MOVES.find((m) => m.id === id);
              return i ? name.toLowerCase() : name;
            })
            .join(", ")
        : p.mode === "inside" && s.kind && (s.kind !== "other" || s.thing)
          ? coreName(p)
          : p.mode === "fact" && p.fact
            ? `Know when ${p.fact}`
            : "";
    return {
      s,
      mode: "ask",
      guess: own.length < 60 ? own : "",
      wholeFeature: p.mode === "whole",
      ranks: near,
      said,
      twists,
      moves: [],
      fact: "",
      vague: [],
      list: [],
    };
  }
  // The feature is new to it, but the situation isn't
  if (twists.length && !state.on.size && !state.ok) return { ...p, ranks, twists, mode: "twist", moves: [], fact: "", list: mixIn(twists, [], answers) };
  if (state.entry === "none") return { ...p, ranks, twists, mode: "unclear", moves: [], list: [] };
  // Nothing in the library, so the reading comes from rules alone. It's shown, and nothing is asked until they say it's right.
  if (p.mode === "inside" && !state.ok) return { ...p, ranks, twists, mode: "confirm", moves: [], list: [] };
  if (p.mode === "whole" || state.on.size) {
    const lib = readIdea(state.text);
    const moves = [...p.moves.filter((id) => !state.off.has(id)), ...[...state.on].filter((id) => !p.moves.includes(id))];
    if (moves.length) {
      const list = deck({ ...lib, moves, who: s.who }, { text: state.text, answers, fact: factFor({ ...p, moves }) || undefined });
      return { ...p, ranks, twists, mode: "whole", moves, list: twists.length ? mixIn(twists, list, answers) : list };
    }
  }
  return { ...p, ranks, twists, list: twists.length ? mixIn(twists, p.list, answers) : p.list };
}

const factFor = (r) => state.fact ?? (r.fact || r.moves.map((id) => HANGS[id]?.[0]).find(Boolean) || "");
function words(text, card, r) {
  if (card.ready) return text;
  const move = MOVES.find((m) => m.id === card.from);
  const inText = [...state.text.matchAll(THING)].map((m) => single(m[0]));
  const thing =
    card.from === "fresh"
      ? "order"
      : ["return", "book", "sell", "lost", "lend", "undo", "swap", "code", "share"].includes(card.from) && inText[0]
        ? inText[0]
        : move?.thing || "thing";
  const fact = factFor(r) || "that";
  const own = {
    who: r.s.who,
    Who: capital(r.s.who),
    thing,
    things: plural(thing),
    Things: capital(plural(thing)),
    a: `${/^[aeiou]/.test(thing) ? "an" : "a"} ${thing}`,
    fact,
    Fact: capital(fact),
  };
  return text.replace(/\{(\w+)\}/g, (_, key) => own[key] ?? key);
}

const settled = (id, answers = state.answers) => {
  const a = answers[id];
  return Boolean(a && (a.choice != null || a.own));
};
const coreName = (r) =>
  r.entry
    ? r.entry.name
    : r.mode === "inside"
      ? capital(`${ACTIONS[r.s.action].verb} ${KINDS[r.s.kind]?.before && r.s.kind !== "address" ? r.own.thing : r.own.a}`)
      : r.mode === "ai"
        ? r.head?.name || "The feature itself"
        : r.mode === "twist"
          ? "The feature itself"
          : PARTS.core[0];
const shownMoves = (r) => r.moves.filter((id) => !r.moves.some((other) => (COVERS[other] || []).includes(id)));

// What has to be built, and whether anything about it is still open
function parts(r, answers = state.answers) {
  const found = new Map();
  const put = (id) => {
    if (!found.has(id)) found.set(id, { id, name: id === "core" ? coreName(r) : PARTS[id][0], base: Boolean(PARTS[id][1]), loose: false });
  };
  for (const id of shownMoves(r)) {
    const move = MOVES.find((m) => m.id === id);
    move.parts.forEach(put);
    move.needs.forEach(put);
  }
  if (r.mode !== "whole" || r.list.some(({ card }) => card.id.startsWith("fact."))) put("core");
  for (const { card } of r.list) {
    const a = answers[card.id];
    if (a?.choice != null) card.choices[a.choice].adds.forEach(put);
  }
  for (const { card } of r.list) {
    if (settled(card.id, answers) || card.rank !== 1) continue;
    put(card.part);
    found.get(card.part).loose = true;
  }
  const all = [...found.values()];
  return [...all.filter((p) => !p.base), ...all.filter((p) => p.base)];
}

// The smallest version takes the answer that adds least to build, every time, including for the questions those answers open.
const lightest = (card) =>
  card.choices.reduce(
    (best, c, i) => {
      const w = c.adds.filter((id) => !project.have.has(id)).length + c.opens.length * 0.1;
      return w < best.w ? { i, w } : best;
    },
    { i: 0, w: 99 },
  ).i;
function smallest() {
  const answers = {};
  for (const id in state.answers) if (state.answers[id].said) answers[id] = state.answers[id];
  for (let pass = 0; pass < 4; pass++)
    for (const { card } of resolve(answers).list) if (card.choices.length && !answers[card.id]?.said) answers[card.id] = { choice: lightest(card) };
  return { answers, parts: parts(resolve(answers), answers).filter((p) => !(p.base && project.have.has(p.id))) };
}
