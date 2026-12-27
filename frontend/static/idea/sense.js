// Understands one feature inside an app: who, does what, to what, under which condition, in which app.
// Questions come from the action and from what the thing is: whether money, other people, a limited supply or an earlier value is attached to it.

// life: what happens to it, in order, as clauses that fit after "until" and "before"
const APPS = {
  food: {
    name: "a food or grocery delivery app",
    words:
      /\b(food|grocer\w*|restaurant|canteen|mess\b(?! ?age)|zomato|swiggy|blinkit|zepto|instamart|quick.?commerce|tiffin|meal|order.*\bdriver|driver.*\border)/i,
    who: "customers",
    shop: "the restaurant or shop",
    worker: "the driver",
    has: ["accounts", "money", "alerts", "admin"],
    life: { order: ["the shop accepts it", "it's being made", "a driver is assigned", "it's picked up"] },
  },
  ride: {
    name: "a ride app",
    words: /\b(rides?|cabs?|taxi|uber|ola|rapido|bike taxi|autos?|car ?pool\w*|bus|shuttle)\b/i,
    who: "riders",
    shop: "our team",
    worker: "the driver",
    has: ["accounts", "money", "alerts", "admin", "place"],
    life: {},
  },
  shop: {
    name: "a shopping app",
    words: /\b(shop\w*|e-?commerce|amazon|flipkart|myntra|meesho|store|marketplace|olx|thrift|fashion|clothes)\b/i,
    who: "customers",
    shop: "the seller",
    worker: "the delivery person",
    has: ["accounts", "money", "alerts", "admin", "photos"],
    life: { order: ["it's packed", "it's shipped", "it's out for delivery"] },
  },
  chat: {
    name: "a chat app",
    words: /\b(chat\w*|messag\w+|whatsapp|telegram|dm|discord)\b/i,
    who: "people",
    shop: "our team",
    has: ["accounts", "alerts", "photos"],
    life: {},
  },
  social: {
    name: "a social app",
    words: /\b(social|instagram|insta|reels?|posts?|community|forum|confession\w*|dating|twitter|reddit|meme)/i,
    who: "people",
    shop: "our team",
    has: ["accounts", "alerts", "photos", "admin"],
    life: {},
  },
  college: {
    name: "a college app",
    words: /\b(college|campus|university|attendance|erp|portal|lms|library|placement)/i,
    who: "students",
    shop: "the college",
    has: ["accounts", "admin"],
    life: {},
  },
  hostel: {
    name: "a hostel app",
    words: /\b(hostel|warden|laundry|mess menu|roommate)/i,
    who: "students",
    shop: "the warden",
    has: ["accounts", "admin"],
    life: {},
  },
  study: {
    name: "a study app",
    words: /\b(notes?|study|quiz|flash ?card|learning|course|exam|homework|to-?do|planner|productivity|calendar|reading)/i,
    who: "students",
    shop: "our team",
    has: ["accounts"],
    life: {},
  },
  money: {
    name: "a payments app",
    words: /\b(pay(?:ment)?s?|upi|wallet|bank|expense|bills?|split|budget|finance|money|recharge)\b/i,
    who: "people",
    shop: "our team",
    has: ["accounts", "money", "alerts"],
    life: {},
  },
  media: {
    name: "a music or video app",
    words: /\b(music|songs?|spotify|video|stream\w*|netflix|podcast|movie|ott|playlist)/i,
    who: "people",
    shop: "our team",
    has: ["accounts", "money"],
    life: {},
  },
  event: {
    name: "an events app",
    words: /\b(events?|tickets?|fests?|bookmyshow|concert|show)\b/i,
    who: "people",
    shop: "the organiser",
    has: ["accounts", "money", "alerts", "admin"],
    life: {},
  },
  fitness: {
    name: "a fitness app",
    words: /\b(fitness|gym|workout|health|steps?|run(?:ning)?|yoga|diet|calorie|habit)\b/i,
    who: "people",
    shop: "our team",
    has: ["accounts"],
    life: {},
  },
  list: { name: "a list or planner app", words: /(?!)/, who: "people", shop: "our team", has: ["accounts"], life: {} },
  jobs: {
    name: "a jobs app",
    words: /\b(jobs?|internships?|interns?|hiring|recruit\w*|linkedin|freelanc\w*|career)\b/i,
    who: "applicants",
    shop: "the company",
    has: ["accounts", "alerts", "admin", "photos"],
    life: {},
  },
};

// paid: money is attached. worker: someone starts working on it. scarce: others want the same one. seen: others see or hold a copy.
// before: it had an earlier value. private: it says something about a person. thing: a real object.
const KINDS = {
  setting: {
    ask: "A setting",
    words: "settings?|preferences?|theme|font(?: size)?|language|layout|home ?screen|notification settings|privacy settings|filters?|sound|volume|quality",
    before: 1,
    life: [],
  },
  address: {
    ask: "An address or place",
    words: "address(?:es)?|location|pick ?up points?|drop(?: |-)?(?:off|point|location)|destination|route|stops?",
    before: 1,
    worker: 1,
    life: ["it's accepted", "a driver is assigned", "the driver sets off"],
  },
  sub: {
    ask: "A plan people pay for regularly",
    words: "subscriptions?|memberships?|premium|auto ?pay|renewals?|plans?|passes|pass",
    paid: 1,
    timed: 1,
    life: ["the next payment"],
  },
  ride: {
    ask: "A ride",
    words: "rides?|trips?|cabs?|autos?|lifts?|carpools?",
    paid: 1,
    worker: 1,
    life: ["a driver accepts", "the driver arrives", "the ride starts"],
  },
  booking: {
    ask: "A booking or a seat",
    words: "bookings?|slots?|seats?|tickets?|appointments?|reservations?|tables?|courts?|rooms?|registrations?|rsvps?",
    paid: 1,
    scarce: 1,
    timed: 1,
    life: ["the day before", "an hour before it starts", "it starts"],
  },
  order: {
    ask: "An order",
    words: "orders?|parcels?|deliver(?:y|ies)|packages?|meals?|purchases?|shipments?",
    paid: 1,
    worker: 1,
    thing: 1,
    life: ["it's accepted", "someone starts on it", "it's on its way"],
  },
  cart: {
    ask: "A list or a cart",
    words:
      "carts?|baskets?|wish ?lists?|lists?|playlists?|collections?|folders?|items?|products?|songs?|episodes?|movies?|recipes?|sizes?|courses?|chapters?|flash ?cards?",
    life: [],
  },
  person: {
    ask: "Another person",
    words:
      "someone|somebody|people|persons?|friends?|contacts?|followers?|drivers?|sellers?|strangers?|seniors?|buyers?|exes|ex|members?|riders?|delivery (?:guys?|boys?|person|partner)|professors?|teachers?|recruiters?|roommates?",
    private: 1,
    seen: 1,
    life: [],
  },
  message: {
    ask: "A message",
    words: "messages?|chats?|dms?|texts?|voice ?notes?|conversations?|calls?|emails?|mails?|replies|reply",
    seen: 1,
    private: 1,
    life: ["it's delivered", "it's read"],
  },
  review: { ask: "A review or rating", words: "reviews?|ratings?|feedback|comments?", seen: 1, life: ["someone answers it", "a week passes"] },
  post: {
    ask: "Something people post",
    words: "posts?|tags?|photos?|pictures?|pics?|videos?|reels?|stor(?:y|ies)|captions?|tweets?|polls?|notices?|announcements?|confessions?|listings?|ads?",
    seen: 1,
    life: ["someone replies", "a day passes"],
  },
  file: {
    ask: "A file or notes",
    words: "files?|notes?|documents?|docs?|pdfs?|resumes?|cvs?|certificates?|submissions?|assignments?|reports?|slides",
    seen: 1,
    life: ["someone opens it", "the deadline"],
  },
  account: {
    ask: "Personal details",
    words:
      "accounts?|profiles?|user ?names?|(?:display |real )?names?|passwords?|email ids?|phone numbers?|mobile numbers?|numbers?|bio|dp|details|identity|status|online status|last seen|search history|watch history|history",
    before: 1,
    private: 1,
    seen: 1,
    life: [],
  },
  group: { ask: "A group", words: "groups?|teams?|clubs?|communit(?:y|ies)|channels?|class(?:es)?|batches", seen: 1, life: [] },
  payment: {
    ask: "Money or a bill",
    words:
      "payments?|bills?|money|refunds?|transactions?|invoices?|receipts?|tips?|balance|cashback|expenses?|fees?|fare|dues|budget|coupons?|credits?|points|statements?",
    paid: 1,
    private: 1,
    life: ["it's sent", "it arrives"],
  },
  request: {
    ask: "A request someone has to answer",
    words:
      "requests?|leaves?|complaints?|applications?|forms?|permissions?|gate ?pass(?:es)?|night ?outs?|outpass(?:es)?|appeals?|tickets? raised|queries|quer(?:y|ies)|doubts?|questions?",
    worker: 1,
    private: 1,
    life: ["someone opens it", "it's approved"],
  },
  record: {
    ask: "Marks, attendance or records",
    words: "attendance|marks|grades?|results?|records?|electives?|subjects?|time ?tables?|schedules?|menus?|stats|progress|data|scores?",
    private: 1,
    before: 1,
    life: [],
  },
  log: {
    ask: "Something people track",
    words: "goals?|streaks?|habits?|workouts?|runs?|steps|tasks?|to-?dos?|entr(?:y|ies)|sessions?|timers?|routines?",
    before: 1,
    life: ["the day ends"],
  },
  alert: { ask: "A notification", words: "notifications?|reminders?|alerts?|alarms?", timed: 1, life: [] },
  event: {
    ask: "An event",
    words: "events?|workshops?|meetings?|matches|fests?|live ?streams?",
    timed: 1,
    seen: 1,
    scarce: 1,
    life: ["the day before", "it starts"],
  },
  other: { ask: "Something else", words: "(?!)", life: [] },
};

// The first match in the idea is what it does. Verbs that start a whole new feature ("return", "book", "rate") are left to the library of features.
const ACTIONS = {
  pause: { verb: "pause", words: "paus\\w+|freez\\w+|put on hold|hold off|stop for|skip\\w*|take a break|snooz\\w+" },
  extend: { verb: "extend", words: "extend\\w*|extra time|more time|postpon\\w+|prolong|delay\\w*|reschedul\\w+|renew\\w*|push back" },
  schedule: {
    verb: "schedule",
    words: "schedul\\w+|send (?:it |them )?later|later at|set a time|at a (?:set|fixed|later) time|in advance|auto(?:matically)? (?:send|post|publish|order)",
  },
  undo: { verb: "undo", words: "undo\\w*|revers\\w+|revert\\w*|reset\\w*|restor\\w+|roll ?back|go back to|bring back|get back|recover\\w*|unsend|take back" },
  cancel: { verb: "cancel", words: "cancel\\w*|call off|withdraw\\w*|back out|opt out|unsubscribe" },
  delete: { verb: "delete", words: "delet\\w+|remov\\w+|eras\\w+|clear\\w*|wip(?:e|ing)|get rid of|disappear\\w*|vanish\\w*" },
  repeat: { verb: "repeat", words: "repeat\\w*|re-?order\\w*|again|duplicat\\w+|same as last|copy|clone|one.?tap|replay|loop" },
  combine: {
    verb: "combine",
    words:
      "merg\\w+|combin\\w+|club(?:bing)? (?:two|2|both|my|orders|together)|together in one|join two|link two|group (?:my|orders|items)|split\\w*|divid\\w+",
  },
  transfer: {
    verb: "pass on",
    words:
      "transfer\\w*|gift\\w*|give (?:it|my|them|away)|pass (?:it|on|my)|hand over|swap\\w*|exchang\\w+|send (?:it )?to (?:a |my )?(?:friend|someone)|resell\\w*|donat\\w+",
  },
  hide: {
    verb: "hide",
    words:
      "hid(?:e|ing|den)|mut(?:e|ing)|block\\w*|archiv\\w+|invisible|incognito|private(?:ly)?|anonym\\w+|blur\\w*|restrict\\w*|without (?:them|anyone|others) (?:knowing|seeing)|turn off|disabl\\w+|lock\\w*|ghost mode",
  },
  approve: { verb: "approve", words: "approv\\w+|accept\\w*|confirm\\w*|verif\\w+|reject\\w*|permission|sign off|allow\\w* (?:only )?after" },
  limit: { verb: "limit", words: "limit\\w*|cap(?:ped|ping)?|maximum|max|at most|only \\d+|not more than|budget" },
  export: { verb: "export", words: "export\\w*|download\\w*|print\\w*|as (?:a )?(?:pdf|excel|csv)|offline|backup|back up|screenshot\\w*" },
  save: { verb: "save", words: "sav(?:e|ing)|bookmark\\w*|pin(?:ned|ning)?|favou?rite\\w*|star(?:red)?|wishlist|for later|remember\\w*|draft\\w*" },
  report: { verb: "report", words: "report\\w*|flag\\w*|complain\\w*|disput\\w+|raise (?:a |an )?(?:issue|query|complaint|dispute)|wrong(?:ly)?" },
  find: { verb: "find", words: "filter\\w*|sort\\w*|search\\w*|find\\w*|only show|show only|look up" },
  tell: { verb: "be told about", words: "notif\\w+|remind\\w*|alert\\w*|tell me|let me know|warn\\w*|ping|auto ?reply" },
  compare: { verb: "see", words: "see|show(?:s|ing)?|view\\w*|track\\w*|compar\\w+|check\\w*|display\\w*|know|count\\w*|summar\\w+|live" },
  share: { verb: "share", words: "shar(?:e|ing)|invit\\w+|forward\\w*|send|collab\\w*|add (?:a )?(?:friend|people|someone)|tag\\w*" },
  change: {
    verb: "change",
    words:
      "chang\\w+|edit\\w*|updat\\w+|modif\\w+|renam\\w+|switch\\w*|correct\\w*|replac\\w+|adjust\\w*|customi[sz]\\w+|mov(?:e|ing)|choos\\w+|select\\w*|pick(?! ?up)|set|convert\\w*|upgrad\\w+|downgrad\\w+|speed|slow|reorder|rearrang\\w+",
  },
  add: {
    verb: "add",
    words:
      "add\\w*|attach\\w*|upload\\w*|tip\\w*|leav(?:e|ing) (?:a )?note|writ(?:e|ing)|put|includ\\w+|creat\\w+|mak(?:e|ing)|record\\w*|repl(?:y|ies|ying)|react\\w*|appl(?:y|ying)|join\\w*",
  },
};

// Openings that say "here comes a feature" and nothing else
const LEAD =
  /^(?:\s*(?:hey|hi|so|ok|basically|maybe|like|please|pls|also|and|i|we|it'?s|there should be|you should|it should|the app should|app should|should|want|wanna|would like|need|to be able to|to have|be able to|being able to|able to|to|can we|can|could|let|lets|let's|allow(?:ing)?|enabl(?:e|ing)|letting|give|giving|have|having|add(?:ing)?|build(?:ing)?|mak(?:e|ing)|creat(?:e|ing)|implement(?:ing)?|introduc(?:e|ing)|an?|the|some|new|option|feature|button|way|ability|function(?:ality)?|system|mode|something|that|which|where|for|of|will|would|lets? you|help(?:s)?|users?|people|students?|customers?|riders?|everyone|anyone|me|us|you|u|someone who)\b[\s,:-]*)+/i;

const NOUNS = Object.entries(KINDS)
  .filter(([id]) => id !== "other")
  .map(([id, k]) => [id, new RegExp(`\\b(?:${k.words})\\b`, "gi")]);
const VERBS = Object.entries(ACTIONS).map(([id, a]) => [id, new RegExp(`\\b(?:${a.words})\\b`, "i")]);
const NUMBERS = { one: 1, once: 1, two: 2, twice: 2, three: 3 };

const oneOf = (word) => {
  const w = word.toLowerCase();
  if (
    /^(settings|preferences|marks|points|details|stats|steps|dues|attendance|money|status|history|data|progress|feedback|premium|address|bus|canvas|pass|class)$/.test(
      w,
    )
  )
    return w;
  if (/(ss|x|ch|sh)es$/.test(w)) return w.replace(/es$/, "");
  if (/stories$/.test(w)) return "story";
  if (/ies$/.test(w)) return w.replace(/ies$/, "y");
  return w.replace(/([^s])s$/, "$1");
};
const tidy = (clause) =>
  clause
    .replace(/[!?.\s]+$/g, "")
    .replace(/\b(?:for|to) (?:us|me|you|them)$/i, "")
    .replace(/^some\b/i, "a")
    .replace(/\bsome (?=\w+ (?:is|has|gets?))/i, "a ")
    .replace(/\b(im|i'm)\b/gi, "I'm")
    .trim();

// "before some driver is assigned to pick up that order for us!" -> before, "a driver is assigned"
function condition(text) {
  const found = [];
  const time =
    /\b(before|until|till|upto|up to|unless|only if|only when|only after|after|once|if|when(?:ever)?|while|as long as)\s+(.+?)(?=(?:,|;|\bso that\b|\bso\b|\bbut\b|\bonly (?=till|until|before)|\band then\b|\bbefore\b|\buntil\b|\btill\b|\bonly if\b|$))/gi;
  for (const m of text.matchAll(time)) {
    let clause = tidy(m[2]);
    // "a driver is assigned to pick up that order" says enough at "assigned"
    const cut = /^(.*?\b(?:is|are|was|gets?|got|has been|have been)\s+\w+)\s+(?:to|for|by)\b/i.exec(clause);
    if (cut) clause = cut[1];
    const word = m[1].toLowerCase();
    const type = /before|until|till|up ?to/.test(word)
      ? "before"
      : /only if|only when|as long as|unless/.test(word)
        ? word === "unless"
          ? "unless"
          : "if"
        : /if|when|while/.test(word)
          ? "cause"
          : "after";
    if (type === "after" && word === "once" && /^(?:a|in|per|every)\b/i.test(clause)) continue;
    if (clause.split(/\s+/).length < 1 || clause.length > 90) continue;
    if (/^(?:i|we|they|you) (?:want|need)\b/i.test(clause)) continue;
    found.push({ type, clause, said: `${word} ${clause}` });
  }
  const often =
    /\b(?:only\s+)?(once|twice|\d+\s*(?:times?|x))\s+(?:in\s+|per\s+|every\s+|each\s+)?(?:an?\s+|every\s+|each\s+)?(\d*\s*(?:day|week|month|year|semester|term|hour)s?)\b/i.exec(
      text,
    );
  if (often) found.push({ type: "often", clause: often[0].trim(), said: often[0].trim() });
  const span =
    /\b(?:within|for|upto|up to|in|max(?:imum)?|at most|under|not more than)\s+(\d+|an?|one|two|few)\s*(sec\w*|min\w*|hours?|hrs?|days?|weeks?|months?|years?)\b/i.exec(
      text,
    );
  if (span && !often) found.push({ type: "span", clause: span[0].trim(), said: span[0].trim() });
  const count = !often && !span && /\b(?:only|max(?:imum)?|at most|up ?to|not more than|limit of)\s+(?:₹|rs\.? ?)?(\d[\d,]*)\s*(\w+)?/i.exec(text);
  if (count) found.push({ type: "count", clause: count[0].trim(), said: count[0].trim() });
  return found.filter((c, i) => !found.some((d, j) => j < i && d.said.includes(c.said)));
}

// A "shared grocery list" is a list, not a grocery delivery app. The last word says what an app is, unless the topic has an app of its own.
const LISTY = /\b(?:lists?|check ?lists?|diary|journal|planner|tracker|log ?book|notebook|organi[sz]er|reminders?)(?: app)?\s*$/i;
const appOf = (text) => {
  const id = Object.keys(APPS).find((key) => key !== "list" && APPS[key].words.test(text)) || "";
  return LISTY.test(text) && !["money", "fitness", "study", "college", "hostel", "jobs"].includes(id) ? "list" : id;
};

function understand(text, app, fix = {}) {
  const body = (typeof written === "function" ? written(text) : text).trim();
  const lead = LEAD.exec(body)?.[0].length || 0;
  const rest = body.slice(lead);
  // The condition isn't what the feature does, so look for the action before it.
  const conds = condition(body);
  const firstCond = conds.length ? Math.max(0, rest.toLowerCase().indexOf(conds[0].said.toLowerCase())) || rest.length : rest.length;
  const zones = [rest.slice(0, firstCond), rest, body];
  let action = "",
    at = 0,
    verbText = "",
    zoneText = rest;
  for (const zone of zones) {
    const hits = VERBS.map(([id, re]) => {
      const m = re.exec(zone);
      return m ? { id, at: m.index, word: m[0] } : null;
    })
      .filter(Boolean)
      .sort((a, b) => a.at - b.at || b.word.length - a.word.length);
    // "add", "see" and "share" are weak: a clearer verb close by wins
    const weak = new Set(["add", "compare", "share", "change", "find"]);
    const best = hits.find((h) => !weak.has(h.id) && h.at <= hits[0].at + 40) || hits[0];
    if (best) {
      action = best.id;
      at = best.at;
      verbText = best.word;
      zoneText = zone;
      break;
    }
  }
  // The thing: the first known noun after the action, taking the last word of a pair such as "delivery address"
  const nouns = [];
  for (const [id, re] of NOUNS) for (const m of zoneText.matchAll(re)) nouns.push({ id, at: m.index, end: m.index + m[0].length, word: m[0] });
  nouns.sort((a, b) => a.at - b.at || b.end - a.end);
  const own = nouns.filter((n) => n.at !== at && !(n.at > at && n.end <= at + verbText.length));
  let thing = own.find((n) => n.at > at) || own[own.length - 1] || nouns.find((n) => n.at >= at);
  if (!thing) {
    for (const [id, re] of NOUNS)
      for (const m of body.matchAll(re)) if (!thing || m.index < thing.at) thing = { id, at: m.index, end: m.index + m[0].length, word: m[0], far: true };
  }
  for (let next; thing && !thing.far && (next = own.find((n) => n !== thing && n.at >= thing.end && n.at - thing.end <= 1));) thing = next;

  const appId = fix.app || appOf(app || "") || (app ? "" : appOf(body));
  const A = APPS[appId];
  const kind = fix.kind || thing?.id || "";
  const K = { ...(KINDS[kind] || {}) };
  K.life = A?.life[kind] || K.life || [];
  if (kind === "address" && appId === "ride") K.life = ["a driver accepts", "the driver arrives", "the ride starts"];
  if (kind === "address" && !["food", "ride", "shop"].includes(appId)) {
    K.worker = 0;
    K.life = [];
  }
  if (kind === "booking" && ["college", "hostel", "study"].includes(appId)) K.paid = 0;
  const word = fix.word || (thing ? oneOf(thing.word) : "");
  const many = /^(settings|preferences|marks|points|details|stats|steps|dues)$/.test(word);
  const said =
    /\b(customers?|riders?|passengers?|students?|sellers?|teachers?|professors?|admins?|drivers?|users?|members?|hostellers?|freshers?|recruiters?|applicants?|wardens?|organi[sz]ers?|hosts?|parents?|seniors?)\b/i.exec(
      body.slice(0, Math.max(lead + at, 1)),
    );
  const who = fix.who || (said ? (/^users?$/i.test(said[0]) ? A?.who || "people" : `${oneOf(said[0])}s`) : A?.who || "people");
  return {
    app: appId,
    appText: app || (A ? A.name : ""),
    guessed: !app && Boolean(A),
    who,
    action: fix.action || action,
    verbText,
    kind,
    thing: word || (kind ? KINDS[kind].ask.toLowerCase().replace(/^an? /, "") : ""),
    many,
    K,
    conds,
    shop: A?.shop || "our team",
    worker: A?.worker || "the person doing it",
    has: A?.has || [],
    text: body,
  };
}
