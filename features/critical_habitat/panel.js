/** Critical Habitat Detector. A live scenario stays separate from its saved run. */
import { el, field, selectField, numberField, button } from "../../web/shared/ui.js";
import { dataTable } from "../../web/shared/render.js";

const colours = {
  connected: "#44b886", ordinary: "#145943", critical: "#ffd252",
  removed: "#d94043", unsuitable: "#bbc3c8", unknown: "#e6ebef"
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

  function describe(i, before = false) {
    const [r, c] = position(i);
    const x = hsi[i];
    const critical = (before ? originalCuts : cuts).has(i);
    const removed = !before && blocked.has(i);
    const kind = x === null ? "Unsurveyed" : x < threshold ? "Unsuitable" :
      removed ? "Removed" : critical ? "Critical" : "Non-critical";
    const piece = !before && pieces.get(regions[i]);
    const region = piece ? ` · Region ${piece[0]} (${piece[1]} cells)` : "";
    let coordinates = "";
    if (bounds) {
      const [w, s, e, n] = bounds;
      coordinates = ` · Lat ${(n - (r + .5) * (n - s) / rows).toFixed(6)}°` +
        ` · Lon ${(w + (c + .5) * (e - w) / cols).toFixed(6)}°`;
    }
    return { kind, piece, critical, removed, coordinates,
      text: `${label(r, c)} · ${kind} · HSI ${x ?? "unknown"}${region}${coordinates}` };
  }
  return { source, threshold, unknown, bounds, rows, cols, id, position, cuts, originalCuts,
    pieces, blocked, hsi, regions, table, describe };
}

// Rasterise only the visible window. Long narrow corridors stay scrollable.
function mapView(parent, before, model, state, select, edit, tip) {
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
  let size, offset, stroke, last;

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
        const { piece, critical, removed } = describe(i, before);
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
        if (size >= 16) {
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
    if (change?.size) edit(new Set([...model.blocked, ...change]));
  }
  canvas.onpointerup = e => {
    if (!stroke || !e.isPrimary) return;
    if (hit(e) !== null) paint(hit(e));
    select(last);
    finish();
  };
  canvas.onpointercancel = () => { stroke = last = null; draw(); };
  canvas.onpointerleave = () => { tip.textContent = describe(state.selected).text; };
  port.onkeydown = e => {
    const [r, c] = position(state.selected);
    const move = {ArrowRight:[r,c+1], ArrowLeft:[r,c-1], ArrowUp:[r-1,c], ArrowDown:[r+1,c]}[e.key];
    if (move) {
      e.preventDefault();
      if (move[0] >= 0 && move[0] < rows && move[1] >= 0 && move[1] < cols) select(id(...move));
    } else if (e.key === "Enter" && !before && state.tool !== "inspect" && !state.busy) {
      stroke = new Set();
      paint(state.selected);
      finish();
    }
  };
  port.onscroll = draw;
  const observer = new ResizeObserver(() => { draw(); reveal(); });
  observer.observe(port);
  return { reveal, port, destroy: () => observer.disconnect() };
}

export function renderResult(host, result) {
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
    const { source, rows, cols, threshold, unknown, table, describe, blocked, cuts, position } = model;
    const head = el("div", "row ch-head");
    const download = el("a", "tiny", "Export current JSON ↓");
    download.href = "/api/export/" + encodeURIComponent(current.run_id) + ".json";
    download.download = "";
    head.append(el("span", "ch-tag", source), el("span", "tiny muted",
      `${rows} × ${cols} · HSI ≥ ${threshold} · ${unknown} unknown · ${blocked.size} blocked`), download);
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
    for (const [kind, name] of Object.entries({connected:"Suitable", ordinary:"Non-critical",
      critical:"Critical ◆", removed:"Removed ×", unsuitable:"Unsuitable", unknown:"Unsurveyed"})) {
      const item = el("span", "", name);
      const swatch = el("i");
      swatch.style.background = kind === "unknown" ?
        "repeating-linear-gradient(135deg,#e6ebef 0 4px,#778797 4px 5px)" : colours[kind];
      item.prepend(swatch);
      key.append(item);
    }
    left.append(container, tip, key);
    body.append(left, info);
    root.append(head, stats, actions, status, body);

    async function edit(next) {
      if (state.busy) return;
      state.busy = true;
      root.inert = true;
      status.textContent = "Recalculating connectivity…";
      try {
        const response = await fetch("/api/run", {
          method:"POST", headers:{"Content-Type":"application/json"},
          body:JSON.stringify({ schema:"dreamon.request.v1", feature:"critical_habitat",
            seed:result.seed, payload:{ ...baseline, removed:[...next].sort((a,b) => a-b).map(position) } })
        });
        const updated = await response.json();
        if (!response.ok) throw new Error(updated.message);
        model = decode(updated);
        current = updated;
        root.inert = false;
        render(true);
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
        cell.removed ? "This cell is blocked. Restore it to test whether its neighbours reconnect." :
        !r ? (model.hsi[i] === null ? "No survey value. Excluded from connectivity and loss." :
          "Below the suitability threshold. This cell cannot connect habitat.") :
        r[1] === 1 ? "The region would disappear entirely. No other cells would be separated." :
          "All other cells in this region stay connected after this single removal.";
      const remove = button("Remove Selected Location", () => edit(new Set([...blocked, i])), true);
      remove.disabled = !r;
      const restore = button("Restore Selected Location", () => {
        const next = new Set(blocked);
        next.delete(i);
        edit(next);
      });
      restore.disabled = !cell.removed;
      info.replaceChildren(el("span", "tiny muted", label(...position(i)) + cell.coordinates),
        el("strong", "", cell.kind + (cut ? " · Rank " + cut[0] : "")),
        el("p", "", explanation), remove, restore);
      maps.forEach(m => m.reveal());
    }

    if (state.compare) maps.push(mapView(container, true, model, state, select, edit, tip));
    maps.push(mapView(container, false, model, state, select, edit, tip));
    select(state.selected);
    if (focusMap) maps.at(-1).port.focus({preventScroll:true});

    const split = table(3).rows.filter(row => row[4] > 1);
    const finding = split.length ?
      "Newly separated pieces · " + split.slice(0, 8).map(([id,n,parent]) =>
        `R${id} (${n} cells, from R${parent})`).join(" · ") + (split.length > 8 ? " …" : "") :
      blocked.size ? "No original region has split into multiple surviving pieces." :
      cuts.size ? (state.show ? "Yellow diamonds mark single points of failure. " : "Critical markers hidden. ") +
        "Rank measures how many surviving cell pairs lose contact." :
      !model.pieces.size ? "No accessible habitat remains. Percentage losses require a nonzero baseline." :
      "No single cell can split a region. Test a wider obstruction with the highway tool.";
    root.append(el("div", "ch-callout", finding));
    if (host.closest("#result-host")) root.prepend(el("p", "ch-help",
      "Live scenario below. The workbench summary and Q&A refer to the originally selected run."));
    const detail = (title, open = false) => {
      const d = el("details");
      d.open = open;
      d.append(el("summary", "", title));
      root.append(d);
      return d;
    };
    const ranking = detail("Critical locations · " + cuts.size, true);
    if (cuts.size) {
      const top = table(2).rows.slice(0, 10);
      const t = dataTable(ranking, { ...table(2), label:"Top 10 by separated pairs · Equal scores share a rank",
        rows:top });
      [...t.tBodies[0].rows].forEach((tr, index) => {
        const [,r,c] = top[index];
        const pick = button("Locate", () => {
          select(model.id(r-1,c-1));
          maps.at(-1).port.focus();
        });
        pick.className = "ch-pick";
        pick.setAttribute("aria-label", "Locate " + label(r-1,c-1));
        tr.insertCell().append(pick);
      });
      t.tHead.rows[0].append(el("th", "", "Map"));
    } else ranking.append(el("p", "ch-help", "No articulation points in this scenario."));
    const comparison = detail("Before and after · Region sizes");
    dataTable(comparison, table(1));
    dataTable(comparison, {...table(3), rows:table(3).rows.slice(0,100),
      note:"First 100 regions shown. The JSON export contains all results."});
    const evidence = detail("Methods, evidence and limits");
    evidence.append(el("p", "tiny", current.headline));
    for (const c of current.citations) evidence.append(el("p", "tiny",
      `${c.id} · ${c.label} · ${c.value}. ${c.detail}`));
    for (const text of [...current.assumptions, ...current.limitations]) evidence.append(el("p", "tiny", text));
  }
  render();
}
