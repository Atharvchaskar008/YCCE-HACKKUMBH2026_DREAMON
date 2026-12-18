/** Critical Habitat Detector. A live scenario stays separate from its saved run. */
import { el, field, selectField, numberField, button } from "../../web/shared/ui.js";
import { printButton } from "../../web/shared/reports.js";

const colours = {
  connected: "#44b886", ordinary: "#145943", critical: "#ffd252",
  removed: "#d94043", unsuitable: "#bbc3c8", unknown: "#e6ebef",
  underpass: "#1262cd", overpass: "#8136c8"
};
const splitColours = ["#008571", "#89cd64", "#317134", "#52bea2"];
const label = (r, c) => `Row ${r + 1} · Column ${c + 1}`;

export function renderForm(host) {
  const source = selectField(host, "source", "Habitat source", [
    ["bridge", "Synthetic · Single bridge"], ["alternatives", "Synthetic · Alternative routes"],
    ["continuous", "Synthetic · Continuous forest"], ["fragmented", "Synthetic · Fragmented forest"],
    ["unknown", "Synthetic · Survey gaps"], ["baseline", "DREAMON · Synthetic baseline"],
    ["stressed", "DREAMON · Synthetic warmed"], ["grid", "Custom · Paste HSI grid"]
  ], "bridge");
  const threshold = numberField(host, "suitable_threshold", "Suitability threshold", 0.5,
    { min: 0.01, max: 0.99, step: "any" });
  const input = el("textarea");
  input.rows = 3;
  input.placeholder = "[[1,0.6,null],[0,0.5,1]]";
  const custom = field("Grid JSON", input, "0–1 or null. Optional object with grid and WGS84 bounds.");
  custom.style.gridColumn = "1 / -1";
  host.append(custom);
  source.onchange = () => { custom.style.display = source.value === "grid" ? "" : "none"; };
  source.onchange();

  return () => {
    const t = threshold.valueAsNumber;
    if (!(t >= 0.01 && t <= 0.99)) throw new Error("Use a threshold between 0.01 and 0.99.");
    const data = { suitable_threshold: t };
    if (source.value === "grid") {
      let parsed;
      try { parsed = JSON.parse(input.value); }
      catch { throw new Error("Enter valid JSON. Use null for unsurveyed cells."); }
      const grid = Array.isArray(parsed) ? parsed : parsed?.grid;
      if (!Array.isArray(grid) || !grid[0]?.length || grid.length * grid[0].length > 40000 ||
          grid.some(line => !Array.isArray(line) || line.length !== grid[0].length ||
            line.some(x => x !== null && !(Number.isFinite(x) && x >= 0 && x <= 1)))) {
        throw new Error("Enter a rectangular grid of up to 40,000 values from 0 to 1 or null.");
      }
      data.grid = grid;
      if (parsed.bounds !== undefined) data.bounds = parsed.bounds;
    } else if (["baseline", "stressed"].includes(source.value)) data.habitat = source.value;
    else data.demo = source.value;
    return data;
  };
}

function decode(run) {
  const table = n => run.tables.find(t => t.id === "CH-T" + n);
  const [source, threshold, unknown] = table(4).rows[0];
  const bounds = table(6)?.rows[0];
  const { rows, cols, cells } = run.charts[0].series[0];
  const hsi = cells.map(cell => cell[2]);
  const regions = run.charts[1].series[0].cells.map(cell => cell[2]);
  const id = (r, c) => r * cols + c;
  const position = i => [Math.floor(i / cols), i % cols];
  const cuts = new Map(table(2).rows.map(row => [id(row[1] - 1, row[2] - 1), row]));
  const originalCuts = new Set(table(5).rows.map(([r, c]) => id(r - 1, c - 1)));
  const pieces = new Map(table(3).rows.map(row => [row[0], row]));
  const blocked = new Set();
  hsi.forEach((x, i) => { if (x >= threshold && !regions[i]) blocked.add(i); });
  const highway = new Set(), crossings = new Set(), overpasses = new Set();
  for (const [r, c, type] of table(7)?.rows ?? []) {
    const i = id(r-1, c-1);
    highway.add(i);
    if (type !== "blocked") crossings.add(i);
    if (type === "overpass") overpasses.add(i);
  }

  function describe(i, before = false) {
    const [r, c] = position(i);
    const x = hsi[i];
    const critical = (before ? originalCuts : cuts).has(i);
    const removed = !before && blocked.has(i);
    const crossing = !before && crossings.has(i) && (overpasses.has(i) ? "overpass" : "underpass");
    const kind = x === null ? "Unsurveyed" : x < threshold ? "Unsuitable" :
      crossing ? "Wildlife " + crossing : removed ? "Removed" : critical ? "Critical" : "Non-critical";
    const piece = !before && pieces.get(regions[i]);
    const region = piece ? ` · Region ${piece[0]} (${piece[1]} cells)` : "";
    let coordinates = "", centre = null;
    if (bounds) {
      const [w, s, e, n] = bounds;
      const lat = (n - (r + .5) * (n - s) / rows).toFixed(6);
      const lon = (w + (c + .5) * (e - w) / cols).toFixed(6);
      centre = lat + "," + lon;
      coordinates = ` · Lat ${lat}° · Lon ${lon}°`;
    }
    return { kind, piece, critical, removed, crossing, coordinates, centre,
      text: `${label(r, c)} · ${kind} · HSI ${x ?? "unknown"}${region}${coordinates}` };
  }
  return { source, threshold, unknown, bounds, rows, cols, id, position, cuts, originalCuts,
    pieces, blocked, highway, crossings, overpasses, hsi, regions, table, describe };
}

function mapLink(centre) {
  const link = el("a", "tiny", "Open in Google Maps ↗");
  link.href = "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(centre);
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.title = "Opens Google Maps online with this cell’s centre coordinates";
  return link;
}

// Rasterise only the visible window. Long narrow corridors stay scrollable.
function mapView(parent, before, model, state, select, edit, tip, showSite) {
  const { rows, cols, position, id, describe } = model;
  const figure = el("figure");
  const port = el("div", "ch-port");
  const plane = el("div");
  const canvas = el("canvas");
  const caption = el("figcaption", "", before ? "Original habitat" : "Current habitat");
  figure.append(caption, port);
  port.append(plane);
  plane.append(canvas);
  parent.append(figure);
  port.tabIndex = 0;
  port.setAttribute("role", "group");
  port.setAttribute("aria-label", caption.textContent + ". Arrow keys select a cell. Enter applies the tool on the current map.");
  if (!before && state.tool !== "inspect") canvas.style.touchAction = "none";
  const ctx = canvas.getContext("2d");
  let size, offset, stroke, last, frame;
  const animatedSite = before ? null : state.newCrossing;
  const start = performance.now();

  function draw() {
    if (!port.clientWidth) return;
    size = Math.max(10, Math.min(84, Math.floor(port.clientWidth / cols), Math.floor(380 / rows)));
    const width = Math.max(cols * size, port.clientWidth);
    const height = rows * size;
    offset = Math.floor((width - cols * size) / 2);
    plane.style.width = width + "px";
    plane.style.height = height + "px";
    const w = port.clientWidth, h = Math.min(height, port.clientHeight);
    const scale = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = w * scale;
    canvas.height = h * scale;
    canvas.style.width = w + "px";
    canvas.style.height = h + "px";
    ctx.scale(scale, scale);
    const x0 = offset - port.scrollLeft, y0 = -port.scrollTop;
    for (let r = Math.max(0, Math.floor(-y0 / size)); r < rows && r * size + y0 < h; r++) {
      for (let c = Math.max(0, Math.floor(-x0 / size)); c < cols && c * size + x0 < w; c++) {
        const i = id(r, c), x = x0 + c * size, y = y0 + r * size;
        const { piece, critical, removed, crossing } = describe(i, before);
        const split = piece && piece[4] > 1;
        const unknown = model.hsi[i] === null;
        const lost = removed || stroke?.has(i);
        const marked = critical && state.show;
        const fill = unknown ? colours.unknown : model.hsi[i] < model.threshold ? colours.unsuitable :
          lost ? colours.removed : marked ? colours.critical : split ? splitColours[(piece[0]-1) % 4] :
          state.show ? colours.ordinary : colours.connected;
        ctx.fillStyle = fill;
        ctx.beginPath();
        ctx.roundRect(x + 1, y + 1, size - 2, size - 2, Math.min(6, size / 10));
        ctx.fill();
        if (unknown) {
          ctx.save();
          ctx.clip();
          ctx.strokeStyle = "#778797";
          ctx.beginPath();
          for (let a = -size; a < size; a += 7) {
            ctx.moveTo(x + a, y + size);
            ctx.lineTo(x + a + size, y);
          }
          ctx.stroke();
          ctx.restore();
        }
        if (crossing) {
          // Keep a red road rim and distinguish structures by both colour and shape.
          ctx.save();
          ctx.translate(x + size/2, y + size/2);
          ctx.scale(size, size);
          if (i === animatedSite) {
            const t = Math.min(1, (performance.now() - start) / 650);
            if (t < 1) {
              const progress = 1 - (1-t)**3;
              ctx.strokeStyle = colours.critical;
              ctx.globalAlpha = 1 - t;
              ctx.lineWidth = .065;
              ctx.beginPath();
              ctx.arc(0, 0, .42 * progress, 0, 2*Math.PI);
              ctx.stroke();
              ctx.globalAlpha = progress;
              ctx.translate(0, -.25 * (1-progress));
              ctx.scale(progress, progress);
              cancelAnimationFrame(frame);
              frame = requestAnimationFrame(draw);
            }
          }
          ctx.fillStyle = colours[crossing];
          ctx.beginPath();
          ctx.roundRect(-.44, -.44, .88, .88, .08);
          ctx.fill();
          ctx.strokeStyle = "#fff";
          ctx.lineWidth = .055;
          ctx.beginPath();
          if (crossing === "overpass") {
            ctx.moveTo(-.34, -.15);
            ctx.lineTo(.34, -.15);
            ctx.moveTo(-.26, .20);
            ctx.lineTo(-.26, -.15);
            ctx.lineTo(.26, -.15);
            ctx.lineTo(.26, .20);
            ctx.moveTo(-.18, .20);
            ctx.arc(0, .20, .18, Math.PI, 2*Math.PI);
          } else {
            ctx.moveTo(-.27, .22);
            ctx.arc(0, .02, .27, Math.PI, 2*Math.PI);
            ctx.lineTo(.27, .22);
            for (const side of [-1, 1]) {
              ctx.moveTo(side * .07, .04);
              ctx.lineTo(side * .16, .22);
            }
          }
          ctx.stroke();
          ctx.restore();
        } else if (size >= 16) {
          ctx.fillStyle = marked && !lost ? "#503600" :
            [splitColours[1], splitColours[3]].includes(fill) ? "#103627" : "#fff";
          ctx.textAlign = "center";
          ctx.textBaseline = "middle";
          ctx.font = `bold ${Math.min(19, size * .35)}px system-ui`;
          const symbol = lost ? "×" : marked ? "◆" : split ? "R" + piece[0] : "";
          ctx.fillText(symbol, x + size/2, y + size/2, size - 5);
        }
        if (state.selected === i) {
          ctx.strokeStyle = "#081827";
          ctx.lineWidth = 2;
          ctx.strokeRect(x + 1, y + 1, size - 2, size - 2);
          ctx.strokeStyle = "#fff";
          ctx.strokeRect(x + 3, y + 3, size - 6, size - 6);
          ctx.lineWidth = 1;
        }
      }
    }
  }

  function reveal() {
    if (!size) return;
    const [r, c] = position(state.selected);
    const x = c * size + offset, y = r * size;
    if (x < port.scrollLeft || x + size > port.scrollLeft + port.clientWidth)
      port.scrollLeft = x - port.clientWidth / 2;
    if (y < port.scrollTop || y + size > port.scrollTop + port.clientHeight)
      port.scrollTop = y - port.clientHeight / 2;
    draw();
  }

  function hit(e) {
    const box = canvas.getBoundingClientRect();
    const c = Math.floor((e.clientX - box.left + port.scrollLeft - offset) / size);
    const r = Math.floor((e.clientY - box.top + port.scrollTop) / size);
    return r >= 0 && c >= 0 && r < rows && c < cols ? id(r, c) : null;
  }

  function paint(i) {
    const [r, c] = position(i);
    const [a, b] = position(last ?? i);
    const steps = Math.max(1, Math.abs(a-r), Math.abs(b-c));
    const radius = state.tool === "forest" ? 1 : 0;
    for (let k = 1; k <= steps; k++) {
      const y = Math.round(a + (r-a)*k/steps), x = Math.round(b + (c-b)*k/steps);
      for (let v = Math.max(0, y-radius); v <= Math.min(rows-1, y+radius); v++) {
        for (let u = Math.max(0, x-radius); u <= Math.min(cols-1, x+radius); u++) {
          if (model.regions[id(v,u)]) stroke.add(id(v,u));
        }
      }
    }
    last = i;
    draw();
  }
  canvas.onpointerdown = e => {
    const i = hit(e);
    if (i === null || e.button !== 0 || state.busy || !e.isPrimary) return;
    select(i);
    if (before || state.tool === "inspect") return;
    canvas.setPointerCapture(e.pointerId);
    stroke = new Set();
    paint(i);
  };
  canvas.onpointermove = e => {
    const i = hit(e);
    if (i === null || !e.isPrimary) return;
    tip.textContent = describe(i, before).text;
    if (stroke && last !== i) paint(i);
  };
  function finish() {
    const change = stroke;
    stroke = last = null;
    draw();
    if (change?.size) {
      const roads = state.tool === "road" ? new Set([...model.highway, ...change]) : model.highway;
      edit(new Set([...model.blocked, ...change]), roads);
    }
  }
  canvas.onpointerup = e => {
    if (!stroke || !e.isPrimary) return;
    if (hit(e) !== null) paint(hit(e));
    select(last);
    finish();
  };
  canvas.onpointercancel = () => { stroke = last = null; draw(); };
  canvas.onpointerleave = () => { tip.textContent = describe(state.selected).text; };
  function inspectSite(i) {
    if (before || state.busy || i === null || state.tool === "forest") return;
    if (!model.highway.has(i) && !(state.tool === "inspect" && model.cuts.has(i))) return;
    const [r, c] = position(i);
    const box = canvas.getBoundingClientRect();
    showSite(i, box.left + offset + (c + .5)*size - port.scrollLeft,
      box.top + (r + .5)*size - port.scrollTop, size);
  }
  canvas.onclick = e => inspectSite(hit(e));
  port.onkeydown = e => {
    const [r, c] = position(state.selected);
    const move = {ArrowRight:[r,c+1], ArrowLeft:[r,c-1], ArrowUp:[r-1,c], ArrowDown:[r+1,c]}[e.key];
    if (move) {
      e.preventDefault();
      if (move[0] >= 0 && move[0] < rows && move[1] >= 0 && move[1] < cols) select(id(...move));
    } else if (e.key === "Enter" && (state.tool === "inspect" || model.highway.has(state.selected))) {
      e.preventDefault();
      if (e.repeat) return;
      inspectSite(state.selected);
    } else if (e.key === "Enter" && !before && state.tool !== "inspect" && !state.busy) {
      stroke = new Set();
      paint(state.selected);
      finish();
    }
  };
  port.onscroll = draw;
  const observer = new ResizeObserver(() => { draw(); reveal(); });
  observer.observe(port);
  return { reveal, port, destroy() { observer.disconnect(); cancelAnimationFrame(frame); } };
}

export function renderResult(host, result, onUpdate) {
  const style = el("link");
  style.rel = "stylesheet";
  style.href = new URL("./panel.css", import.meta.url);
  const root = el("div", "ch-panel");
  host.append(style, root);
  let model = decode(result);
  let current = result;
  let maps = [];
  const state = { selected: model.cuts.keys().next().value ?? 0, tool: "inspect",
    show: true, compare: false, busy: false };
  const baseline = { grid: Array.from({length:model.rows}, (_, r) =>
    model.hsi.slice(r * model.cols, (r+1) * model.cols)), suitable_threshold:model.threshold };
  if (model.bounds) baseline.bounds = model.bounds;
  // Reproduce the exact fixture or seeded terrain when simulating a saved run.
  if (model.source.startsWith("Synthetic demo")) {
    delete baseline.grid;
    baseline.demo = model.source.split(" · ")[1];
  } else if (model.source.startsWith("Synthetic DREAMON")) {
    delete baseline.grid;
    baseline.habitat = model.source.split(" · ")[1];
  }

  function render(focusMap = false) {
    maps.forEach(m => m.destroy());
    maps = [];
    root.replaceChildren();
    const { source, rows, cols, threshold, unknown, table, describe, blocked, cuts, position,
      highway, crossings, overpasses } = model;
    const head = el("div", "row ch-head");
    const download = el("a", "tiny", "Export current JSON ↓");
    download.href = "/api/export/" + encodeURIComponent(current.run_id) + ".json";
    download.download = "";
    const passageCount = crossings.size ? ` · ${crossings.size} crossing${crossings.size === 1 ? "" : "s"}` : "";
    head.append(el("span", "ch-tag", source), el("span", "tiny muted",
      `${rows} × ${cols} · HSI ≥ ${threshold} · ${unknown} unknown · ${blocked.size - crossings.size} blocked${passageCount}`), download);
    const stats = el("div", "ch-stats");
    for (const [index, metric] of current.metrics.entries()) {
      const stat = el("div", "ch-stat", metric.label);
      const value = el("b", "", String(metric.value));
      const before = index < 4 ? table(1).rows[index][1] : null;
      const unit = metric.unit === "regions" && metric.value === 1 ? "region" : metric.unit;
      value.append(el("small", "", before !== null ? "from " + before :
        metric.value === "unknown" ? "" : unit));
      stat.append(value);
      stat.title = metric.cites.join(" · ");
      stats.append(stat);
    }
    const actions = el("div", "row");
    const toggle = (name, active, handler) => {
      const b = button(name, handler);
      b.setAttribute("aria-pressed", String(active));
      actions.append(b);
    };
    for (const [tool, name] of [["inspect","Inspect"], ["road","Simulate Highway"],
      ["forest","Simulate Deforestation"]]) {
      toggle(name, state.tool === tool, () => { state.tool = tool; render(true); });
    }
    toggle("Show Critical Locations", state.show, () => { state.show = !state.show; render(); });
    toggle("Compare Before and After", state.compare, () => { state.compare = !state.compare; render(); });
    const reset = button("Reset Simulation", () => {
      state.tool = "inspect";
      state.show = true;
      state.compare = false;
      edit(new Set());
    });
    actions.append(reset);
    const help = {
      inspect: "Select a cell to inspect its role. Use arrow keys to move across the map.",
      road: "Click cells or drag a one-cell road. Release to analyse the stroke. Enter blocks the focused cell.",
      forest: "Click or drag to clear a 3 × 3 area around each cell. Release to analyse. Enter clears at the cursor."
    };
    const status = el("div", "ch-help", help[state.tool]);
    status.setAttribute("role", "status");
    const body = el("div", "ch-body");
    const left = el("div");
    const container = el("div", "ch-maps");
    const tip = el("div", "ch-tip");
    const info = el("div", "ch-inspect");
    info.setAttribute("aria-live", "polite");
    const key = el("div", "row ch-key");
    const legend = {connected:"Suitable", ordinary:"Non-critical",
      critical:"Critical ◆", removed:"Removed ×", unsuitable:"Unsuitable", unknown:"Unsurveyed"};
    if (crossings.size > overpasses.size) legend.underpass = "Underpass";
    if (overpasses.size) legend.overpass = "Overpass";
    for (const [kind, name] of Object.entries(legend)) {
      const item = el("span", "", name);
      const swatch = el("i");
      swatch.style.background = kind === "unknown" ?
        "repeating-linear-gradient(135deg,#e6ebef 0 4px,#778797 4px 5px)" : colours[kind];
      item.prepend(swatch);
      key.append(item);
    }
    left.append(container, tip, key);
    body.append(left, info);
    head.append(printButton(current, "Wildlife crossings"));
    root.append(head);
    if (current.summary) root.append(el("p", "", current.summary));
    root.append(stats, actions, status, body);

    async function edit(next, roads = highway, passages = crossings, bridges = overpasses) {
      if (state.busy) return;
      state.busy = true;
      root.inert = true;
      status.textContent = "Recalculating connectivity…";
      try {
        const cells = [...next].sort((a,b) => a-b);
        const payload = { ...baseline,
          removed: cells.filter(i => !roads.has(i)).map(position),
          highway: cells.filter(i => roads.has(i)).map(position),
          crossings: cells.filter(i => passages.has(i)).map(position),
          overpasses: cells.filter(i => passages.has(i) && bridges.has(i)).map(position) };
        const response = await fetch("/api/run", {
          method:"POST", headers:{"Content-Type":"application/json"},
          body:JSON.stringify({ schema:"dreamon.request.v1", feature:"critical_habitat",
            seed:result.seed, payload })
        });
        const updated = await response.json();
        if (!response.ok) throw new Error(updated.message);
        model = decode(updated);
        current = updated;
        onUpdate?.(updated);
        const added = [...model.crossings].find(i => !crossings.has(i));
        state.newCrossing = matchMedia("(prefers-reduced-motion: reduce)").matches ? null : added;
        root.inert = false;
        render(true);
        state.newCrossing = null;
        if (added !== undefined) {
          maps.at(-1).port.scrollIntoView({block:"nearest"});
        } else if (roads.size > highway.size) {
          requestAnimationFrame(() => root.querySelector(".ch-callout")?.scrollIntoView({block:"nearest"}));
        }
      } catch (e) {
        status.className = "ch-error";
        status.textContent = "Edit failed. Previous map retained. " + e.message;
      } finally {
        state.busy = false;
        root.inert = false;
      }
    }

    function select(i) {
      state.selected = i;
      const cell = describe(i);
      const cut = cuts.get(i);
      const r = cell.piece;
      tip.textContent = cell.text;
      const explanation = cut ?
        `Removal splits region ${r[0]} into ${cut[3]} pieces (${cut[4]} cells). ${cut[5]} pairs of surviving cells lose contact.` :
        cell.crossing ? "Passage only. Remove to close it or restore to reclaim the road cell as habitat." :
        cell.removed ? "This cell is blocked. Restore it to test whether its neighbours reconnect." :
        !r ? (model.hsi[i] === null ? "No survey value. Excluded from connectivity and loss." :
          "Below the suitability threshold. This cell cannot connect habitat.") :
        r[1] === 1 ? "The region would disappear entirely. No other cells would be separated." :
          "All other cells in this region stay connected after this single removal.";
      const remove = button("Remove Selected Location", () => {
        const remaining = new Set(crossings);
        remaining.delete(i);
        edit(new Set([...blocked, i]), highway, remaining);
      }, true);
      remove.disabled = !r && !cell.crossing;
      const restore = button("Restore Selected Location", () => {
        const next = new Set(blocked);
        next.delete(i);
        edit(next);
      });
      restore.disabled = !cell.removed;
      info.replaceChildren(el("span", "tiny muted", label(...position(i)) + cell.coordinates),
        ...(cell.centre ? [mapLink(cell.centre)] : []),
        el("strong", "", cell.kind + (cut ? " · Rank " + cut[0] : "")),
        el("p", "", explanation), remove, restore);
      maps.forEach(m => m.reveal());
    }

    if (state.compare) maps.push(mapView(container, true, model, state, select, edit, tip));
    maps.push(mapView(container, false, model, state, select, edit, tip, showSite));
    select(state.selected);
    if (focusMap) maps.at(-1).port.focus({preventScroll:true});

    if (host.closest("#result-host")) root.prepend(el("p", "ch-help",
      "Live scenario below. The workbench summary and Q&A refer to the originally selected run."));
    const candidates = table(8)?.rows ?? [];
    const [without, now, splits] = table(9)?.rows[0] ?? [];
    const section = el("section", "ch-callout");
    section.setAttribute("aria-live", "polite");
    section.append(el("strong", "", "Recommended Wildlife Crossings"));
    const popup = el("div", "ch-site");
    popup.setAttribute("popover", "auto");
    popup.setAttribute("role", "dialog");
    root.append(popup);

    let popupSite;
    const controls = el("div", "row");
    const type = selectField(controls, "crossing_type", "Crossing type", [
      ["underpass", "Underpass · Blue"], ["overpass", "Overpass · Purple"]
    ], "underpass");
    const action = button("Simulate Wildlife Crossing", () => {
      const site = popup.contains(action) ? popupSite : model.id(candidates[0][1]-1, candidates[0][2]-1);
      popup.hidePopover?.();
      state.selected = site;
      state.tool = "inspect";
      const bridges = new Set(overpasses);
      if (type.value === "overpass") bridges.add(site);
      edit(blocked, highway, new Set([...crossings, site]), bridges);
    }, true);
    controls.append(action);
    popup.onbeforetoggle = e => {
      if (e.newState === "closed" && popup.contains(controls)) section.append(controls);
    };
    function showSite(i, x, y, size) {
      if (!popup.showPopover) return;
      popup.hidePopover();
      popupSite = i;
      const location = label(...position(i));
      popup.setAttribute("aria-label", location);
      popup.replaceChildren(el("strong", "", location));
      if (model.bounds) popup.append(mapLink(describe(i).centre));
      const candidate = candidates.find(([,r,c]) => model.id(r-1,c-1) === i);
      if (candidate) {
        popup.append(el("div", "", "You can simulate a wildlife underpass or green bridge here."),
          el("div", "ch-help", `Connected regions ${candidate[3]} → ${candidate[4]} · Field assessment required.`),
          controls);
      } else {
        const message = crossings.has(i) ? "This road cell already has a simulated wildlife crossing." :
          cuts.has(i) ? "Protect this corridor. Blocking it would split the habitat." :
          "A crossing here alone would not reconnect separate regions.";
        popup.append(el("div", "", message));
      }
      popup.showPopover();
      const gap = size/2 + 8;
      const left = x + gap + popup.offsetWidth < innerWidth - 8 ? x + gap : x - gap - popup.offsetWidth;
      popup.style.left = Math.max(8, left) + "px";
      popup.style.top = Math.max(8, Math.min(y - popup.offsetHeight/2, innerHeight - popup.offsetHeight - 8)) + "px";
      // Keep the opening Enter keystroke separate from button activation.
      popup.tabIndex = -1;
      popup.focus({preventScroll:true});
    }
    if (candidates.length) {
      const [, row, col, before, after, pairs] = candidates[0];
      const ties = candidates.filter(site => site[0] === 1).length;
      section.append(
        el("div", "", `Row ${row} · Column ${col}  —  Connected regions ${before} → ${after}`),
        el("div", "", "Assess an underpass or green bridge here to reconnect separated habitat."),
        el("div", "ch-help", (ties > 1 ? `${ties} equally effective sites. ` : "") +
          `${pairs} cell pairs regain a route. Field assessment required.`),
        controls);
    } else if (crossings.size && without > now && splits === 0) {
      section.append(el("div", "", "Wildlife connectivity restored."),
        el("div", "ch-help", `Connected regions ${without} → ${now}. The road still occupies the same area.`));
    } else if (highway.size && splits > 0) {
      section.append(el("div", "", "No single road cell reconnects the remaining fragments. Assess a wider corridor or reroute the highway."));
    } else if (cuts.size) {
      const [, row, col] = table(2).rows[0];
      section.append(el("div", "", `Protect the existing corridor at row ${row}, column ${col}. Avoid clearing this passage.`));
    } else if (model.pieces.size > 1) {
      section.append(el("div", "", "Assess habitat restoration between the separated regions."));
    } else {
      return;
    }
    root.append(section);
  }
  render();
}
