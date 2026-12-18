/** Shared result renderers: metrics, tables, citation chips. Lead-owned. */
import { el } from "./ui.js";

const UNKNOWN = new Set(["unknown", "Unknown", "UNKNOWN", "n/a", "N/A"]);
export const isUnknown = (v) =>
  v === null || v === undefined || (typeof v === "string" && UNKNOWN.has(v.trim()));

/** A clickable source id. Scrolls the evidence drawer to that citation. */
export function citeLink(id) {
  const a = el("a", "cite", id);
  a.href = `#src-${id}`;
  a.title = `show source ${id}`;
  a.addEventListener("click", (e) => {
    e.preventDefault();
    document.dispatchEvent(new CustomEvent("dreamon:cite", { detail: { id } }));
  });
  return a;
}

/** Display-only unit prettifying. The stored run keeps its machine-written unit. */
const UNIT_TEXT = { km2: "km\u00b2", "C": "\u00b0C", "0-1": "0-1" };
const unitText = (u) => UNIT_TEXT[u] || u;

export function metricRow(host, metrics) {
  const wrap = el("div", "metrics");
  for (const m of metrics) {
    const c = el("div", "metric");
    c.appendChild(el("div", "lab", m.label));
    const v = el("div", "val" + (isUnknown(m.value) ? " val unknown" : ""));
    if (isUnknown(m.value)) {
      v.className = "val unknown";
      v.textContent = "unknown";
    } else {
      v.textContent = String(m.value);
      if (m.unit) {
        const u = el("span", "u", unitText(m.unit));
        v.appendChild(u);
      }
    }
    c.appendChild(v);
    if (m.note) c.appendChild(el("div", "note", m.note));
    if (m.cites && m.cites.length) {
      const cs = el("div", "cites");
      for (const id of m.cites) cs.appendChild(citeLink(id));
      c.appendChild(cs);
    }
    wrap.appendChild(c);
  }
  host.appendChild(wrap);
  return wrap;
}

export function dataTable(host, table) {
  if (table.label) host.appendChild(el("div", "tiny muted", table.label));
  const t = el("table", "dt");
  const thead = el("thead");
  const hr = el("tr");
  for (const c of table.columns) hr.appendChild(el("th", null, c));
  thead.appendChild(hr);
  t.appendChild(thead);
  const tb = el("tbody");
  for (const row of table.rows) {
    const tr = el("tr");
    for (const cell of row) {
      const td = el("td");
      if (isUnknown(cell)) {
        td.className = "unknown";
        td.textContent = "unknown";
      } else if (typeof cell === "string" && /^[A-Z]{2}-[A-Z]?\d+$/.test(cell)) {
        td.appendChild(citeLink(cell)); // table cells may reference sources
      } else {
        td.textContent = String(cell);
      }
      tr.appendChild(td);
    }
    tb.appendChild(tr);
  }
  t.appendChild(tb);
  host.appendChild(t);
  if (table.note) host.appendChild(el("p", "tiny muted", table.note));
  return t;
}

export function bulletList(host, title, items) {
  if (!items || !items.length) return null;
  host.appendChild(el("h3", null, title));
  const ul = el("ul", "ul-tight");
  for (const i of items) ul.appendChild(el("li", "tiny", i));
  host.appendChild(ul);
  return ul;
}
