// The block. One solid, cut once for every thing to build. A piece sits apart while something about it is undecided.
const TONES = ["#cbbfb0", "#a99885", "#d8d0c5", "#8d7a67", "#b9afa3", "#9c9187", "#c0ad97", "#ddd6cc", "#97887a"];
const BASE = ["#6b5444", "#5c4a3d", "#7a6251", "#655a50", "#735c4b"];
const toneOf = {};
function tone(p) {
  if (!toneOf[p.id]) {
    const pool = p.base ? BASE : TONES;
    toneOf[p.id] = pool[Object.keys(toneOf).filter((id) => Boolean(PARTS[id][1]) === p.base).length % pool.length];
  }
  return toneOf[p.id];
}
const canvas = document.getElementById("block");
const pen = canvas.getContext("2d");
const pieces = new Map();
let lit = "";
let going = 0;

function seeded(seed) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function cut(count) {
  const random = seeded(11);
  const grow = Math.cbrt(Math.min(count, 18) / 7);
  const size = [1.4 * grow, 1.0 * grow, 1.12 * grow];
  const list = [{ mid: [0, size[1], 0], half: [...size] }];
  while (list.length < count) {
    const volume = ({ half }) => half[0] * half[1] * half[2];
    const whole = list.reduce((a, b) => (volume(b) > volume(a) * 1.001 ? b : a));
    let axis = 0;
    for (let k = 1; k < 3; k++) if (whole.half[k] > whole.half[axis] * (0.84 + random() * 0.3)) axis = k;
    const share = 0.38 + random() * 0.24;
    const next = { mid: [...whole.mid], half: [...whole.half] };
    next.half[axis] *= 1 - share;
    next.mid[axis] += whole.half[axis] - next.half[axis];
    whole.mid[axis] -= whole.half[axis] * (1 - share);
    whole.half[axis] *= share;
    list.push(next);
  }
  const used = {};
  for (const p of list) {
    let best = -9;
    for (const [axis, side, worth] of [
      [0, 1, 1.05],
      [2, 1, 1.05],
      [1, 1, 1.15],
      [0, -1, 0.75],
      [2, -1, 0.7],
    ]) {
      const edge = axis === 1 ? 2 * size[1] : side * size[axis];
      if (Math.abs(p.mid[axis] + side * p.half[axis] - edge) > 1e-6) continue;
      const w = worth - (used[axis + "" + side] || 0) * 0.3;
      if (w > best) {
        best = w;
        p.way = [0, 0, 0].map((_, i) => (i === axis ? side : 0));
        p.key = axis + "" + side;
      }
    }
    p.way ||= [0, 1, 0];
    used[p.key] = (used[p.key] || 0) + 1;
  }
  return list;
}

function draw(build) {
  const show = build.length ? build : ["a", "b", "c", "d", "e", "f", "g"].map((id, i) => ({ id: `start-${id}`, tone: TONES[i], loose: false }));
  const shape = cut(show.length);
  for (const [id, p] of pieces) if (!show.some((s) => s.id === id)) p.gone = true;
  show.forEach((s, i) => {
    const to = shape[i];
    const p = pieces.get(s.id) || { mid: [...to.mid], half: to.half.map((h) => h * 0.2), out: 1.3, see: 0 };
    Object.assign(p, { to, way: to.way, outTo: s.loose ? 0.42 : 0, tone: s.tone || tone(s), gone: false });
    pieces.set(s.id, p);
  });
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
    step(1);
    paint();
  } else {
    cancelAnimationFrame(going);
    let last = performance.now();
    const run = (time) => {
      const more = step(1 - Math.exp(-Math.min(time - last, 50) / 130));
      last = time;
      paint();
      going = more ? requestAnimationFrame(run) : 0;
    };
    going = requestAnimationFrame(run);
  }
}
function step(by) {
  let more = false;
  const near = (from, to) => {
    if (Math.abs(to - from) > 0.002) more = true;
    return Math.abs(to - from) > 0.002 ? from + (to - from) * by : to;
  };
  for (const [id, p] of pieces) {
    if (p.gone) {
      p.see = near(p.see, 0);
      p.out = near(p.out, 1.4);
      if (p.see < 0.03) pieces.delete(id);
      continue;
    }
    for (let k = 0; k < 3; k++) {
      p.mid[k] = near(p.mid[k], p.to.mid[k]);
      p.half[k] = near(p.half[k], p.to.half[k]);
    }
    p.out = near(p.out, p.outTo + (lit === id ? 0.16 : 0));
    p.see = near(p.see, 1);
  }
  return more;
}

const mix = (hex, by) => {
  const n = parseInt(hex.slice(1), 16);
  return `rgb(${[16, 8, 0].map((s) => Math.round(Math.max(0, Math.min(255, by > 0 ? ((n >> s) & 255) + (255 - ((n >> s) & 255)) * by : ((n >> s) & 255) * (1 + by))))).join(",")})`;
};
let speck = null;
function paint() {
  const box = canvas.getBoundingClientRect();
  if (!box.width) return;
  const scale = Math.min(2, devicePixelRatio || 1);
  if (canvas.width !== Math.round(box.width * scale) || canvas.height !== Math.round(box.height * scale)) {
    canvas.width = Math.round(box.width * scale);
    canvas.height = Math.round(box.height * scale);
  }
  pen.setTransform(scale, 0, 0, scale, 0, 0);
  pen.clearRect(0, 0, box.width, box.height);
  const dark = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim() === "#24201d";
  const unit = Math.min(box.width / 6.6, box.height / 5.2);
  const [cx, cy] = [box.width / 2 - 4, box.height * 0.72];
  const at = (x, y, z) => [cx + (x - z) * 0.866 * unit, cy + ((x + z) * 0.46 - y * 0.98) * unit];
  const list = [...pieces.values()].map((p) => {
    const m = p.mid.map((v, k) => v + p.way[k] * p.out);
    return { p, lo: m.map((v, k) => v - p.half[k] + 0.012), hi: m.map((v, k) => v + p.half[k] - 0.012) };
  });
  const path = (points) => {
    pen.beginPath();
    points.forEach(([x, y], i) => (i ? pen.lineTo(x, y) : pen.moveTo(x, y)));
    pen.closePath();
  };

  // Soft shadow on the floor, thrown to the right
  pen.save();
  pen.shadowColor = dark ? "rgba(0,0,0,0.5)" : "rgba(60,44,30,0.30)";
  pen.shadowBlur = 20 * scale;
  pen.shadowOffsetX = 3000 * scale;
  pen.fillStyle = "#000";
  for (const { p, lo, hi } of list) {
    pen.globalAlpha = p.see * Math.max(0.35, 1 - lo[1] * 0.22);
    const s = 0.3 + lo[1] * 0.25;
    path(
      [
        [lo[0] + s, 0, lo[2] - s * 0.2],
        [hi[0] + s, 0, lo[2] - s * 0.2],
        [hi[0] + s, 0, hi[2] - s * 0.2],
        [lo[0] + s, 0, hi[2] - s * 0.2],
      ].map((q) => {
        const [x, y] = at(...q);
        return [x - 3000, y];
      }),
    );
    pen.fill();
  }
  pen.restore();

  // Back to front: one box is behind another if some side of it ends before the other begins
  const order = [];
  const seen = new Set();
  const behind = (a, b) => a.hi[0] <= b.lo[0] + 1e-3 || a.hi[1] <= b.lo[1] + 1e-3 || a.hi[2] <= b.lo[2] + 1e-3;
  const visit = (b) => {
    if (seen.has(b)) return;
    seen.add(b);
    for (const a of list) if (a !== b && behind(a, b) && !behind(b, a)) visit(a);
    order.push(b);
  };
  list.forEach(visit);

  if (!speck) {
    speck = document.createElement("canvas");
    speck.width = speck.height = 96;
    const s = speck.getContext("2d");
    const d = s.createImageData(96, 96);
    const r = seeded(4);
    for (let i = 0; i < d.data.length; i += 4) {
      const v = r() > 0.5 ? 255 : 0;
      d.data.set([v, v, v, r() * 16], i);
    }
    s.putImageData(d, 0, 0);
  }
  pen.lineJoin = "round";
  for (const { p, lo, hi } of order) {
    pen.globalAlpha = p.see;
    const deep = dark ? -0.12 : 0;
    const faces = [
      [
        [
          [lo[0], lo[1], hi[2]],
          [hi[0], lo[1], hi[2]],
          [hi[0], hi[1], hi[2]],
          [lo[0], hi[1], hi[2]],
        ],
        -0.17 + deep,
        -0.24 + deep,
      ],
      [
        [
          [hi[0], lo[1], hi[2]],
          [hi[0], lo[1], lo[2]],
          [hi[0], hi[1], lo[2]],
          [hi[0], hi[1], hi[2]],
        ],
        -0.36 + deep,
        -0.43 + deep,
      ],
      [
        [
          [lo[0], hi[1], lo[2]],
          [hi[0], hi[1], lo[2]],
          [hi[0], hi[1], hi[2]],
          [lo[0], hi[1], hi[2]],
        ],
        0.13 + deep,
        0.03 + deep,
      ],
    ];
    for (const [corners, from, until] of faces) {
      const points = corners.map((q) => at(...q));
      const ys = points.map((q) => q[1]);
      const shade = pen.createLinearGradient(0, Math.min(...ys), 0, Math.max(...ys));
      shade.addColorStop(0, mix(p.tone, from));
      shade.addColorStop(1, mix(p.tone, until));
      path(points);
      pen.fillStyle = shade;
      pen.strokeStyle = shade;
      pen.lineWidth = 5;
      pen.save();
      pen.clip();
      pen.restore();
      const c = points.reduce((s, q) => [s[0] + q[0] / 4, s[1] + q[1] / 4], [0, 0]);
      path(
        points.map(([x, y]) => {
          const d = Math.hypot(x - c[0], y - c[1]) || 1;
          const k = Math.min(3.2 / d, 0.4);
          return [x + (c[0] - x) * k, y + (c[1] - y) * k];
        }),
      );
      pen.stroke();
      pen.fill();
      pen.save();
      pen.clip();
      pen.fillStyle = pen.createPattern(speck, "repeat");
      pen.globalAlpha = p.see * 0.7;
      pen.fill();
      pen.restore();
    }
  }
  pen.globalAlpha = 1;
}
// A phone can take the picture away while the page is in the background. It comes back empty.
canvas.addEventListener("contextrestored", () => {
  speck = null;
  paint();
});
addEventListener("resize", () => {
  paint();
  if (state) grow();
});
document.addEventListener("pointerover", (event) => {
  const id = event.target.closest?.("[data-part]")?.dataset.part || "";
  if (id !== lit) {
    lit = id;
    if (pieces.size) draw(lastParts);
  }
});
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => paint());
