/* Reads a rough idea, finds which ordinary features it is made of, and lines up what has to be decided. */

const WHO =
  /\b(students?|customers?|users?|teachers?|professors?|profs?|facult(?:y|ies)|seniors?|juniors?|friends?|hostell?ers?|freshers?|members?|drivers?|buyers?|sellers?|patients?|parents?|wardens?|alumni|clubs?|roommates?|classmates?|flatmates?|neighbou?rs?|players?)\b/gi;
const WHO_NAME = { prof: "teachers", professor: "teachers", faculty: "teachers", teacher: "teachers", club: "clubs", hosteler: "hostellers" };
const THING =
  /\b(orders?|tickets?|notes?|items?|courts?|rooms?|bills?|messages?|photos?|songs?|events?|rides?|meals?|books?|seats?|posts?|class(?:es|rooms?)?|appointments?|assignments?|jobs?|expenses?|products?|files?|videos?|questions?|cycles?|bikes?|machines?|slots?|papers?|recipes?|playlists?|parcels?|packages?|clothes|labs?|equipment)\b/gi;

// When two features ask the same thing, only one of them asks it.
const COVERS = {
  teammate: ["event", "find.first", "find.contact", "group"],
  lost: ["find", "share"],
  bot: ["ask", "chat"],
  split: ["ride", "pay", "share"],
  repeat: ["pay"],
  review: ["hide.from", "hide.undo", "share"],
  ask: ["hide.from", "hide.undo"],
  record: ["live"],
  return: ["pay", "undo"],
  book: ["event", "undo"],
  order: ["pay", "notify.when"],
  swap: ["teammate"],
  chat: ["undo", "share"],
  group: ["group.stuff"],
  sell: ["pay", "share", "find.contact"],
  rank: [],
  ride: ["book"],
  lend: ["share"],
  together: ["share"],
  vote: ["share"],
  event: ["signin", "pay"],
  log: ["live", "record"],
};
delete COVERS.group;

const KNOWS = {
  live: ["source", "silence", "reset", "counts"],
  lost: ["counts", "source", "silence", "reset"],
  record: ["silence"],
  order: ["counts", "source", "silence", "reset", "others"],
  look: ["counts", "source", "silence", "reset", "others"],
  find: ["reset"],
  chat: ["counts", "source", "silence", "reset"],
  sos: ["silence", "reset"],
  signin: ["counts", "source", "silence", "reset", "others"],
  event: ["silence"],
  vote: ["counts", "source", "silence", "reset"],
  teammate: ["others"],
  repeat: ["others"],
  pay: ["others"],
  bot: ["silence", "reset"],
  undo: ["reset", "silence"],
};
// Without a fact in the text, these features still hang on one.
const HANGS = {
  rank: ["someone did it", ["source", "silence"]],
  record: ["the numbers are right", ["source"]],
  log: ["they did it", ["source"]],
  notify: ["it was done", ["source", "silence"]],
  repeat: ["", []],
};

const plural = (word) =>
  /(s|x|ch|sh)$/.test(word) ? (/(ss|x|ch|sh)$/.test(word) ? `${word}es` : word) : /[^aeiou]y$/.test(word) ? `${word.slice(0, -1)}ies` : `${word}s`;
const single = (word) =>
  word
    .toLowerCase()
    .replace(/(ss|x|ch|sh)es$/, "$1")
    .replace(/ies$/, "y")
    .replace(/([^s])s$/, "$1");
const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);

// The one fact it hangs on, in their words: what comes after "if", "when", "until", "which" or "whether".
function hinge(text) {
  const found = text.match(
    /\b(?:only (?:if|when)|opens? (?:only )?when|if|whether|when(?:ever)?|till|until|unless|once|(?:shows?|tells?|knows?|see|check|telling|showing|know)(?: (?:me|you|us|everyone))? (?:which|that|who|how|if|whether|when|where)|which|how (?:crowded|full|busy|many|much|long))\s+(.+)$/i,
  );
  if (!found) return "";
  const how = /\bhow (?:\w+ ).*$/i.exec(found[0]);
  let fact = (how ? how[0] : found[1]).split(/\s*(?:[,.;!?]|\bso\b|\bthen\b|\bbecause\b|\bcoz\b|\band (?:i|we|they|it)\b|\bn (?:i|we|they)\b)\s*/i)[0].trim();
  fact = fact.replace(/^(?:the app|it) (?:can|will) /i, "");
  if (fact.split(/\s+/).length < 2 || fact.length > 70 || /^(?:i|you|we|they|it|u) (?:want|need|can|will|have to|should|click|open|press|tap)\b/i.test(fact))
    return "";
  return fact;
}

function readIdea(text) {
  const moves = MOVES.map((move) => ({ move, at: text.search(move.words) }))
    .filter(({ at }) => at >= 0)
    .sort((a, b) => a.at - b.at)
    .map(({ move }) => move.id);
  const facts = FACTS.filter((fact) => fact.words.test(text) && (!fact.only || fact.only.some((id) => moves.includes(id)))).map((fact) => fact.id);
  const people = [...text.matchAll(WHO)].filter(
    (found) =>
      !/\b(?:from|for|with|about|between|to|other|my|of|by|ask|find|rate|rating|review|a) (?:the |my |other |our |new )*$/i.test(text.slice(0, found.index)) ||
      (/^(?:students?|customers?|users?)$/i.test(found[0]) && !/\b(?:other|about|with) $/i.test(text.slice(0, found.index))),
  );
  const who = people.length ? WHO_NAME[single(people[0][0])] || plural(single(people[0][0])) : "";
  return {
    moves,
    facts,
    who,
    fact: hinge(text),
    vague: [...new Set([...text.matchAll(new RegExp(FACTS.find((f) => f.id === "vague").words, "gi"))].map((m) => m[0].toLowerCase()))],
  };
}

const CARD = {};
for (const group of [...MOVES, ...FACTS])
  for (const [id, part, rank, ask, why, choices, said, opened] of group.cards) {
    CARD[`${group.id}.${id}`] = {
      id: `${group.id}.${id}`,
      from: group.id,
      part,
      rank,
      ask,
      why,
      said,
      opened: Boolean(opened),
      choices: choices.map(([label, writes, does = ""]) => ({
        label,
        writes,
        adds: does
          .split(" ")
          .filter((d) => d[0] === "+")
          .map((d) => d.slice(1)),
        opens: does
          .split(" ")
          .filter((d) => d[0] === ">")
          .map((d) => d.slice(1)),
      })),
    };
  }
for (const [id, part, rank, ask, why, choices, , opened] of HINGE)
  CARD[`fact.${id}`] = {
    id: `fact.${id}`,
    from: "fact",
    part,
    rank,
    ask,
    why,
    opened: Boolean(opened) || id === "cheat",
    choices: choices.map(([label, writes, does = ""]) => ({
      label,
      writes,
      adds: does
        .split(" ")
        .filter((d) => d[0] === "+")
        .map((d) => d.slice(1)),
      opens: does
        .split(" ")
        .filter((d) => d[0] === ">")
        .map((d) => d.slice(1)),
    })),
  };
for (const [id, part, rank, ask, why, choices] of WORTH)
  CARD[`worth.${id}`] = {
    id: `worth.${id}`,
    from: "worth",
    part: "core",
    rank,
    ask,
    why,
    choices: choices.map(([label, writes]) => ({ label, writes, adds: [], opens: [] })),
  };

// Only questions about the features found. Nothing generic, unless nothing was found.
function deck(idea, state) {
  const off = new Set(idea.moves.flatMap((id) => COVERS[id] || []));
  // "Food can't be returned" already answers what happens to returned food.
  const facts = state.answers["return.except"]?.choice === 1 ? idea.facts.filter((id) => id !== "fresh") : idea.facts;
  const groups = [...idea.moves.filter((id) => !off.has(id)), ...facts];
  const list = [];
  const seen = new Set();
  const add = (id, because) => {
    const card = CARD[id];
    if (!card || seen.has(id)) return;
    seen.add(id);
    list.push({ card, because });
    const answer = state.answers[id];
    if (answer && answer.choice != null)
      for (const next of card.choices[answer.choice].opens) add(next, { ask: card.ask, label: card.choices[answer.choice].label });
  };
  const queues = groups.map((id) =>
    Object.values(CARD).filter(
      (card) =>
        card.from === id &&
        !card.opened &&
        !off.has(card.id) &&
        !(id === "record" && /\.(see|line)$/.test(card.id) && !/attend|mark|grade|result|cgpa|assign/i.test(state.text)),
    ),
  );
  const fact = state.fact ?? idea.fact;
  const known = new Set(idea.moves.filter((id) => !off.has(id)).flatMap((id) => KNOWS[id] || []));
  const measured = /^how\b/i.test(fact);
  const wants =
    fact || !groups.length
      ? ["counts", "source", "silence", "reset", "others"].filter((id) => !known.has(id) && !(measured && id === "counts"))
      : [...new Set(groups.flatMap((id) => HANGS[id]?.[1] || []))];
  // About the one fact first: it decides everything after it.
  queues.unshift(wants.map((id) => CARD[`fact.${id}`]));
  for (const rank of [1, 2]) {
    const now = queues.map((cards) => cards.filter((card) => card.rank === rank));
    for (let i = 0; now.some((cards) => i < cards.length); i++) for (const cards of now) if (cards[i]) add(cards[i].id);
  }
  return list;
}

const api = { hinge, HANGS, readIdea, deck, CARD, plural, single, capital, THING, COVERS };
