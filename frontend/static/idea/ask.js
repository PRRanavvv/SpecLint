// Live questions. The server passes the idea to an AI service and sends back one question per line, so the first ones
// show while the rest are still being written. Without a key on the server, or when it fails, the page asks its own.

// The extra things that a choice can add to what has to be built. The AI service may only name these.
const AI_PARTS = [
  "refund",
  "credit",
  "alerts",
  "admin",
  "approve",
  "photos",
  "money",
  "history",
  "waitlist",
  "chat",
  "report",
  "place",
  "update",
  "code",
  "bin",
  "members",
  "search",
  "checkin",
  "calendar",
  "receipt",
  "hide",
  "records",
  "status",
  "reminder",
  "rating",
  "poll",
  "invites",
  "login",
];

const API = (window.SPECLINT_CONFIG?.apiBaseUrl || "").replace(/\/$/, "");
const pause = (ms) => new Promise((done) => setTimeout(done, ms));
const live = { by: undefined, answers: new Map() }; // who writes them: undefined until the server has answered, null when nobody does

// A server that sleeps needs up to a minute to answer
async function askWho() {
  for (const until = Date.now() + 90000; Date.now() < until; await pause(2000)) {
    try {
      const response = await fetch(`${API}/api/health`, { signal: AbortSignal.timeout(20000) });
      const health = await response.json();
      if (health.app === "SpecLint") return health.ai || null;
    } catch {
      // Not awake yet, or no connection.
    }
  }
  return null;
}
const awake = askWho().then((by) => {
  live.by = by;
  showWho();
  if (!by) loadFeatures().catch(() => {});
});

let loading = null;
function loadFeatures() {
  const load = (name) =>
    new Promise((done, fail) => {
      const script = Object.assign(document.createElement("script"), { src: `/static/idea/${name}`, onload: done, onerror: () => fail(new Error(name)) });
      document.head.append(script);
    });
  loading ||= Promise.all(["meaning.js", "features.js"].map(load)).then(openFeatures, (error) => {
    loading = null;
    throw error;
  });
  return loading;
}

const NOTES = {
  asleep: ["The server is still waking up, so these are ready-made questions.", ""],
  awake: ["The server is awake now, so an AI can look at your idea.", "Ask it instead"],
  limit: ["Today's live questions are used up, so these are ready-made ones.", ""],
  often: ["That's a lot of ideas in one minute, so these are ready-made questions.", "Try again"],
  failed: ["The AI didn't answer, so these are ready-made questions.", "Try again"],
  early: ["It stopped early, so there may be more to decide.", ""],
};

// The questions that SpecLint knows for this kind of situation go along, by their ids
const notesFor = (idea, app) =>
  twistsIn(idea, app, understand(idea, app))
    .slice(0, 4)
    .flatMap((found) =>
      twistCards(found)
        .slice(0, 7)
        .map((card) => card.id),
    );

// One checked line of the answer
function takeLine(line, ai) {
  if (typeof line.done === "boolean") ai.done = line.done;
  else if (line.not) ai.not = line.not;
  else if (line.name) Object.assign(ai, { head: line, kind: line.kind });
  else if (line.ask) {
    const choices = line.choices.map(({ label, means, adds }) => ({ label, writes: means, opens: [], adds: adds.filter((id) => AI_PARTS.includes(id)) }));
    ai.list.push({ id: `ai~${ai.list.length}`, from: "ai", part: "core", rank: 1, ready: true, ask: line.ask, why: line.why, choices });
  }
}

async function askLive(mine) {
  const ai = (mine.ai = { on: true, waiting: true, list: [], head: null, kind: null, not: "", note: null });
  const stop = (mine.stop = new AbortController());
  const still = () => state === mine && !stop.signal.aborted;
  if (live.by === undefined) {
    loadFeatures().catch(() => {}); // it may be needed in a moment
    await Promise.race([awake, pause(5000)]);
  }
  if (!still()) return;
  if (!live.by) return askOwn(mine, live.by === undefined ? "asleep" : null);

  const body = JSON.stringify({ idea: mine.text, app: mine.app, kind: mine.which?.label || "", notes: notesFor(mine.text, mine.app) });
  let why = "failed";
  const call = new AbortController();
  const late = setTimeout(() => call.abort(), 60000);
  stop.signal.addEventListener("abort", () => call.abort());
  try {
    if (!live.answers.has(body)) {
      const response = await fetch(`${API}/api/questions`, { method: "POST", headers: { "Content-Type": "application/json" }, body, signal: call.signal });
      if (response.status === 429) why = (await response.json()).reason === "limit" ? "limit" : "often";
      if (!response.ok) throw new Error(String(response.status));
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      const lines = [];
      for (let rest = ""; ;) {
        const { value, done } = await reader.read();
        if (done) break;
        const parts = (rest + value).split("\n");
        rest = parts.pop();
        for (const part of parts) {
          lines.push(JSON.parse(part));
          takeLine(lines.at(-1), ai);
        }
        if (parts.length && still()) redraw(() => {});
      }
      if (ai.done) live.answers.set(body, lines);
    } else for (const line of live.answers.get(body)) takeLine(line, ai);
  } catch {
    ai.done = false;
  } finally {
    clearTimeout(late);
  }
  if (!still()) return;
  if (!ai.not && !ai.kind && ai.list.length < 3) return askOwn(mine, why);
  ai.waiting = false;
  if (!ai.done && !ai.not && !ai.kind) ai.note = "early";
  redraw(() => {});
}

// The page's own questions, which need no server
async function askOwn(mine, note = null) {
  if (!LIB) {
    try {
      await loadFeatures();
    } catch {
      if (state === mine) redraw(() => (mine.ai = { on: true, list: [], not: "The questions didn't load. Check your connection, then press Check it again." }));
      return;
    }
    if (state !== mine) return;
  }
  Object.assign(mine, { ai: { on: false, note }, answers: {}, open: null });
  if (note === "asleep") {
    awake.then(() => {
      if (state === mine && !mine.ai.on) redraw(() => (mine.ai.note = live.by ? "awake" : null));
    });
  }
  carryOver();
  redraw(() => {});
}
