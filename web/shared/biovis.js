/**
 * biovis.js - quiet instrument graphics for the laboratory.
 *
 * These are drawn from the run's own figures, never decoration for its own sake.
 * The register to aim for is a bench instrument or a journal figure, not a game:
 * thin strokes, the page's own ink and surface tokens, no gradients, no glow,
 * no animation that competes with reading. Every one of them is inert SVG, so
 * it prints and it works with the network off.
 */

const NS = "http://www.w3.org/2000/svg";

function svg(tag, attrs) {
  const n = document.createElementNS(NS, tag);
  for (const k in attrs) n.setAttribute(k, attrs[k]);
  return n;
}

function frame(w, h, label) {
  const s = svg("svg", {
    viewBox: `0 0 ${w} ${h}`, width: "100%", role: "img",
    "aria-label": label, class: "biovis",
  });
  s.style.display = "block";
  return s;
}

/**
 * A DNA double helix. `mismatchFrac` (0..1) tints the rungs: a more divergent
 * pair of sequences shows more accent-coloured rungs, so the figure carries one
 * real quantity instead of being ornament.
 */
export function dnaHelix(mismatchFrac = 0, opts = {}) {
  const w = opts.width || 760, h = opts.height || 96;
  const turns = opts.turns || 4.5, rungs = opts.rungs || 46;
  const amp = h * 0.3, mid = h / 2;
  const s = frame(w, h, "Schematic DNA double helix");

  const strand = (phase) => {
    let d = "";
    for (let i = 0; i <= 240; i++) {
      const x = (i / 240) * w;
      const y = mid + amp * Math.sin((i / 240) * turns * 2 * Math.PI + phase);
      d += (i ? "L" : "M") + x.toFixed(1) + " " + y.toFixed(1) + " ";
    }
    return d;
  };

  const g = svg("g", {});
  // Rungs first so the backbones read on top of them.
  const frac = Math.max(0, Math.min(1, Number(mismatchFrac) || 0));
  for (let i = 0; i < rungs; i++) {
    const t = (i + 0.5) / rungs;
    const x = t * w;
    const a = mid + amp * Math.sin(t * turns * 2 * Math.PI);
    const b = mid + amp * Math.sin(t * turns * 2 * Math.PI + Math.PI);
    // Deterministic spacing of the highlighted rungs - no randomness.
    const flagged = frac > 0 && ((i * frac) % 1) < frac;
    g.appendChild(svg("line", {
      x1: x.toFixed(1), y1: a.toFixed(1), x2: x.toFixed(1), y2: b.toFixed(1),
      stroke: flagged ? "var(--accent)" : "var(--rung)",
      "stroke-width": flagged ? 2 : 1.25,
      "stroke-linecap": "round",
      opacity: Math.abs(a - b) < amp * 0.5 ? 0.35 : 0.9,
    }));
  }
  for (const ph of [0, Math.PI]) {
    g.appendChild(svg("path", {
      d: strand(ph), fill: "none", stroke: "var(--series-1)",
      "stroke-width": 2, "stroke-linecap": "round", opacity: 0.95,
    }));
  }
  s.appendChild(g);
  return s;
}

/**
 * Alignment ribbon: one thin column per window of the alignment, shaded by how
 * divergent that window is. This is the figure a bench scientist actually reads
 * - where along the gene the differences sit, not just how many there are.
 */
export function alignmentRibbon(windows, opts = {}) {
  const vals = (windows || []).map((v) => (typeof v === "number" ? v : 0));
  const w = opts.width || 760, h = opts.height || 52;
  const s = frame(w, h, "Divergence along the aligned gene");
  if (!vals.length) return s;

  const max = Math.max(...vals, 1e-9);
  const cw = w / vals.length;
  vals.forEach((v, i) => {
    const k = v / max;                       // 0..1
    s.appendChild(svg("rect", {
      x: (i * cw).toFixed(2), y: 8, width: Math.max(cw - 0.6, 0.6).toFixed(2), height: h - 24,
      fill: "var(--series-1)", opacity: (0.12 + 0.82 * k).toFixed(3),
    }));
  });
  s.appendChild(svg("line", {
    x1: 0, y1: h - 14, x2: w, y2: h - 14,
    stroke: "var(--border)", "stroke-width": 1,
  }));
  return s;
}

/**
 * PAM / guide track: where along the locus the candidate cut sites fall, and
 * which of them were rejected. Position is the whole point, so it is drawn to
 * scale against the locus length.
 */
export function guideTrack(sites, locusLen, opts = {}) {
  const w = opts.width || 760, h = opts.height || 56;
  const s = frame(w, h, "Candidate cut sites along the locus");
  const L = Math.max(1, Number(locusLen) || 1);
  s.appendChild(svg("rect", {
    x: 0, y: h / 2 - 3, width: w, height: 6, rx: 3,
    fill: "var(--rung)", opacity: 0.5,
  }));
  (sites || []).forEach((st) => {
    const x = (Math.max(0, Math.min(L, Number(st.pos) || 0)) / L) * w;
    const bad = String(st.risk || "").toUpperCase() === "HIGH";
    s.appendChild(svg("line", {
      x1: x.toFixed(1), y1: 10, x2: x.toFixed(1), y2: h - 10,
      stroke: bad ? "var(--critical)" : "var(--series-1)",
      "stroke-width": bad ? 2.5 : 1.75, "stroke-linecap": "round",
    }));
  });
  return s;
}

/** Wrap any figure with a caption that says what it is and where it came from. */
export function plate(title, node, caption) {
  const box = document.createElement("figure");
  box.className = "bioplate";
  const h = document.createElement("figcaption");
  h.className = "bioplate-title";
  h.textContent = title;
  box.appendChild(h);
  box.appendChild(node);
  if (caption) {
    const c = document.createElement("p");
    c.className = "bioplate-cap";
    c.textContent = caption;
    box.appendChild(c);
  }
  return box;
}
