// Finds the feature in the library that is closest to what was typed. Word matching only: the same idea always gives the same answer.

// How people type, written out
const SPELL = {
  msg: "message",
  msgs: "messages",
  txt: "text",
  pic: "photo",
  pics: "photos",
  dp: "profile photo",
  abt: "about",
  bcoz: "because",
  coz: "because",
  cuz: "because",
  u: "you",
  ur: "your",
  r: "are",
  n: "and",
  nd: "and",
  pls: "please",
  plz: "please",
  diff: "different",
  sem: "semester",
  hrs: "hours",
  hr: "hour",
  mins: "minutes",
  min: "minutes",
  tmrw: "tomorrow",
  tom: "tomorrow",
  wrt: "about",
  frnd: "friend",
  frnds: "friends",
  grp: "group",
  grps: "groups",
  acc: "account",
  acct: "account",
  addr: "address",
  loc: "location",
  qty: "quantity",
  num: "number",
  notif: "notification",
  notifs: "notifications",
  info: "details",
  sub: "subscription",
  subs: "subscriptions",
  prof: "teacher",
  profs: "teachers",
  rs: "rupees",
  wanna: "want to",
  gonna: "going to",
  cant: "can't",
  dont: "don't",
  doesnt: "doesn't",
  dosent: "doesn't",
  dosnt: "doesn't",
  doesent: "doesn't",
  shud: "should",
  shd: "should",
  wud: "would",
  cud: "could",
  thier: "their",
  bcs: "because",
  wat: "what",
  ppl: "people",
  msging: "messaging",
  didnt: "didn't",
  wont: "won't",
  hasnt: "hasn't",
  isnt: "isn't",
  its: "it's",
  thru: "through",
  w: "with",
  wo: "without",
  yday: "yesterday",
  bday: "birthday",
  doc: "document",
  docs: "documents",
  vid: "video",
  vids: "videos",
  app: "app",
  cancle: "cancel",
  recieve: "receive",
  adress: "address",
  attendence: "attendance",
  shedule: "schedule",
  calender: "calendar",
  resturant: "restaurant",
  seperate: "separate",
  tommorow: "tomorrow",
  tomorow: "tomorrow",
  delevery: "delivery",
  delivary: "delivery",
  refund: "refund",
};
const wordsOf = (text) =>
  text
    .toLowerCase()
    .replace(/[’`]/g, "'")
    .match(/[a-z']+|\d+/g) || [];
const written = (text) => text.replace(/[A-Za-z']+/g, (w) => SPELL[w.toLowerCase()] ?? w);

// Different words for the same thing in these apps
const ALIKE = Object.fromEntries(
  Object.entries({
    driver: "driver rider partner courier captain delivery-guy guy boy valet deliveryman",
    customer: "customer buyer shopper",
    teacher: "teacher professor faculty sir maam lecturer instructor mentor",
    friend: "friend buddy flatmate roommate classmate mate groupmate batchmate junior senior",
    parent: "parent parents family mom dad guardian mummy papa home folks",
    message: "message text dm chat sms conversation",
    photo: "photo picture image selfie snap",
    video: "video reel clip",
    post: "post upload story status caption",
    comment: "comment reply replies",
    group: "group channel community server",
    call: "call calling phone",
    order: "order purchase parcel package basket cart",
    food: "food meal dish lunch dinner breakfast tiffin snack grocery groceries item items product",
    restaurant: "restaurant shop store canteen kitchen outlet cafe seller vendor",
    address: "address location place spot",
    ride: "ride trip cab taxi auto journey carpool lift shuttle bus bike",
    pay: "pay paid paying payment pays upi cash cod",
    money: "money fee fare price cost charge charges amount rupees bill bills dues",
    refund: "refund cashback moneyback",
    ticket: "ticket pass seat",
    room: "room block bed",
    outpass: "outpass gatepass leave nightout permission",
    mess: "mess menu",
    complaint: "complaint issue problem query grievance ticket-raised maintenance repair fix",
    attendance: "attendance bunk present absent",
    exam: "exam exams test paper marks marksheet result results grade grades cgpa rechecking revaluation",
    assignment: "assignment submission homework project lab",
    course: "course elective subject class classes lecture",
    event: "event fest workshop seminar",
    certificate: "certificate document documents letter id bonafide",
    book: "book books library",
    job: "job internship placement company companies interview",
    before: "before until till",
    time: "time later schedule scheduled slot tomorrow morning date",
    again: "again repeat reorder weekly daily every recurring automatic automatically same",
    split: "split share divide shared sharing splitting together combine club merge",
    cancel: "cancel withdraw stop cancelled drop undo unsend revoke",
    change: "change edit update modify switch correct replace move shift swap exchange transfer",
    hide: "hide hidden private privately secret invisible incognito mute block restrict anonymous anonymously",
    delete: "delete remove erase clear disappear vanish",
    report: "report flag wrong missing bad damaged dispute",
    remind: "remind reminder notify alert notification notified tell warn warning know",
    limit: "limit max maximum cap only budget",
    approve: "approve accept confirm verify allow approval check",
    save: "save pin bookmark star favourite favorite keep draft",
    find: "find search filter sort show see view list check look",
    track: "track live tracking status where",
    extend: "extend extension longer late delay postpone extra",
    wait: "wait waitlist waiting queue line full",
    download: "download export pdf print offline save-as",
    ask: "ask request apply",
    vote: "vote poll voting choose decide pick",
    rate: "rate rating review feedback stars",
    tip: "tip tipping",
    gift: "gift surprise birthday",
    safe: "safe safety sos emergency unsafe women woman girls female",
    lock: "lock locked freeze",
  }).flatMap(([to, list]) => list.split(" ").map((w) => [w, to])),
);
const DULL = new Set(
  "a an the to of for from with without and or in on at by is are be am was were it its it's this that these those i me my we us our you your they them their he she his her so if when while as just only want need should would could can will able option feature button way add adding let lets make have has had get gets got not no don't can't into some any one which who what how than then there here up out if app also please like really very too more even each per other others do does did want being".split(
    " ",
  ),
);

const trunk = (w) =>
  (/ss$/.test(w) ? w : w.replace(/(?:ies)$/, "y").replace(/(?:ing|ed|er|ers|es|s)$/, (end, at) => (at > 2 ? "" : end))).replace(/(.)\1$/, "$1");
const ALIKED = { ...ALIKE };
for (const w of Object.keys(ALIKE)) ALIKED[trunk(w)] ??= ALIKE[w];

function near(word, known) {
  if (word.length < 6) return word;
  for (const k of known) {
    if (Math.abs(k.length - word.length) > 1 || k[0] !== word[0]) continue;
    let i = 0;
    while (i < k.length && k[i] === word[i]) i++;
    if (
      k.slice(i + 1) === word.slice(i + 1) ||
      k.slice(i) === word.slice(i + 1) ||
      k.slice(i + 1) === word.slice(i) ||
      (k[i] === word[i + 1] && k[i + 1] === word[i] && k.slice(i + 2) === word.slice(i + 2))
    )
      return k;
  }
  return word;
}
const KNOWN = new Set(Object.keys(ALIKE));
function bag(text, known = KNOWN) {
  const out = new Map();
  for (let w of wordsOf(written(text).toLowerCase())) {
    if (DULL.has(w)) continue;
    if (!ALIKED[w] && !ALIKED[trunk(w)] && !known.has(w)) w = near(w, known);
    const to = ALIKED[w] || ALIKED[trunk(w)];
    out.set(trunk(w), Math.max(out.get(trunk(w)) || 0, 1));
    if (to) out.set(`=${to}`, 1);
  }
  return out;
}

function index(entries) {
  const docs = entries.flatMap((e) => [e.name, ...e.say].map((t) => ({ e, text: t, words: bag(t) })));
  const seen = new Map();
  for (const e of entries) {
    const all = new Set([e.name, ...e.say].flatMap((t) => [...bag(t).keys()]));
    for (const w of all) seen.set(w, (seen.get(w) || 0) + 1);
  }
  const rare = (w) => Math.log(1 + entries.length / (seen.get(w) || 0.6));
  const vocab = new Set([...KNOWN, ...entries.flatMap((e) => [e.name, ...e.say].flatMap((t) => wordsOf(t)))]);
  for (const d of docs) d.size = Math.sqrt([...d.words].reduce((s, [w]) => s + rare(w) ** 2, 0));
  const whole = new Map(entries.map((e) => [e, new Set([e.name, ...e.say].flatMap((t) => [...bag(t).keys()]))]));
  const count = new Map();
  for (const e of entries) for (const w of new Set([e.name, ...e.say].flatMap((t) => wordsOf(written(t).toLowerCase())))) count.set(w, (count.get(w) || 0) + 1);
  const often = (w) => Math.log(1 + entries.length / ((count.get(w) || 0) + 0.5));
  for (const d of docs) d.sense = sense(d.text, often);
  const asks = new Map(
    entries.map((e) => {
      const text = e.ask.flatMap((a) => [a[0], ...a[2].map((c) => c[0])]).join(" ");
      return [e, { words: new Set(bag(text).keys()), sense: sense(text, often) }];
    }),
  );
  return { entries, docs, rare, often, vocab, whole, asks };
}

const NEAR_APP = {
  food: ["shop"],
  shop: ["food"],
  chat: ["social"],
  social: ["chat"],
  college: ["hostel", "study", "event"],
  hostel: ["college"],
  study: ["college"],
  event: ["college"],
  list: ["study"],
};

// Meaning: the average of the words' numbers, with rare words counting more
let SENSE = null; // word by word, once meaning.js is there
function readMeaning() {
  const raw = Uint8Array.from(atob(MEANING.numbers), (letter) => letter.charCodeAt(0));
  SENSE = { at: new Map(MEANING.words.split(" ").map((word, i) => [word, i])), n: new Int8Array(raw.buffer) };
}
function sense(text, rare) {
  const out = new Float64Array(64);
  for (const w of wordsOf(written(text).toLowerCase())) {
    const i = SENSE.at.get(w) ?? (w.endsWith("s") ? SENSE.at.get(w.slice(0, -1)) : undefined);
    if (i === undefined) continue;
    const k = rare(w);
    for (let j = 0; j < 64; j++) out[j] += k * SENSE.n[i * 64 + j];
  }
  return out;
}
const alike = (a, b) => {
  let s = 0,
    x = 0,
    y = 0;
  for (let i = 0; i < 64; i++) {
    s += a[i] * b[i];
    x += a[i] * a[i];
    y += b[i] * b[i];
  }
  return s / (Math.sqrt(x * y) || 1);
};

function closest(ix, text, app) {
  const q = bag(text, ix.vocab);
  const size = Math.sqrt([...q].reduce((s, [w]) => s + ix.rare(w) ** 2, 0)) || 1;
  const mine = sense(text, ix.often);
  const best = new Map();
  for (const d of ix.docs) {
    const same = [...q].reduce((s, [w]) => s + (d.words.has(w) ? ix.rare(w) ** 2 : 0), 0);
    const b = best.get(d.e) || { words: 0, means: [] };
    b.words = Math.max(b.words, same / (size * d.size || 1));
    b.means.push(alike(mine, d.sense));
    best.set(d.e, b);
  }
  const all = [...q].reduce((t, [w]) => t + ix.rare(w), 0) || 1;
  return [...best]
    .map(([e, b]) => {
      // How much of what they typed this entry knows about at all, questions included
      const covers = [...q].reduce((t, [w]) => t + (ix.whole.get(e).has(w) ? ix.rare(w) : ix.asks.get(e).words.has(w) ? ix.rare(w) * 0.6 : 0), 0) / all;
      b.means.sort((x, y) => y - x);
      const place = !app ? 1 : e.app === app ? 1.12 : NEAR_APP[app]?.includes(e.app) ? 0.88 : 0.6;
      return {
        e,
        score:
          (b.words * W[0] + covers * W[1] + (b.means[0] * 0.6 + (b.means[1] ?? b.means[0]) * 0.4) * W[2] + alike(mine, ix.asks.get(e).sense) * W[3]) * place,
      };
    })
    .sort((a, b) => b.score - a.score);
}
let W = [0.36, 0.24, 0.25, 0.15];
