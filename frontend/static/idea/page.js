// The idea tool's page: what the student typed, the questions, the plan, and what has to be built.

const $ = (id) => document.getElementById(id);
const esc = (text) => String(text ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

// What well-known apps decided, each from its own help page or a regulator, checked 27 December 2026.
const REAL = {
  "return.window": ["Flipkart gives 7 days for phones and 3 for winter clothes.", "https://stories.flipkart.com/flipkart-product-returns-process"],
  "chat.unsend": ["On Telegram, either person can delete any message for both, at any time.", "https://telegram.org/faq"],
  "chat.late": [
    "Snapchat clears a chat 24 hours after everyone has seen it, unless they change that.",
    "https://help.snapchat.com/hc/en-gb/articles/7012334940948-When-does-Snapchat-delete-Snaps-and-Chats",
  ],
  "group.size": ["A Telegram group holds up to 200,000 people.", "https://telegram.org/faq"],
  "group.link": ["Telegram lets a link stop after a time or a number of uses.", "https://telegram.org/blog/autodelete-inv2"],
  "split.edit": [
    "On Splitwise, anyone in the group can change any expense.",
    "https://kb.splitwise.com/groups/can-i-prevent-group-members-from-changing-expenses-or-set-permissions",
  ],
  "repeat.before": [
    "In India, banks must warn people at least 24 hours before an automatic payment.",
    "https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13374",
  ],
  "repeat.cap": [
    "In India, up to ₹15,000 can go through without an extra approval each time.",
    "https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13374",
  ],
  "share.limits": ["Telegram takes files up to 2 GB on a free account.", "https://telegram.org/faq"],
  "share.old": [
    "A Snapchat story usually goes away after 24 hours.",
    "https://help.snapchat.com/hc/en-gb/articles/7012334940948-When-does-Snapchat-delete-Snaps-and-Chats",
  ],
  "signin.leave": ["Telegram deletes an account that isn't used for 18 months.", "https://telegram.org/faq"],
};

const TRY = [
  ["cancel an order before a driver is assigned", "food delivery app"],
  ["adding a feature that reverses the user's settings", ""],
  ["alarm that wont stop till my roommate is also awake", ""],
];
const pickList = (key, now, options) =>
  `<select data-fix="${key}" data-key="fix-${key}" aria-label="${{ app: "Kind of app", who: "Who", action: "What they do", kind: "To what" }[key]}">${options.map(([value, label]) => `<option value="${esc(value)}" ${value === now ? "selected" : ""}>${esc(label)}</option>`).join("")}</select>`;
// The idea said back as one sentence. Changing a word changes the questions.
function sentence(r) {
  const { s } = r;
  const app = pickList("app", s.app, [["", s.app ? "another kind of app" : "some kind of app"], ...Object.entries(APPS).map(([id, a]) => [id, a.name])]);
  const who = pickList(
    "who",
    s.who,
    [...new Set([s.who, APPS[s.app]?.who, "customers", "students", "teachers", "drivers", "sellers", "members", "people"].filter(Boolean))].map((w) => [w, w]),
  );
  const verb = pickList("action", s.action, [...(s.action ? [] : [["", "do something"]]), ...Object.entries(ACTIONS).map(([id, a]) => [id, a.verb])]);
  const t = s.kind || s.thing ? (KINDS[s.kind]?.before && s.kind !== "address" ? phrases(s).their : phrases(s).a) : "";
  const thing = pickList("kind", s.kind, [
    [s.kind, t || "to something"],
    ...Object.entries(KINDS)
      .filter(([id]) => id !== s.kind)
      .map(([id, k]) => [id, k.ask.toLowerCase()]),
  ]);
  return `<div class="say">In ${app}, ${who} can ${verb} ${thing}${r.said.length ? `, <b>${esc(r.said.join(", "))}</b>` : ""}.</div>`;
}

function grow() {
  for (const id of ["idea", "fact"]) {
    const box = $(id);
    if (box) {
      box.style.height = "auto";
      box.style.height = `${box.scrollHeight}px`;
    }
  }
}
addEventListener("input", grow);
const icon = `<svg width="9" height="9" viewBox="0 0 9 9" aria-hidden="true"><path d="M1 1l7 7M8 1L1 8" stroke="currentColor" stroke-width="1.5"/></svg>`;
let lastParts = [];

function render() {
  if (!state) {
    document.body.removeAttribute("data-on");
    $("out").innerHTML = "";
    $("size").innerHTML = projectList();
    draw([]);
    return;
  }
  document.body.dataset.on = "";
  const r = resolve();
  const { list } = r;
  state.now = r;
  const asking = ["ask", "unclear", "confirm", "which", "wait", "not"].includes(r.mode);
  const main = list.filter(({ card }) => card.rank === 1);
  const left = main.filter(({ card }) => !settled(card.id)).length;
  // A long list is shown a few at a time, but the headline always counts all of it.
  let room = main.length > 10 ? 7 : 99;
  const now = main.filter(({ card, because }) => settled(card.id) || state.answers[card.id] || because || room-- > 0);
  const more = main.length - now.length;
  const later = list.filter(({ card }) => card.rank === 2);
  const need = asking ? [] : parts(r);
  const build = need.filter((p) => !(p.base && project.have.has(p.id)));
  const least = asking ? { parts: [] } : smallest();
  lastParts = build;
  if (state.open === null && !asking) state.open = now.find(({ card }) => !settled(card.id) && !state.answers[card.id])?.card.id || "";
  const asksFact = list.some(({ card }) => card.id.startsWith("fact."));
  const clash = CLASHES.filter(([a, b]) => [a, b].every(([id, choice]) => state.answers[id]?.choice === choice && list.some(({ card }) => card.id === id)));

  $("out").innerHTML = `${noteMarkup(state.ai?.note)}${readMarkup(r)}${r.ai || (asking && r.mode !== "unclear" && r.mode !== "confirm") ? "" : hardMarkup(r)}
    ${asksFact ? `<div class="hinge"><label for="fact">It only works if the app knows</label><textarea id="fact" data-key="fact" rows="1" maxlength="120" placeholder="the dog was fed today">${esc(factFor(r))}</textarea><p>${factFor(r) ? "Everything else depends on this. Change it if it's not quite right." : "Finish the sentence. Everything else depends on it."}</p></div>` : ""}
    ${
      asking
        ? ""
        : `<div class="head"><h2>${left ? `${left} thing${left === 1 ? "" : "s"} to decide` : "Everything's decided"}</h2><span>${main.length - left} of ${main.length} decided</span></div>
    ${clash.map(([, , text]) => `<div class="clash"><b>Two answers don't fit together</b>${esc(text)}</div>`).join("")}
    <div class="cards">${now.map((item) => cardMarkup(item, r)).join("")}</div>
    ${r.ai?.waiting ? `<p class="more" role="status" data-thinking>Still thinking</p>` : ""}
    ${more ? `<p class="more">${more} more after these</p>` : ""}
    ${later.length ? `<details class="later" ${state.later ? "open" : ""}><summary>${later.length} more that can wait</summary><div class="cards" style="border-top:0">${later.map((item) => cardMarkup(item, r)).join("")}</div></details>` : ""}
    ${callMarkup(r, build, least)}`
    }`;

  const loose = build.filter((p) => p.loose).length;
  const each = project.team > 1 ? `About ${Math.ceil(build.length / project.team)} each for ${project.team} people.` : "";
  $("size").innerHTML = asking
    ? projectList()
    : `
    <div class="size"><h3>${build.length} thing${build.length === 1 ? "" : "s"} to build</h3>
      <p class="soft">${loose === build.length && loose === 1 ? "It can't be started until you decide." : loose ? `${loose} can't be started until you decide.` : "You could start on all of it today."} ${each}</p>
      <ul class="parts">${need
        .map((p) => {
          const have = p.base && project.have.has(p.id);
          return `<li data-part="${p.id}" ${have ? "data-have" : ""}><i style="background:${have ? "transparent;box-shadow:inset 0 0 0 1.5px var(--line)" : tone(p)}"></i><span>${esc(p.name)}</span>${p.base ? `<label><input type="checkbox" data-have-it="${p.id}" data-key="have-${p.id}" ${have ? "checked" : ""}>We have this</label>` : p.loose ? "<em>Undecided</em>" : ""}</li>`;
        })
        .join("")}</ul>
      <div class="team"><label for="team">People building it</label><select id="team" data-key="team">${[1, 2, 3, 4, 5].map((n) => `<option ${n === project.team ? "selected" : ""}>${n}</option>`).join("")}</select></div>
      ${least.parts.length < build.length ? `<div class="smaller">The smallest version has ${least.parts.length}. <button class="link" type="button" data-smallest data-key="smallest">Shrink it to that</button></div>` : ""}
    </div>${projectList()}`;
  grow();
  draw(build);
}

// Why these are ready-made questions, or why there are only a few
const noteMarkup = (note) =>
  note
    ? `<p class="note-line">${esc(NOTES[note][0])}${NOTES[note][1] ? ` <button class="link" type="button" data-live data-key="live">${esc(NOTES[note][1])}</button>` : ""}</p>`
    : "";

// What makes it hard, in the student's own terms. They can take one away or add one.
const hardMarkup = (r) =>
  `<div class="read hard"><span>What makes it hard</span>${(r.twists || []).map(({ w }) => `<button class="chip" type="button" data-notwist="${w.id}" data-key="twist-${w.id}" aria-label="Remove: ${esc(w.name)}">${esc(capital(w.name))}${icon}</button>`).join("")}<select id="twist" data-key="twist" aria-label="Add something that makes it hard"><option value="">${r.twists?.length ? "Add another" : "Pick something"}</option>${[
    ...TWISTS,
  ]
    .sort((x, y) => x.name.localeCompare(y.name))
    .filter((w) => !(r.twists || []).some((o) => o.w.id === w.id))
    .map((w) => `<option value="${w.id}">${esc(capital(w.name))}</option>`)
    .join("")}</select></div>`;

// What SpecLint thinks it is. When it isn't sure, it asks before it asks anything else.
function readMarkup(r) {
  const options = r.ranks.map(({ e }) => `<button class="pick" type="button" data-entry="${e.id}" data-key="entry-${e.id}">${esc(e.name)}</button>`).join("");
  const mine =
    r.guess && !r.ranks.some(({ e }) => e.name.toLowerCase() === r.guess.toLowerCase())
      ? `<button class="pick" type="button" data-entry="" data-ok data-key="entry-own">${esc(r.guess)}</button>`
      : "";
  if (r.mode === "wait") return `<div class="wait" role="status"><p>Working out what makes this one hard</p><i></i><i></i><i></i></div>`;
  if (r.mode === "not") return `<div class="ask"><h2>That's not a feature yet</h2><p>${esc(r.ai.not)}</p></div>`;
  if (r.mode === "ai")
    return `<div class="read ai"><b>${esc(r.head?.name || capital(state.text))}</b>${r.head?.reading ? `<p>${esc(r.head.reading)}</p>` : ""}${r.head?.hard.length ? `<p class="hardest">What makes it hard: ${esc(r.head.hard.join(", ").toLowerCase())}</p>` : ""}</div>`;
  if (r.mode === "which")
    return `<div class="ask"><h2>${esc(r.which.ask)}</h2><p>You didn't say what it's for, and the questions depend on it.</p><div class="picks">${r.which.picks.map(([label], i) => `<button class="pick" type="button" data-which="${i}" data-key="which-${i}">${esc(label)}</button>`).join("")}<button class="pick quiet" type="button" data-which="skip" data-key="which-skip">Something else</button></div></div>`;
  if (r.mode === "twist") return `<div class="read"><p>I don't know this exact feature yet, but I know what makes it hard. So I'll ask about that.</p></div>`;
  if (r.mode === "ask")
    return `<div class="ask"><h2>${r.ranks.length + (mine ? 1 : 0) > 1 ? "Is it one of these?" : "Is it this one?"}</h2><p>I'd rather check than ask you the wrong questions.</p><div class="picks">${r.wholeFeature ? mine + options : options + mine}<button class="pick quiet" type="button" data-entry="${mine ? "none" : ""}" data-key="entry-none">${r.ranks.length + (mine ? 1 : 0) > 1 ? "None of these" : "No"}</button></div></div>`;
  if (r.mode === "confirm")
    return `<div class="ask"><h2>Did I get this right?</h2><p>I don't know this one well yet, so fix any word that's wrong.</p>${sentence(r)}<div class="picks yes"><button class="pick" type="button" data-ok data-key="ok">Yes, that's it</button></div><div class="read">${adder(r)}</div></div>`;
  if (r.mode === "entry")
    return `<div class="read"><span>${state.entry ? "You picked" : "I read this as"}</span><b>${esc(r.entry.name)}</b><button class="link" type="button" data-other data-key="other">${state.other ? "Keep it" : "Not this?"}</button></div>
    ${
      state.other
        ? `<div class="ask small"><div class="picks">${r.ranks
            .filter(({ e }) => e !== r.entry)
            .slice(0, 3)
            .map(({ e }) => `<button class="pick" type="button" data-entry="${e.id}" data-key="entry-${e.id}">${esc(e.name)}</button>`)
            .join("")}<button class="pick quiet" type="button" data-entry="" data-key="entry-none">None of these</button></div></div>`
        : ""
    }`;
  if (r.mode === "whole")
    return `<div class="read"><span>This looks like</span>${shownMoves(r)
      .map(
        (id) =>
          `<button class="chip" type="button" data-off="${id}" data-key="off-${id}" aria-label="Remove ${esc(MOVES.find((m) => m.id === id).name)}">${esc(MOVES.find((m) => m.id === id).name)}${icon}</button>`,
      )
      .join("")}${adder(r)}</div>`;
  if (r.mode === "inside") return `<div class="read whole">${sentence(r)}<p>Tap a word to change it.</p></div>`;
  return `<div class="ask"><h2>${r.mode === "fact" ? "This one is new to me" : "I don't get this one yet"}</h2><p>${r.mode === "fact" ? "So I'll ask about the one thing it depends on. Or tell me what it does:" : "Tell me what happens, and I'll ask about that:"}</p>${sentence(r)}<div class="read">${adder(r)}</div></div>`;
}
const adder = (r) =>
  `<select id="add" data-key="add" aria-label="Add something it also does"><option value="">${r.moves.length ? "Add another" : "Or pick a whole feature"}</option>${MOVES.filter(
    (m) => !r.moves.includes(m.id),
  )
    .map((m) => `<option value="${m.id}">${esc(m.name)}</option>`)
    .join("")}</select>`;

function cardMarkup({ card, because }, r) {
  const a = state.answers[card.id];
  const done = settled(card.id);
  const open = state.open === card.id;
  const chosen = a?.choice != null ? words(card.choices[a.choice].writes, card, r) : a?.own;
  return `<div class="card" ${done ? "data-done" : ""} ${open ? "data-open" : ""}>
    <button type="button" data-card="${card.id}" data-key="card-${card.id}" aria-expanded="${open}"><b>${because && !open ? "" : ""}${esc(done && !open ? chosen : words(card.ask, card, r))}${because && !done ? `<span class="because">Because you chose \u201c${esc(because.label)}\u201d</span>` : ""}${a?.said && done ? `<span class="because">You already said this</span>` : ""}${a?.from && done ? `<span class="because">Same as in \u201c${esc(a.from)}\u201d</span>` : ""}</b>${a?.unsure ? "<i>Not sure yet</i>" : done && !open ? "<i>Change</i>" : ""}</button>
    ${
      open
        ? `<div class="in"><p class="why">${esc(words(card.why, card, r))}</p>
      <div class="picks">${card.choices
        .map(
          (c, i) =>
            `<button class="pick" type="button" data-pick="${i}" data-for="${card.id}" data-key="pick-${card.id}-${i}" aria-pressed="${a?.choice === i}">${esc(words(c.label, card, r))}${
              c.adds.filter((id) => !(PARTS[id][1] && project.have.has(id)) && !lastParts.some((p) => p.id === id && a?.choice !== i)).length
                ? `<em>Adds ${c.adds
                    .filter((id) => !(PARTS[id][1] && project.have.has(id)) && !lastParts.some((p) => p.id === id && a?.choice !== i))
                    .map((id) => PARTS[id][0].toLowerCase())
                    .join(" and ")}</em>`
                : ""
            }</button>`,
        )
        .join("")}
        <button class="pick quiet" type="button" data-unsure="${card.id}" data-key="unsure-${card.id}" aria-pressed="${Boolean(a?.unsure)}">Not sure yet</button></div>
      <form class="own" data-own="${card.id}"><input aria-label="Your own answer" data-key="own-${card.id}" placeholder="${card.choices.length ? "Or say it your way" : "Say it your way"}" value="${esc(a?.own || "")}"><button class="pick" aria-label="Save your answer">Save</button></form>
      ${REAL[card.id] ? `<p class="real"><a href="${REAL[card.id][1]}" target="_blank" rel="noopener">${esc(REAL[card.id][0])}</a></p>` : ""}</div>`
        : ""
    }</div>`;
}

function callMarkup(r, build, least) {
  const w = CARD["worth.without"];
  const a = state.answers["worth.without"];
  if (!a || state.open === "worth.without") {
    return `<div class="call"><h2>${w.ask}</h2><p class="facts">${w.why}</p><div class="row">${w.choices.map((c, i) => `<button class="btn quiet" type="button" data-pick="${i}" data-for="worth.without" data-key="pick-worth-${i}">${c.label}</button>`).join("")}</div></div>`;
  }
  const open = r.list.filter(({ card }) => !settled(card.id)).length;
  return `<div class="call"><h2>Your call</h2><div class="facts">
      <span><b>If you never build it:</b> ${w.choices[a.choice].label.toLowerCase()}. <button class="link" type="button" data-card="worth.without" data-key="worth-change">Change</button></span>
      <span><b>If you do:</b> ${build.length} thing${build.length === 1 ? "" : "s"} to build${least.parts.length < build.length ? `, or ${least.parts.length} for the smallest version` : ""}.</span>
      <span><b>Still open:</b> ${open ? `${open} decision${open === 1 ? "" : "s"}` : "nothing"}.</span></div>
    <div class="row"><button class="btn" type="button" data-keep data-key="keep">Keep it</button>${least.parts.length < build.length ? `<button class="btn quiet" type="button" data-smallest data-key="shrink">Shrink it</button>` : ""}<button class="btn quiet" type="button" data-drop data-key="drop">Drop it</button></div></div>
    <div class="take"><button class="btn" type="button" data-copy data-key="copy">Copy the plan</button><button class="btn" type="button" data-show data-key="show">${state.showText ? "Hide the plan" : "See the plan"}</button></div>
    ${state.showText ? `<div class="text">${esc(handover(r, build))}</div>` : ""}`;
}

const projectList = () =>
  project.ideas.length
    ? `<div class="project"><h3>Your project so far</h3><ul>${project.ideas.map((i) => `<li><b>${esc(capital(i.text))}</b><br>${i.kept ? `Kept, ${i.size} things to build` : `Dropped. That's ${i.size} things you don't have to build`}</li>`).join("")}</ul></div>`
    : "";

// The plan as text: what's decided, what isn't, and what has to be built
function handover(r, build) {
  const line = ({ card }) => {
    const a = state.answers[card.id];
    return `- ${a.choice != null ? words(card.choices[a.choice].writes, card, r) : `${words(card.ask, card, r)} ${a.own}`}`;
  };
  const done = r.list.filter(({ card }) => settled(card.id));
  const open = r.list.filter(({ card }) => !settled(card.id));
  return [
    `# ${capital(state.text.trim())}`,
    r.s.app ? `In ${APPS[r.s.app].name}, for ${r.s.who}.` : "",
    factFor(r) && r.list.some(({ card }) => card.id.startsWith("fact.")) ? `It only works if the app knows: ${factFor(r)}.` : "",
    r.head?.hard.length ? `## What makes it hard\n${r.head.hard.map((h) => `- ${capital(h)}`).join("\n")}` : "",
    r.twists?.length ? `## What makes it hard\n${r.twists.map(({ w }) => `- ${capital(w.name)}`).join("\n")}` : "",
    r.said.length ? `## The rule you gave\n${r.said.map((t) => `- ${capital(t)}`).join("\n")}` : "",
    `## Decided\n${done.map(line).join("\n") || "- Nothing yet."}`,
    open.length ? `## Not decided yet\n${open.map(({ card }) => `- ${words(card.ask, card, r)}`).join("\n")}` : "",
    `## To build\n${build.map((p) => `- ${p.name}`).join("\n")}`,
    project.have.size
      ? `## Already there\n${[...project.have]
          .filter((id) => PARTS[id])
          .map((id) => `- ${PARTS[id][0]}`)
          .join("\n")}`
      : "",
  ]
    .filter(Boolean)
    .join("\n\n");
}

// One decision, made once: what happens when something is reported is the same in every feature.
const REPORT = { "chat.bad": [null, "report"], "review.bad": ["report", "check"], "share.bad": ["report", "check"], "sell.fake": ["report", "check"] };
function carryOver() {
  for (const { card } of resolve().list) {
    const same = project.same.report;
    const at = REPORT[card.id]?.indexOf(same?.choice);
    if (same && at >= 0 && !state.answers[card.id]) state.answers[card.id] = { choice: at, from: same.from };
  }
}

function pick(id, answer) {
  state.answers[id] = answer;
  state.open = id === "worth.without" ? "" : null;
}

function check(text, app = $("app").value) {
  text = text.trim();
  if (!text) return $("idea").focus();
  const same = app.trim() === project.app;
  project.app = app.trim();
  state?.stop?.abort();
  state = fresh(text, project.app);
  $("idea").value = text;
  $("app").value = app;
  $("idea").blur();
  $("app").blur();
  // An app that exists already has the basics.
  const has = understand(text, project.app).has;
  if (!same) project.have = new Set();
  for (const id of has) project.have.add(id);
  if (live.by === null && LIB) askOwn(state);
  else {
    askLive(state);
    render();
  }
}
function finish(kept) {
  const size = lastParts.length;
  project.ideas.push({ text: state.text, kept, size });
  if (kept) {
    for (const p of lastParts) if (p.base) project.have.add(p.id);
    for (const id in REPORT) {
      const a = state.answers[id];
      if (a?.choice != null && REPORT[id][a.choice]) project.same.report = { choice: REPORT[id][a.choice], from: capital(state.text) };
    }
  }
  toast(kept ? "Kept. The next idea starts from what this one already built." : `Dropped. That's ${size} things you don't have to build.`);
  state = null;
  $("idea").value = "";
  $("idea").style.height = "";
  render();
  scrollTo({ top: 0 });
  $("idea").focus();
}

function toast(text) {
  $("toast").textContent = text;
  $("toast").classList.add("show");
  clearTimeout(toast.t);
  toast.t = setTimeout(() => $("toast").classList.remove("show"), 3600);
}

function redraw(change) {
  const from = document.activeElement;
  const key = from?.dataset?.key;
  const typed = from?.closest?.("form.own") ? { text: from.value, at: from.selectionStart } : null; // not saved yet
  change();
  render();
  const next = state && state.open && document.querySelector(`[data-key="card-${CSS.escape(state.open)}"]`);
  const back = key && document.querySelector(`[data-key="${CSS.escape(key)}"]`);
  if (back && typed) {
    back.value = typed.text;
    back.setSelectionRange(typed.at, typed.at);
  }
  const target = back || next;
  if (target && target.focus) target.focus({ preventScroll: true });
}

document.addEventListener("click", (event) => {
  const at = event.target.closest("button, [data-part]");
  if (!at) return;
  const d = at.dataset;
  if (d.try != null) check(...TRY[d.try]);
  else if (d.live != null) check(state.text);
  else if (d.entry != null)
    redraw(() => {
      state.entry = d.entry || null;
      if (d.ok != null) state.ok = true;
      state.other = false;
      state.open = null;
    });
  else if (d.which != null)
    redraw(() => {
      const pick = state.now.which.picks[d.which];
      state.which = { label: pick?.[0] || "", what: pick?.[2] || "" };
      if (state.ai?.on) {
        state.which.label ||= "something else";
        askLive(state);
        return;
      }
      if (pick?.[1]) {
        state.fix.app = pick[1];
        for (const id of APPS[pick[1]].has) project.have.add(id);
      }
      state.open = null;
    });
  else if (d.notwist)
    redraw(() => {
      state.noTwist.add(d.notwist);
      state.addTwist.delete(d.notwist);
      state.open = null;
    });
  else if (d.ok != null)
    redraw(() => {
      state.ok = true;
      state.open = null;
    });
  else if (d.other != null)
    redraw(() => {
      state.other = !state.other;
    });
  else if (d.card)
    redraw(() => {
      state.open = state.open === d.card ? "" : d.card;
    });
  else if (d.pick != null)
    redraw(() => {
      state.later = document.querySelector(".later")?.open;
      pick(d.for, { choice: Number(d.pick) });
    });
  else if (d.unsure)
    redraw(() => {
      state.later = document.querySelector(".later")?.open;
      pick(d.unsure, { unsure: true });
    });
  else if (d.off)
    redraw(() => {
      state.off.add(d.off);
      state.on.delete(d.off);
      state.open = null;
    });
  else if (d.smallest != null)
    redraw(() => {
      const { answers } = smallest();
      const worth = state.answers["worth.without"];
      state.answers = { ...answers };
      if (worth) state.answers["worth.without"] = worth;
      state.open = "";
    });
  else if (d.keep != null) finish(true);
  else if (d.drop != null) finish(false);
  else if (d.show != null)
    redraw(() => {
      state.showText = !state.showText;
    });
  else if (d.copy != null) {
    const text = handover(resolve(), lastParts);
    (navigator.clipboard?.writeText(text) || Promise.reject()).then(
      () => toast("Copied."),
      () => {
        redraw(() => {
          state.showText = true;
        });
        toast("Couldn't copy, so here's the text.");
      },
    );
  }
});
document.addEventListener("submit", (event) => {
  event.preventDefault();
  if (event.target.id === "form") return check($("idea").value);
  const id = event.target.dataset.own;
  const value = event.target.querySelector("input").value.trim();
  if (id && value) redraw(() => pick(id, { own: value }));
});
document.addEventListener("change", (event) => {
  const { id, dataset, checked, value } = event.target;
  if (dataset.haveIt)
    redraw(() => {
      checked ? project.have.add(dataset.haveIt) : project.have.delete(dataset.haveIt);
    });
  else if (id === "twist" && value)
    redraw(() => {
      state.addTwist.add(value);
      state.noTwist.delete(value);
      state.open = null;
    });
  else if (id === "team")
    redraw(() => {
      project.team = Number(value);
    });
  else if (id === "add" && value)
    redraw(() => {
      if (state.entry === "none") state.entry = null;
      state.on.add(value);
      state.off.delete(value);
      state.open = null;
    });
  else if (dataset.fix)
    redraw(() => {
      if (dataset.fix === "app") {
        state.fix.app = value;
        for (const has of APPS[value]?.has || []) project.have.add(has);
      } else state.fix[dataset.fix] = value;
      if (dataset.fix === "kind" && !understand(state.text, state.app).thing) state.fix.word = KINDS[value].ask.toLowerCase().replace(/^an? /, "");
      state.answers = {};
      state.open = null;
      state.entry = null;
    });
  else if (id === "fact")
    redraw(() => {
      state.fact = value.trim() || null;
    });
});
document.addEventListener("keydown", (event) => {
  if (event.target.id === "fact" && event.key === "Enter") {
    event.preventDefault();
    event.target.blur();
  }
});
$("idea").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    check($("idea").value);
  }
});

// The same control and the same saved choice as on the other pages. Without a choice, the page follows the system.
const root = document.documentElement;
const themeToggle = $("themeToggle");
const systemDark = matchMedia("(prefers-color-scheme: dark)");
const isDark = () => (root.dataset.theme ? root.dataset.theme === "dark" : systemDark.matches);
function nameToggle() {
  const action = `Switch to ${isDark() ? "light" : "dark"} theme`;
  themeToggle.setAttribute("aria-label", action);
  themeToggle.title = action;
}
themeToggle.addEventListener("click", () => {
  root.dataset.theme = isDark() ? "light" : "dark";
  try {
    localStorage.setItem("speclint-stone-theme", root.dataset.theme);
  } catch {
    // Storage is blocked, so the choice lasts until the page is closed.
  }
  nameToggle();
  render();
  paint();
});
nameToggle();

// Until the server has answered, the page itself says that an idea may be sent.
function showWho() {
  $("who").style.minHeight = `${$("who").getBoundingClientRect().height}px`; // the new line can be shorter, and what is below stays where it is
  $("who").textContent = live.by ? `${live.by} reads your idea to write the questions, so leave out anything private.` : "Your idea stays in this browser.";
}
awake.then(showWho);

$("try").innerHTML =
  "Or try one of these: " +
  TRY.map(
    ([,], i) => `<button class="link" type="button" data-try="${i}">${["cancelling an order", "undoing settings", "a two-person alarm"][i]}</button>`,
  ).join(", ");
render();

// An idea from the landing page. "Check it" was already pressed there.
try {
  const idea = sessionStorage.getItem("speclint-idea");
  sessionStorage.removeItem("speclint-idea");
  if (idea?.trim()) check(idea);
} catch {
  // Storage is blocked.
}
