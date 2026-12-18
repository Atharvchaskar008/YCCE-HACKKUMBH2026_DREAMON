/**
 * Shared SVG chart renderer. Lead-owned. Feature panels call drawChart() only.
 * Forms: line (change over time), bar (magnitude), grid (spatial magnitude).
 * No library. Light/dark via CSS custom properties.
 */
const NS = "http://www.w3.org/2000/svg";
const SERIES_VARS = ["--series-1", "--series-2"];

function el(name, attrs = {}, parent = null) {
  const node = document.createElementNS(NS, name);
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== null && v !== undefined) node.setAttribute(k, String(v));
  }
  if (parent) parent.appendChild(node);
  return node;
}

function seriesColor(i) {
  // Fixed order, never cycled. A third series is a design error, not a new hue.
  return `var(${SERIES_VARS[i] || "--text-secondary"})`;
}

function niceTicks(lo, hi, count = 5) {
  if (lo === hi) { const p = Math.abs(lo) || 1; lo -= p * 0.1; hi += p * 0.1; }
  const span = hi - lo;
  const raw = span / count;
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const norm = raw / mag;
  const step = (norm > 5 ? 10 : norm > 2 ? 5 : norm > 1 ? 2 : 1) * mag;
  const start = Math.ceil(lo / step) * step;
  const out = [];
  for (let v = start; v <= hi + step * 1e-9; v += step) out.push(Number(v.toFixed(10)));
  return out;
}

function fmt(v) {
  if (v === null || v === undefined) return "unknown";
  if (typeof v !== "number") return String(v);
  if (Number.isInteger(v)) return String(v);
  return Math.abs(v) >= 100 ? v.toFixed(0) : Math.abs(v) >= 1 ? v.toFixed(2) : v.toFixed(3);
}

/* ---------------------------------------------------------------- tooltip */
let TIP;
function tip() {
  if (!TIP) {
    TIP = document.createElement("div");
    TIP.className = "chart-tip";
    TIP.style.display = "none";
    document.body.appendChild(TIP);
  }
  return TIP;
}
function showTip(evt, html) {
  const t = tip();
  t.innerHTML = html;
  t.style.display = "block";
  const pad = 14;
  let x = evt.clientX + pad, y = evt.clientY + pad;
  const r = t.getBoundingClientRect();
  if (x + r.width > window.innerWidth - 8) x = evt.clientX - r.width - pad;
  if (y + r.height > window.innerHeight - 8) y = evt.clientY - r.height - pad;
  t.style.left = `${x}px`;
  t.style.top = `${y}px`;
}
function hideTip() { if (TIP) TIP.style.display = "none"; }

/* ------------------------------------------------------------- hatch defs */
function hatchPattern(svg, id) {
  const defs = el("defs", {}, svg);
  const p = el("pattern", {
    id, width: 6, height: 6, patternUnits: "userSpaceOnUse",
    patternTransform: "rotate(45)",
  }, defs);
  el("rect", { width: 6, height: 6, fill: "var(--surface-2)" }, p);
  el("line", { x1: 0, y1: 0, x2: 0, y2: 6, stroke: "var(--border-strong)", "stroke-width": 1.5 }, p);
  return `url(#${id})`;
}

/* ------------------------------------------------------------------- line */
export function nearestPosition(sorted, x) {
  let lo = 0, hi = sorted.length - 1;
  while (lo < hi) {
    const mid = Math.floor((lo + hi) / 2);
    if (sorted[mid] < x) lo = mid + 1;
    else hi = mid;
  }
  return lo && x - sorted[lo - 1] <= sorted[lo] - x ? sorted[lo - 1] : sorted[lo];
}

function drawLine(host, chart) {
  const W = 760, H = 300;
  const M = { t: 14, r: 112, b: 40, l: 54 };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": chart.label || "line chart" });

  const pts = chart.series.flatMap((s) => s.points || []);
  if (!pts.length) { host.appendChild(svg); return; }
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs);
  let y0 = Math.min(0, Math.min(...ys)), y1 = Math.max(...ys);
  if (y1 === y0) y1 = y0 + 1;

  const px = (v) => M.l + ((v - x0) / (x1 - x0 || 1)) * (W - M.l - M.r);
  const py = (v) => H - M.b - ((v - y0) / (y1 - y0)) * (H - M.t - M.b);

  for (const t of niceTicks(y0, y1)) {
    if (t < y0 || t > y1) continue;
    el("line", { class: "ax-grid", x1: M.l, x2: W - M.r, y1: py(t), y2: py(t) }, svg);
    el("text", { class: "ax-text", x: M.l - 7, y: py(t) + 3.5, "text-anchor": "end" }, svg)
      .textContent = fmt(t);
  }
  el("line", { class: "ax-line", x1: M.l, x2: W - M.r, y1: H - M.b, y2: H - M.b }, svg);
  for (const t of niceTicks(x0, x1, 6)) {
    if (t < x0 || t > x1) continue;
    el("text", { class: "ax-text", x: px(t), y: H - M.b + 15, "text-anchor": "middle" }, svg)
      .textContent = fmt(t);
  }
  if (chart.x_label) {
    el("text", { class: "ax-title", x: (M.l + W - M.r) / 2, y: H - 6, "text-anchor": "middle" }, svg)
      .textContent = chart.x_label;
  }
  if (chart.y_label) {
    el("text", { class: "ax-title", x: 0, y: 0, "text-anchor": "middle",
      transform: `translate(13 ${(M.t + H - M.b) / 2}) rotate(-90)` }, svg)
      .textContent = chart.y_label;
  }

  chart.series.forEach((s, i) => {
    const color = seriesColor(i);
    const d = (s.points || []).map((p, j) => `${j ? "L" : "M"}${px(p[0]).toFixed(2)} ${py(p[1]).toFixed(2)}`).join(" ");
    // The line draws itself once, left to right, in the direction the data
    // runs. This is the only animation in the charts that carries meaning:
    // it reads the series as a path through time rather than a static shape.
    // The dash length is the path's own length, measured after insertion, so
    // the reveal is even regardless of how long the series is. Series after
    // the first start fractionally later, so they separate rather than race.
    if (s.points.length <= 100) {
      for (const [x, y] of s.points.slice(0, -1)) {
        el("circle", {cx: px(x), cy: py(y), r: 2.7, fill: color}, svg);
      }
    }
    const path = el("path", { d, fill: "none", stroke: color, "stroke-width": 2,
      "stroke-linejoin": "round", "stroke-linecap": "round",
      "data-draw": "", "data-series": String(i) }, svg);
    try {
      const len = path.getTotalLength();
      if (len && Number.isFinite(len)) {
        path.style.setProperty("--dash", len.toFixed(1));
        path.style.animationDelay = (i * 110) + "ms";
      }
    } catch {
      // getTotalLength can throw before layout in some engines; the path is
      // already drawn correctly, it simply will not animate. That is fine.
      path.removeAttribute("data-draw");
    }
    // Direct end-label: identity never rests on colour alone, and this is the
    // relief the light-mode contrast WARN requires.
    const last = s.points[s.points.length - 1];
    if (last) {
      el("circle", { cx: px(last[0]), cy: py(last[1]), r: 3.5, fill: color,
        stroke: "var(--surface-1)", "stroke-width": 2 }, svg);
      el("text", { class: "series-label", x: px(last[0]) + 9,
        y: py(last[1]) + 3.5 + (i === 1 ? 12 : 0), fill: color }, svg)
        .textContent = s.name;
    }
  });

  // crosshair + tooltip across all series at the nearest x
  const positions = [...new Set(xs)].sort((a, b) => a - b);
  const byPosition = chart.series.map(s => new Map(s.points));
  const cross = el("line", { class: "ax-line", y1: M.t, y2: H - M.b,
    stroke: "var(--text-secondary)", opacity: 0 }, svg);
  const hit = el("rect", { x: M.l, y: M.t, width: W - M.l - M.r, height: H - M.t - M.b,
    fill: "transparent", style: "cursor:crosshair" }, svg);
  hit.addEventListener("mousemove", (e) => {
    const box = svg.getBoundingClientRect();
    const vx = ((e.clientX - box.left) / box.width) * W;
    const xv = x0 + ((vx - M.l) / (W - M.l - M.r)) * (x1 - x0);
    const x = nearestPosition(positions, xv);
    cross.setAttribute("opacity", ".5");
    cross.setAttribute("x1", px(x));
    cross.setAttribute("x2", px(x));
    const rows = chart.series.map((s, i) => {
      const value = byPosition[i].get(x);
      return Number.isFinite(value) ? `<div><span style="color:${seriesColor(i)}">&#9632;</span> ${s.name}: <b>${fmt(value)}</b></div>` : "";
    }).join("");
    showTip(e, `<div class="muted tiny">${chart.x_label || "x"} ${fmt(x)}</div>${rows}`);
  });
  hit.addEventListener("mouseleave", () => { cross.setAttribute("opacity", 0); hideTip(); });

  host.appendChild(svg);
}

/* -------------------------------------------------------------------- bar */
function drawBar(host, chart) {
  const cats = chart.series[0].points.map((p) => p[0]);
  const W = 760, H = 60 + cats.length * 34;
  const M = { t: 10, r: 60, b: 34, l: 180 };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": chart.label || "bar chart" });

  const vals = chart.series.flatMap((s) => s.points.map((p) => p[1])).filter((v) => typeof v === "number");
  const max = Math.max(1, ...vals);
  const px = (v) => M.l + (v / max) * (W - M.l - M.r);
  const band = (H - M.t - M.b) / cats.length;
  const n = chart.series.length;
  const barH = Math.min(18, (band - 6) / n - (n > 1 ? 2 : 0)); // 2px surface gap

  for (const t of niceTicks(0, max, 5)) {
    el("line", { class: "ax-grid", x1: px(t), x2: px(t), y1: M.t, y2: H - M.b }, svg);
    el("text", { class: "ax-text", x: px(t), y: H - M.b + 15, "text-anchor": "middle" }, svg)
      .textContent = fmt(t);
  }
  el("line", { class: "ax-line", x1: M.l, x2: M.l, y1: M.t, y2: H - M.b }, svg);

  cats.forEach((c, r) => {
    const yc = M.t + band * r + band / 2;
    el("text", { class: "ax-text", x: M.l - 8, y: yc + 3.5, "text-anchor": "end" }, svg)
      .textContent = String(c);
    chart.series.forEach((s, i) => {
      const v = s.points[r] ? s.points[r][1] : null;
      const y = yc - (n * (barH + 2) - 2) / 2 + i * (barH + 2);
      if (typeof v !== "number") {
        el("text", { class: "ax-text is-unknown", x: M.l + 6, y: y + barH - 3 }, svg)
          .textContent = "unknown";
        return;
      }
      // Bars grow out of the baseline they are measured from, which is where
      // the reader's eye already is. Each is a step behind the one above it,
      // so a group reads top to bottom instead of arriving as a block.
      const rect = el("rect", { x: M.l, y, width: Math.max(0, px(v) - M.l), height: barH,
        rx: 4, fill: seriesColor(i), style: "cursor:pointer",
        "data-grow": "" }, svg);
      rect.style.animationDelay = (Math.min(r, 12) * 45 + i * 20) + "ms";
      rect.addEventListener("mousemove", (e) =>
        showTip(e, `<div class="muted tiny">${c}</div><div>${s.name}: <b>${fmt(v)}</b></div>`));
      rect.addEventListener("mouseleave", hideTip);
      el("text", { class: "series-label", x: px(v) + 6, y: y + barH - 3.5,
        fill: "var(--text-secondary)" }, svg).textContent = fmt(v);
    });
  });
  host.appendChild(svg);
}

/* ------------------------------------------------------------------- grid */
// Sequential single hue (blue, light -> dark). Never a rainbow.
export const SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1b64be", "#0e3d7e"];

function drawGrid(host, chart) {
  const s = chart.series[0];
  const rows = s.rows, cols = s.cols;
  const CELL = Math.max(10, Math.min(26, Math.floor(560 / Math.max(rows, cols))));
  const M = { t: 8, r: 8, b: 30, l: 30 };
  const W = M.l + cols * CELL + M.r, H = M.t + rows * CELL + M.b;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": chart.label || "grid map", style: `max-width:${W}px` });
  const hatch = hatchPattern(svg, `hatch-${chart.id}`);

  const nums = s.cells.map((c) => c[2]).filter((v) => typeof v === "number");
  // A fixed domain lets two maps of the same quantity share one legend, so a
  // before/after pair is read on the same scale. Without it each map rescales
  // to its own range and the comparison lies.
  const dom = Array.isArray(s.domain) && s.domain.length === 2 ? s.domain : null;
  const lo = dom ? dom[0] : (nums.length ? Math.min(...nums) : 0);
  const hi = dom ? dom[1] : (nums.length ? Math.max(...nums) : 1);
  const bucket = (v) => SEQ[Math.max(0, Math.min(SEQ.length - 1,
    Math.floor(((v - lo) / ((hi - lo) || 1)) * SEQ.length)))];

  let unknownCount = 0;
  for (const [r, c, v] of s.cells) {
    const x = M.l + c * CELL, y = M.t + r * CELL;
    const known = typeof v === "number";
    if (!known) unknownCount++;
    const cell = el("rect", {
      x: x + 1, y: y + 1, width: CELL - 2, height: CELL - 2, rx: 2,
      fill: known ? bucket(v) : hatch,
      stroke: known ? "none" : "var(--border-strong)",
      "stroke-width": known ? 0 : 0.75,
      style: "cursor:pointer",
    }, svg);
    cell.addEventListener("mousemove", (e) => showTip(e,
      `<div class="muted tiny">row ${r}, col ${c}</div><div>${s.value_label || "value"}: <b>${
        known ? fmt(v) : "unknown - not surveyed"}</b></div>`));
    cell.addEventListener("mouseleave", hideTip);
  }
  if (!chart.hide_scale_note) {
    el("text", { class: "ax-text", x: M.l, y: H - 16 }, svg)
      .textContent = `${s.value_label || "value"} ${fmt(lo)} (light) to ${fmt(hi)} (dark)`;
    if (unknownCount) {
      el("text", { class: "ax-text", x: M.l, y: H - 4 }, svg)
        .textContent = `hatched = unknown / not surveyed (${unknownCount} cells) - not a loss`;
    }
  }
  host.appendChild(svg);
}

/* ------------------------------------------------------------------ entry */
export function drawChart(host, chart) {
  const wrap = document.createElement("div");
  wrap.className = "chart-wrap";
  if (chart.label) {
    const h = document.createElement("div");
    h.className = "tiny muted";
    h.style.marginBottom = "4px";
    h.textContent = chart.label;
    wrap.appendChild(h);
  }
  try {
    if (chart.kind === "line") drawLine(wrap, chart);
    else if (chart.kind === "bar") drawBar(wrap, chart);
    else if (chart.kind === "grid") drawGrid(wrap, chart);
    else {
      const p = document.createElement("p");
      p.className = "empty";
      p.textContent = `unsupported chart kind: ${chart.kind}`;
      wrap.appendChild(p);
    }
  } catch (e) {
    const p = document.createElement("p");
    p.className = "empty";
    p.textContent = `chart ${chart.id} failed to render: ${e.message}`;
    wrap.appendChild(p);
  }
  host.appendChild(wrap);
  return wrap;
}

export { fmt, seriesColor };
