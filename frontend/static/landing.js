// The landing page. Everything there is to read is in landing.html, and SpecLint's results in it are written by
// scripts/build_landing.py. This adds the choices, the graph, the stones and the block.
(() => {
  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => [...document.querySelectorAll(selector)];
  const root = document.documentElement;
  const canvas = $("#block");
  const pin = canvas.parentElement;
  const how = $("#how");
  const hint = $("#hint");
  const rows = $$("#rows button");
  const spec = $$("#spec span");
  const choices = $$("[name=choice]");
  const studies = $$("[name=study]");
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const phone = matchMedia("(max-width: 860px)");
  const between = (low, value, high) => Math.max(low, Math.min(high, value));
  const token = (name) => getComputedStyle(root).getPropertyValue(name).trim();
  const channels = (hex) => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
  const linear = (hex) => channels(hex).map((value) => (value / 255) ** 2.2);

  // The same "random" numbers on every visit.
  function seeded(seed) {
    return () => {
      seed = (seed + 0x6d2b79f5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // Runs `draw` once the element is close to the screen, and again whenever `again` is called after that.
  function whenNear(element, draw) {
    let near = false;
    new IntersectionObserver((entries, watch) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      watch.disconnect();
      near = true;
      new ResizeObserver(draw).observe(element); // also draws the first time
    }, { rootMargin: "400px" }).observe(element);
    return () => near && draw();
  }

  // A server that sleeps needs up to a minute, so it is woken while the visitor reads. Nothing they typed goes along.
  const api = (window.SPECLINT_CONFIG?.apiBaseUrl || "").replace(/\/$/, "");
  fetch(`${api}/api/health`).catch(() => {});

  // The box

  const idea = $("#idea");
  const message = $("#ideaMessage");

  $("#ideaForm").addEventListener("submit", (event) => {
    event.preventDefault();
    if (!idea.value.trim()) {
      message.textContent = "Write a sentence or two first.";
      idea.focus();
      return;
    }
    const tool = idea.value.trim().length > 600 ? "/app" : "/idea"; // more than an idea is a written spec
    try {
      sessionStorage.setItem("speclint-idea", idea.value); // the tool takes it out again
    } catch {
      const link = Object.assign(document.createElement("a"), { href: tool, textContent: "open the tool" });
      message.replaceChildren("Your browser blocks storage, so this page can't pass your idea on. Copy it, then ", link, " and paste it there.");
      return;
    }
    location.assign(tool);
  });
  idea.addEventListener("input", () => message.replaceChildren());

  for (const link of $$("[data-go]")) {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      scrollTo({ top: 0 });
      idea.focus({ preventScroll: true });
    });
  }

  // The seven questions, and what to do with the feature

  // A browser can put back an earlier choice when the visitor returns.
  let choice = choices.find((input) => input.checked)?.value || "keep";
  let chosen = rows.findIndex((row) => row.getAttribute("aria-pressed") === "true");

  function showChoice() {
    rows.forEach((row, i) => row.setAttribute("aria-pressed", String(i === chosen)));
    spec.forEach((sentence, i) => sentence.classList.toggle("on", choice === "keep" && i === Number(rows[chosen].dataset.sentence)));
    for (const pane of $$("[data-pane]")) pane.inert = pane.dataset.pane !== choice;
  }

  function choose(i) {
    chosen = i;
    showChoice();
    faceChosen();
    aimLater();
  }

  for (const input of choices) {
    input.addEventListener("change", () => {
      choice = input.value;
      showChoice();
      aimLater();
    });
  }
  rows.forEach((row, i) => row.addEventListener("click", () => choose(i)));
  $("#rows").addEventListener("keydown", (event) => {
    const way = { ArrowLeft: 1, ArrowRight: -1 }[event.key];
    if (!way || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    turn += way * 0.35;
    aimLater();
  });
  $("#rows").addEventListener("focusin", aimLater); // the hint names the keys that work there
  $("#rows").addEventListener("focusout", aimLater);

  // The graph

  const chart = $("#chart");
  const steps = $$("#pair > div");
  const versions = [0, 1].map((k) => ({ name: ["Rushed", "Thought through"][k], look: ["bad", "good"][k], open: steps.map((step) => Number(step.children[k].dataset.open)) }));
  const top = Math.ceil(Math.max(...versions.flatMap(({ open }) => open)) / 2) * 2;
  let at = steps.length - 1;

  $("#steps").innerHTML = steps.map((_, i) => `<button type="button" aria-label="After sentence ${i + 1}"><span>${i + 1}</span></button>`).join("");
  const stepButtons = $$("#steps button");

  function place() {
    const width = chart.clientWidth || 900;
    const narrow = width < 620;
    const [left, right, inset, above] = [30, narrow ? 16 : 140, narrow ? 14 : 24, 22];
    const height = chart.clientHeight;
    const gap = (width - left - right - 2 * inset) / (steps.length - 1);
    const bottom = height - 26;
    return { width, height, narrow, left, right, above, bottom, gap, x: (i) => left + inset + i * gap, y: (value) => bottom - (value * (bottom - above)) / top };
  }

  function drawChart() {
    const { width, height, narrow, left, right, above, bottom, gap, x, y } = place();
    const last = steps.length - 1;
    const line = ({ open }) => open.map((value, i) => `${x(i)},${y(value)}`);
    const grid = Array.from({ length: top / 2 + 1 }, (_, i) => i * 2)
      .map((value) => `<line x1="${left}" x2="${width - right + (narrow ? 0 : 8)}" y1="${y(value)}" y2="${y(value)}"/><text x="${left - 12}" y="${y(value) + 5}" text-anchor="end">${value}</text>`);
    const [bad, good] = versions;
    const names = narrow
      ? [[bad, x(2), y(bad.open[2]) - 14], [good, x(3), y(good.open[3]) - 14]]
      : [[bad, x(last) + 22, y(bad.open[last]) + 5], [good, x(last) + 22, y(good.open[last]) + 1]];
    chart.setAttribute("viewBox", `0 0 ${width} ${height}`);
    chart.innerHTML = [
      ...grid,
      `<polygon points="${[...line(bad), ...line(good).reverse()].join(" ")}"/>`,
      `<line class="at" x1="${x(at)}" x2="${x(at)}" y1="${above - 8}" y2="${bottom}"/>`,
      ...versions.map((version) => `<polyline class="${version.look}" points="${line(version).join(" ")}"/>`),
      ...versions.flatMap(({ open, look }) => open.map((value, i) => `<circle class="${look}" cx="${x(i)}" cy="${y(value)}" r="${i === at ? 7 : 4.5}"/>`)),
      ...names.map(([{ name }, textX, textY]) => `<text class="name" x="${textX}" y="${textY}">${name}</text>`),
    ].join("");
    $("#steps").style.paddingLeft = `${x(0) - gap / 2}px`;
    for (const button of stepButtons) button.style.width = `${gap}px`;
  }

  function showStep(i) {
    if (i === at) return;
    at = i;
    steps.forEach((step, n) => step.toggleAttribute("data-on", n === at));
    markStep();
    drawChart();
  }

  function markStep() {
    stepButtons.forEach((button, i) => button.setAttribute("aria-pressed", String(i === at)));
  }

  stepButtons.forEach((button, i) => button.addEventListener("click", () => showStep(i)));
  for (const name of ["pointermove", "pointerdown"]) {
    chart.addEventListener(name, (event) => {
      const { gap, x } = place();
      showStep(between(0, Math.round((event.clientX - chart.getBoundingClientRect().left - x(0)) / gap), steps.length - 1));
    });
  }
  markStep();
  new ResizeObserver(drawChart).observe(chart);

  // A hundred stones, sorted two ways. Each one is dropped and rests on the stones before it.

  const pile = $("#pile");
  const SORTED = [
    { piles: [33, 34, 33], tones: [1, 2, 3], labels: ["Made it worse", "No real change", "Helped"], spoken: "A hundred stones in three piles of about the same size: made it worse, no real change, and helped." },
    { piles: [65, 35], tones: [2, 3], labels: ["No new code", "New code after the event"], spoken: "A hundred stones in two piles. 65 of 100: no new code. 35 of 100: new code after the event." },
  ];
  const HIGH = 6.6 / 16; // of its width
  let study = Number(studies.find((input) => input.checked)?.value || 0);
  let studyBefore = study;
  let sorted = 1; // how far the stones are from one sorting to the other
  let stones = null;

  function makeStones() {
    const random = seeded(8);
    const made = Array.from({ length: 100 }, () => {
      const rx = 2.9 + random() * 2.3;
      return { rx, ry: rx * (0.62 + random() * 0.16), tilt: (random() - 0.5) * 0.34, own: random(), edge: Array.from({ length: 9 }, () => 0.93 + random() * 0.13), at: [] };
    });
    SORTED.forEach(({ piles, tones }, way) => {
      const chance = seeded(31 + way);
      const room = 160 / piles.length;
      let used = 0;
      piles.forEach((count, group) => {
        const middle = (group + 0.5) * room;
        const half = room * 0.45 * Math.min(1, Math.sqrt(count / 34) * (piles.length === 2 ? 0.72 : 1));
        const resting = [];
        const mine = made.slice(used, used + count).sort((a, b) => b.rx - a.rx + (chance() - 0.5) * 3);
        used += count;
        for (const stone of mine) {
          let best = null;
          for (let n = 0; n < 220; n++) {
            const x = middle + (chance() - 0.5) * 2 * (half - stone.rx);
            let y = stone.ry;
            for (const below of resting) {
              const dx = Math.abs(x - below.x);
              const touching = (stone.rx + below.stone.rx) * 0.95;
              if (dx < touching) y = Math.max(y, below.y + (stone.ry + below.stone.ry) * 0.9 * Math.sqrt(1 - (dx * dx) / touching / touching));
            }
            const cost = y + Math.abs(x - middle) * 0.36;
            if (!best || cost < best.cost) best = { x, y, cost };
          }
          resting.push({ x: best.x, y: best.y, stone });
          stone.at[way] = { x: best.x, y: best.y, tone: tones[group] };
        }
      });
    });
    return made;
  }

  function drawPile() {
    stones ??= makeStones();
    const ctx = pile.getContext("2d");
    const density = Math.min(2, devicePixelRatio || 1);
    pile.width = pile.clientWidth * density;
    pile.height = pile.clientWidth * HIGH * density;
    const unit = pile.width / 160;
    const tones = [0, 1, 2, 3].map((n) => n && channels(token(`--stone-${n}`)));
    const placed = stones.map((stone) => {
      const [a, b] = [stone.at[studyBefore], stone.at[study]];
      const t = between(0, sorted * 1.5 - stone.own * 0.5, 1);
      const e = t * t * (3 - 2 * t);
      const lift = studyBefore === study ? 0 : Math.sin(e * Math.PI) * Math.min(14, Math.abs(b.x - a.x) * 0.3);
      return { stone, x: a.x + (b.x - a.x) * e, y: a.y + (b.y - a.y) * e + lift, tone: tones[a.tone].map((v, i) => Math.round(v + (tones[b.tone][i] - v) * e)) };
    });
    for (const { stone, x, y, tone } of placed.sort((a, b) => a.y - b.y)) {
      ctx.save();
      ctx.translate(x * unit, pile.height - (y + 0.6) * unit);
      ctx.rotate(stone.tilt);
      Object.assign(ctx, { shadowColor: "rgba(28, 19, 13, 0.42)", shadowBlur: 1.5 * unit, shadowOffsetX: 0.45 * unit, shadowOffsetY: 0.6 * unit });
      outline(ctx, stone, unit);
      ctx.fillStyle = `rgb(${tone})`;
      ctx.fill();
      ctx.shadowColor = "transparent";
      const light = ctx.createRadialGradient(-stone.rx * 0.4 * unit, -stone.ry * 0.7 * unit, 0, 0, 0, stone.rx * 1.25 * unit);
      light.addColorStop(0, "rgba(255, 248, 238, 0.28)");
      light.addColorStop(0.5, "rgba(120, 100, 82, 0)");
      light.addColorStop(1, "rgba(30, 20, 14, 0.4)");
      ctx.fillStyle = light;
      ctx.fill();
      ctx.fillStyle = stone.own > 0.5 ? `rgba(255, 248, 238, ${(stone.own - 0.5) * 0.18})` : `rgba(30, 20, 14, ${(0.5 - stone.own) * 0.22})`;
      ctx.fill();
      ctx.restore();
    }
  }

  function outline(ctx, { rx, ry, edge }, unit) {
    const points = edge.map((size, i) => {
      const angle = (i / edge.length) * 2 * Math.PI;
      return [Math.cos(angle) * rx * size * unit, Math.sin(angle) * ry * size * unit];
    });
    ctx.beginPath();
    for (let i = 0; i <= points.length; i++) {
      const [a, b] = [points[i % points.length], points[(i + 1) % points.length]];
      const middle = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
      if (i) ctx.quadraticCurveTo(...a, ...middle);
      else ctx.moveTo(...middle);
    }
    ctx.closePath();
  }

  function showStudy() {
    for (const part of $$("[data-study]")) part.hidden = Number(part.dataset.study) !== study;
    $("#lab").innerHTML = SORTED[study].labels.map((label) => `<span>${label}</span>`).join("");
    pile.setAttribute("aria-label", SORTED[study].spoken);
  }

  for (const input of studies) {
    input.addEventListener("change", () => {
      studyBefore = study;
      study = Number(input.value);
      showStudy();
      if (reducedMotion.matches) {
        studyBefore = study;
        drawPile();
        return;
      }
      const began = performance.now();
      const mine = study;
      const move = (now) => {
        if (mine !== study) return; // another choice came in between
        sorted = between(0, (now - began) / 950, 1);
        if (sorted === 1) studyBefore = study;
        drawPile();
        if (sorted < 1) requestAnimationFrame(move);
      };
      requestAnimationFrame(move);
    });
  }
  showStudy();
  const redrawPile = whenNear(pile, drawPile);

  // Quiet layers of earth behind the last section

  const strata = $("#strata");

  function drawStrata() {
    const [width, height, density] = [strata.clientWidth, strata.clientHeight, Math.min(1.5, devicePixelRatio || 1)];
    const ctx = strata.getContext("2d");
    strata.width = width * density;
    strata.height = height * density;
    ctx.scale(density, density);
    const random = seeded(5);
    const waves = Array.from({ length: 5 }, (_, i) => ({ often: ((0.6 + random()) * (i + 1)) / 900, from: random() * 6.28, high: 26 - i * 4 }));
    const layers = 30;
    for (let i = 0; i < layers; i++) {
      const z = i / (layers - 1);
      ctx.beginPath();
      for (let x = -10; x <= width + 10; x += 8) {
        let y = height * (0.04 + z * 1.02);
        for (const { often, from, high } of waves) y += Math.sin(x * often * (1 + z * 0.25) + from + z * 3.1) * high * (0.35 + 0.65 * Math.sin(z * 3.14));
        if (x < 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = `rgba(235, 222, 205, ${0.035 + 0.05 * Math.sin(z * 9 + 1) ** 2})`;
      ctx.lineWidth = 1 + 2.4 * Math.sin(z * 5.3) ** 2;
      ctx.stroke();
    }
  }
  const redrawStrata = whenNear(strata, drawStrata);

  // The block. Seeded cuts divide one solid into as many parts as there are questions.
  // Each part leaves through the side it already touches, so nothing ever passes through anything else.

  const SIZE = [1.5, 1.02, 1.02]; // half of each side
  const LEAVES_BY = [0.92, 0.74, 0.92];
  const PALETTE = ["#cbbfb0", "#a99885", "#d8d0c5", "#8d7a67", "#b9afa3", "#9c9187", "#c0ad97"];
  const pieces = cut(rows.length);

  function cut(count) {
    const random = seeded(11);
    let parts = [{ middle: [0, 0, 0], half: [...SIZE] }];
    while (parts.length < count) {
      const volume = ({ half }) => half[0] * half[1] * half[2];
      parts.sort((a, b) => volume(b) - volume(a));
      const whole = parts.shift();
      let axis = 0;
      for (let k = 1; k < 3; k++) if (whole.half[k] > whole.half[axis] * (0.86 + random() * 0.3)) axis = k;
      const share = 0.36 + random() * 0.28;
      for (const [part, side] of [[share, -1], [1 - share, 1]]) {
        const [middle, half] = [[...whole.middle], [...whole.half]];
        half[axis] *= part;
        middle[axis] += side * (whole.half[axis] - half[axis]);
        parts.push({ middle, half });
      }
    }
    const used = {};
    for (const part of parts) {
      let best = -9;
      for (let axis = 0; axis < 3; axis++) {
        for (const side of [1, -1]) {
          if (axis === 1 && side < 0) continue; // nothing goes down through the floor
          if (Math.abs(part.middle[axis] + side * part.half[axis] - side * SIZE[axis]) > 1e-6) continue;
          const way = `${axis}${side}`;
          const worth = [side > 0 ? 1 : 1.05, 1.25, side > 0 ? 1.15 : 0.35][axis] - (used[way] || 0) * 0.42 + Math.abs(part.middle[axis]) * 0.3;
          if (worth > best) {
            best = worth;
            part.leaves = [0, 0, 0].map((_, i) => (i === axis ? side : 0));
            part.way = way;
          }
        }
      }
      used[part.way] = (used[part.way] || 0) + 1;
    }
    parts = parts.sort((a, b) => b.middle[1] - a.middle[1] || b.middle[2] - a.middle[2]);
    return parts.map((part, i) => ({ ...part, tone: linear(PALETTE[i % PALETTE.length]), out: 0, outTo: 0, lit: 0, litTo: 0 }));
  }

  // What is on show now, and what it is moving to
  const REST = 0.62;
  const now = { size: 1, yaw: REST, zoom: 2.5, seam: 1 };
  const to = { ...now };
  let turn = 0; // by the visitor
  let openness = 0; // 0 is closed, 1 is apart

  const settled = (part, amount) => part.middle.map((value, axis) => value + part.leaves[axis] * amount * LEAVES_BY[axis]);

  // Where everything should be, from how far the visitor has scrolled and what they chose
  function aim() {
    const [from, until] = phone.matches ? [0.95, 0.62] : [0.86, 0.26];
    openness = between(0, (innerHeight * from - how.getBoundingClientRect().top) / (innerHeight * (from - until)), 1);
    if (steady()) openness = Math.round(openness);
    const showing = openness > 0.8;
    const other = openness > 0.5 && choice !== "keep" ? choice : "";
    pieces.forEach((piece, i) => {
      piece.outTo = other ? 0 : between(0, openness * 2.2 - i * 0.2, 1) * (i === chosen && showing ? 1.16 : 0.92);
      piece.litTo = !other && i === chosen && showing ? 1 : 0;
    });
    to.size = other === "drop" ? 0 : other === "shrink" ? 0.46 : 1;
    to.seam = other === "shrink" ? -1.2 : 1;
    to.zoom = other ? 2.5 : 2.5 + openness * 0.55;
    to.yaw = (other ? 0.8 : REST + openness * 0.33) + turn;

    const typing = rows.some((row) => row.matches(":focus-visible"));
    const help = other === "drop" ? "" : typing ? "Turn it with the left and right arrow keys" : showing && !other ? "Click a piece, or drag to turn it" : "Drag to turn it";
    if (hint.textContent !== help) hint.textContent = help;
    if (pin.dataset.choice !== other) pin.dataset.choice = other;
  }

  // The shader's camera, for finding the piece under the pointer
  const PITCH = 0.5;
  function camera(yaw) {
    const flat = Math.cos(PITCH);
    const back = [Math.sin(yaw) * flat, Math.sin(PITCH), Math.cos(yaw) * flat];
    const length = Math.hypot(back[2], back[0]);
    const right = [back[2] / length, 0, -back[0] / length];
    return { back, right, up: [back[1] * right[2] - back[2] * right[1], back[2] * right[0] - back[0] * right[2], back[0] * right[1] - back[1] * right[0]] };
  }

  function pieceAt({ back, right, up }, x, y, middles) {
    let hit = -1;
    let nearest = Infinity;
    pieces.forEach(({ half }, i) => {
      let [enter, leave] = [-Infinity, Infinity];
      for (let axis = 0; axis < 3; axis++) {
        const start = back[axis] * 8 + right[axis] * x + up[axis] * y - middles[i][axis];
        const [one, other] = [(half[axis] + start) / back[axis], (start - half[axis]) / back[axis]];
        enter = Math.max(enter, Math.min(one, other));
        leave = Math.min(leave, Math.max(one, other));
      }
      if (enter < leave && enter < nearest) [nearest, hit] = [enter, i];
    });
    return hit;
  }

  // Turns just far enough that the chosen piece isn't hidden behind the others.
  function faceChosen() {
    const middles = pieces.map((piece, i) => settled(piece, i === chosen ? 1.16 : 0.92));
    const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    const spots = [];
    for (let x = -2; x < 3; x++) for (let y = -2; y < 3; y++) for (let z = -2; z < 3; z++) {
      if (Math.max(Math.abs(x), Math.abs(y), Math.abs(z)) === 2) spots.push([x, y, z].map((step, axis) => middles[chosen][axis] + step * 0.45 * pieces[chosen].half[axis]));
    }
    let best = null;
    for (let way = -1.8; way <= 1.8; way += 0.09) {
      const corner = (((0.95 + way) % (Math.PI / 2)) + Math.PI / 2) % (Math.PI / 2);
      if (corner < 0.42 || corner > 1.15) continue; // never flat on
      const view = camera(0.95 + way);
      const seen = spots.filter((spot) => pieceAt(view, dot(spot, view.right), dot(spot, view.up), middles) === chosen).length;
      const worth = Math.min(seen, 60) - Math.abs(way) * 7 - Math.abs(way - turn) * 7;
      if (!best || worth > best.worth) best = { worth, way };
    }
    turn = best.way;
  }

  function pieceUnder(event) {
    if (openness < 0.8 || choice !== "keep") return -1;
    const box = canvas.getBoundingClientRect();
    const unit = (2 * now.zoom) / Math.min(box.width * 0.92, box.height);
    return pieceAt(camera(now.yaw), (event.clientX - box.left - box.width / 2) * unit, (box.top + box.height / 2 - event.clientY) * unit - 0.06, pieces.map((piece) => settled(piece, piece.out)));
  }

  let held = null;
  canvas.addEventListener("pointerdown", (event) => {
    if (event.button) return;
    held = { x: event.clientX, turn, moved: 0 };
    canvas.setPointerCapture(event.pointerId);
    canvas.classList.add("held");
  });
  canvas.addEventListener("pointermove", (event) => {
    if (!held) {
      canvas.classList.toggle("hit", pieceUnder(event) > -1);
      return;
    }
    const by = event.clientX - held.x;
    held.moved = Math.max(held.moved, Math.abs(by));
    if (held.moved <= 4) return;
    turn = held.turn - by * 0.008;
    aimLater();
  });
  const letGo = () => {
    held = null;
    canvas.classList.remove("held");
  };
  canvas.addEventListener("pointerup", (event) => {
    const i = held && held.moved <= 4 ? pieceUnder(event) : -1;
    letGo();
    if (i > -1) choose(i);
  });
  // A finger that moves up or down scrolls the page, and the browser takes the pointer away.
  canvas.addEventListener("pointercancel", letGo);

  // Drawing it

  const VERTEX = "attribute vec2 p; void main() { gl_Position = vec4(p, 0., 1.); }";
  const FRAGMENT = `
precision highp float;
#define N ${pieces.length}
uniform vec2 R;            // size in pixels
uniform vec3 C[N], H[N];   // middle and half size of each piece
uniform vec3 M[N];         // its tone
uniform float K[N];        // how much it is lit up
uniform vec3 BC, BH;       // a box around all of them
uniform vec3 TN;           // the tone of a lit piece
uniform float Y, Z, SM, AA, DK, SH; // turn, zoom, seam, smoothing, dark theme, shadow

float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float box(vec3 p, vec3 b, float r) { vec3 q = abs(p) - b + r; return length(max(q, 0.)) + min(max(q.x, max(q.y, q.z)), 0.) - r; }
float piece(vec3 p, vec3 c, vec3 h) { return box(p - c, h - SM * .008, .085 * min(1., h.x * 4.)); }
float map(vec3 p) {
  float d = 9.;
  for (int i = 0; i < N; i++) if (H[i].x > .004) d = min(d, piece(p, C[i], H[i]));
  return d;
}

// Where a ray enters and leaves the box around everything. Most rays never do, and cost almost nothing.
vec2 span(vec3 o, vec3 d, float grow) {
  vec3 a = (BC - BH - grow - o) / d, b = (BC + BH + grow - o) / d, n = min(a, b), f = max(a, b);
  return vec2(max(n.x, max(n.y, n.z)), min(f.x, min(f.y, f.z)));
}
vec3 normal(vec3 p) {
  vec2 e = vec2(.0012, -.0012);
  return normalize(e.xyy * map(p + e.xyy) + e.yyx * map(p + e.yyx) + e.yxy * map(p + e.yxy) + e.xxx * map(p + e.xxx));
}
float shadow(vec3 o, vec3 l) {
  vec2 s = span(o, l, .56);
  if (s.x > s.y || s.y < 0.) return 1.;
  float r = 1., t = max(.03, s.x), end = min(4.2, s.y);
  for (int i = 0; i < 46; i++) {
    float h = map(o + l * t);
    r = min(r, .5 + .5 * h / (.13 * t));
    if (r < 0.) break;
    t += max(clamp(h * .7, .03, .13), (h - .13 * t) * .88); // a longer step where nothing can cast a shadow
    if (t > end) break;
  }
  r = clamp(r, 0., 1.);
  return r * r * (3. - 2. * r);
}
float open(vec3 p, vec3 n) {
  float o = 0., s = 1.;
  for (int i = 1; i < 6; i++) { float h = .075 * float(i); o += (h - map(p + n * h)) * s; s *= .72; }
  return clamp(1. - 1.5 * o, 0., 1.);
}
vec4 shot(vec2 f) {
  vec2 u = (f - .5 * R) / min(R.x * .92, R.y) * 2. * Z;
  float P = ${PITCH.toFixed(2)};
  vec3 w = normalize(vec3(sin(Y) * cos(P), sin(P), cos(Y) * cos(P))), r = normalize(cross(vec3(0., 1., 0.), w)), v = cross(w, r);
  vec3 o = w * 8. + r * u.x + v * (u.y - .06), d = -w + 1e-5, l = normalize(vec3(-.55, 1.05, .62));
  float g = hash(floor(f * .5));

  vec2 s = span(o, d, .02);
  if (s.x < s.y) {
    float t = max(3.5, s.x);
    bool hit = false;
    for (int i = 0; i < 90; i++) {
      float h = map(o + d * t);
      if (h < .0012) { hit = true; break; }
      t += h;
      if (t > s.y) break;
    }
    if (hit) {
      vec3 p = o + d * t, n = normal(p), b = vec3(.5);
      float m = 0., near = 9.;
      for (int i = 0; i < N; i++) if (H[i].x > .004) { float h = piece(p, C[i], H[i]); if (h < near) { near = h; b = M[i]; m = K[i]; } }
      float k = max(dot(n, l), 0.), lit = k > 0. ? shadow(p + n * .006, l) : 0., c = open(p, n), sky = .5 + .5 * n.y;
      b = mix(b * mix(1., .62, DK), TN, m);
      b *= .965 + .07 * hash(floor(p.xy * 170.) + floor(p.z * 170.));
      vec3 q = b * (vec3(1.02, .985, .93) * k * lit * 1.02 + vec3(.50, .52, .56) * sky * c * .62 + vec3(.42, .36, .31) * (1. - sky) * c * .55 + .05 * c);
      q += .035 * pow(1. - max(dot(n, w), 0.), 3.) * c;
      q = pow(q / (1. + q * .16), vec3(1. / 2.2));
      return vec4(q + (g - .5) * .012, 1.);
    }
  }

  // The floor: only the shadow on it shows
  vec3 p = o + d * ((-1.018 - o.y) / d.y);
  float far = length(p.xz);
  if (far > 4.6) return vec4(0.);
  vec3 away = max(abs(p - BC) - BH, 0.);
  float dim = 1. - shadow(p + vec3(0., .01, 0.), l), c = dot(away, away) < .16 ? 1. - open(p, vec3(0., 1., 0.)) : 0.;
  float a = clamp(dim * .62 + c * .85, 0., 1.) * SH * smoothstep(4.6, 1.2, far);
  return vec4(vec3(.105, .075, .055) * a, a);
}
void main() {
  if (AA < 1.5) { gl_FragColor = shot(gl_FragCoord.xy); return; }
  vec4 c = vec4(0.);
  for (int i = 0; i < 2; i++) for (int j = 0; j < 2; j++) c += shot(gl_FragCoord.xy + vec2(float(i), float(j)) * .5 - .25);
  gl_FragColor = c / 4.;
}`;

  const NAMES = ["R", "C", "H", "M", "K", "BC", "BH", "TN", "Y", "Z", "SM", "AA", "DK", "SH"];
  const SHARPEST = 0.9; // canvas pixels for each CSS pixel, while it moves
  const COARSEST = 0.35;
  const FRAME_MS = 9; // of the 16 in a frame, for the graphics card
  let gl = null;
  let uniforms = null; // where the shader keeps each value
  let look = null; // the theme's colours
  let sharpness = SHARPEST;
  let ceiling = SHARPEST;
  let least = COARSEST; // fewer pixels than this would not make it faster
  let shape = [canvas.clientWidth, canvas.clientHeight]; // in CSS pixels
  let costly = false; // too slow to animate, so it only shows how each change ends
  const steady = () => reducedMotion.matches || costly;

  function readLook() {
    const dark = getComputedStyle(root).colorScheme.includes("dark");
    look = { dark: dark ? 1 : 0, shade: Number(token("--shade")), tone: linear(token("--tone")).map((value) => value * (dark ? 0.8 : 1.15)) };
  }

  // Compiling can take a second. The browser does it on the side, and this looks in once a frame.
  function compile() {
    // Without a real graphics card this would be very slow, so the picture stays.
    gl = canvas.getContext("webgl", { alpha: true, premultipliedAlpha: true, antialias: false, failIfMajorPerformanceCaveat: true });
    if (!gl) return giveUp();
    const side = gl.getExtension("KHR_parallel_shader_compile");
    const program = gl.createProgram();
    for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
    }
    gl.bindAttribLocation(program, 0, "p");
    gl.linkProgram(program);
    const check = () => {
      if (gl.isContextLost()) return;
      if (side && !gl.getProgramParameter(program, side.COMPLETION_STATUS_KHR)) requestAnimationFrame(check);
      else if (gl.getProgramParameter(program, gl.LINK_STATUS)) begin(program);
      else giveUp();
    };
    requestAnimationFrame(check);
  }

  function giveUp() {
    uniforms = null;
    delete pin.dataset.live;
    pin.dataset.flat = "";
    aimLater();
  }

  function begin(program) {
    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    uniforms = Object.fromEntries(NAMES.map((name) => [name, gl.getUniformLocation(program, name)]));
    readLook();
    aim();
    measure();
    arrive();
    if (!steady()) now.yaw -= 0.5; // one turn into place
    draw(sharpness);
    pin.dataset.live = "";
    delete pin.dataset.flat;
    wake();
  }

  // Times two small drawings before anything moves, so that a slow device starts at a resolution it can keep up with.
  // The difference between them is the drawing itself, without the time it takes to ask for it.
  function measure() {
    const pixel = new Uint8Array(4);
    const time = (size, times = 1) => {
      const began = performance.now();
      for (let i = 0; i < times; i += 1) draw(0, [size, size]);
      gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel); // waits until it is drawn
      return performance.now() - began;
    };
    time(64); // the first one includes setting up
    const [small, large] = [64, 256].map((size) => Math.min(time(size), time(size)));
    // Some browsers round their clock to a millisecond. A fast device draws more often, so that the rounding doesn't count.
    const spent = large - small > 5 ? large - small : (time(256, 9) - time(256)) / 8;
    const each = Math.max(0.05, spent) / (256 ** 2 - 64 ** 2);
    const fits = Math.sqrt(FRAME_MS / (each * shape[0] * shape[1]));
    costly = fits < COARSEST / 2;
    sharpness = ceiling = between(COARSEST, fits, SHARPEST);
    least = between(COARSEST, fits / 2, SHARPEST);
  }

  function draw(scale, [width, height] = shape.map((side) => Math.max(2, Math.floor(side * scale))), smooth = false) {
    if (canvas.width !== width) canvas.width = width;
    if (canvas.height !== height) canvas.height = height;
    gl.viewport(0, 0, width, height);
    const middles = pieces.map((piece) => settled(piece, piece.out).map((value, axis) => value * now.size - (axis === 1 ? (1 - now.size) * 1.02 : 0)));
    const halves = pieces.map(({ half }) => half.map((value) => value * now.size));
    const edge = (side, pick) => [0, 1, 2].map((axis) => pick(...middles.map((middle, i) => middle[axis] + side * halves[i][axis])));
    const [low, high] = [edge(-1, Math.min), edge(1, Math.max)];
    gl.uniform2f(uniforms.R, width, height);
    gl.uniform3fv(uniforms.C, middles.flat());
    gl.uniform3fv(uniforms.H, halves.flat());
    gl.uniform3fv(uniforms.M, pieces.flatMap(({ tone }) => tone));
    gl.uniform1fv(uniforms.K, pieces.map(({ lit }) => lit));
    gl.uniform3fv(uniforms.BC, low.map((value, axis) => (value + high[axis]) / 2));
    gl.uniform3fv(uniforms.BH, low.map((value, axis) => (high[axis] - value) / 2));
    gl.uniform3fv(uniforms.TN, look.tone);
    gl.uniform1f(uniforms.Y, now.yaw);
    gl.uniform1f(uniforms.Z, now.zoom);
    gl.uniform1f(uniforms.SM, now.seam);
    gl.uniform1f(uniforms.AA, smooth ? 2 : 1);
    gl.uniform1f(uniforms.DK, look.dark);
    gl.uniform1f(uniforms.SH, look.shade);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  // At rest it gets one careful drawing.
  function drawStill() {
    const density = Math.min(devicePixelRatio || 1, 1.5);
    const fast = sharpness > 0.7;
    draw(fast ? density : Math.min(density, 1), undefined, fast && density < 1.3);
  }

  // Moving it, only while something changes and someone can see it

  let frame = 0;
  let last = 0;
  let late = 0;
  let onTime = 0;
  let changed = true; // something may have moved the goal
  let rested = false; // the careful drawing of this state is done
  let inView = true;

  function wake() {
    if (frame || !inView || document.hidden) return;
    last = 0;
    frame = requestAnimationFrame(tick);
  }

  function aimLater() {
    changed = true;
    wake();
  }

  function redraw() {
    rested = false;
    wake();
  }

  function tick(time) {
    frame = 0;
    if (changed) aim();
    changed = false;
    if (!uniforms || !inView) return;

    const gap = last ? time - last : 16;
    last = time;
    const share = steady() ? 1 : 1 - Math.exp(-Math.min(0.05, gap / 1000) * 5.2);
    let furthest = 0;
    const move = (thing, key, goal) => {
      furthest = Math.max(furthest, Math.abs(goal - thing[key]));
      thing[key] += (goal - thing[key]) * share;
    };
    for (const piece of pieces) {
      move(piece, "out", piece.outTo);
      move(piece, "lit", piece.litTo);
    }
    for (const key of Object.keys(to)) move(now, key, to[key]);

    if (furthest > 0.002) {
      rested = false;
      keepUp(gap);
      draw(sharpness);
      frame = requestAnimationFrame(tick);
    } else if (!rested) {
      arrive();
      rested = true;
      drawStill();
    }
  }

  function arrive() {
    Object.assign(now, to);
    for (const piece of pieces) [piece.out, piece.lit] = [piece.outTo, piece.litTo];
  }

  // Three late frames close together mean that this device needs fewer pixels. Half a second without one means that
  // it can try a few more, up to where it last fell behind.
  function keepUp(gap) {
    if (gap > 24) {
      late += 1;
      onTime = 0;
    } else {
      late = Math.max(0, late - 0.1);
      onTime += 1;
    }
    if (late >= 3) {
      late = 0;
      sharpness = Math.max(least, sharpness * 0.8);
      ceiling = sharpness;
    } else if (onTime >= 30) {
      onTime = 0;
      sharpness = Math.min(ceiling, sharpness * 1.25);
    }
  }

  addEventListener("scroll", aimLater, { passive: true });
  document.addEventListener("visibilitychange", wake);
  new IntersectionObserver((entries) => {
    inView = entries.at(-1).isIntersecting;
    if (inView) redraw();
    else {
      aim();
      arrive(); // nobody sees the rest of the movement
    }
  }).observe(pin);
  new ResizeObserver(() => {
    shape = [canvas.clientWidth, canvas.clientHeight];
    rested = false;
    aimLater();
  }).observe(canvas);
  reducedMotion.addEventListener("change", aimLater);

  canvas.addEventListener("webglcontextlost", (event) => {
    event.preventDefault();
    giveUp();
  });
  canvas.addEventListener("webglcontextrestored", compile);

  // Another theme: every drawing has its own colours.
  function newTheme() {
    if (uniforms) {
      readLook();
      redraw();
    }
    redrawPile();
    redrawStrata();
  }

  // The same control and the same saved choice as in the tool. Without a choice, the page follows the system.
  const themeToggle = $("#themeToggle");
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
    newTheme();
  });
  systemDark.addEventListener("change", () => {
    nameToggle();
    newTheme();
  });
  nameToggle();

  showChoice();
  aim();
  requestAnimationFrame(() => setTimeout(compile)); // the words come first
})();
