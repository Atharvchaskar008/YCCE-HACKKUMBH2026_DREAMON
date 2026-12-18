// Run with Node 22.7+ from the repository root: node --test tests/dashboard.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { buildRail, corridorViews, dashboard, labels, parentView, runView, searchRuns } from "../web/workspace.js";

// Minimal DOM for exercising the actual renderers and click handlers without a browser.
class Element extends EventTarget {
  constructor(tag) {
    super();
    this.tag = tag;
  }
  get lastChild() { return this.children.at(-1); }
  prepend(...nodes) { this.children.unshift(...nodes); }
  children = [];
  dataset = {};
  attributes = {};
  value = "";
  classList = { add() {} };
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  setAttribute(key, value) { this.attributes[key] = value; }
  focus() {}
}

function mount(t) {
  const slots = Object.fromEntries(
    ["collapse", "start-tools", "tools", "settings-link"].map(id => [id, new Element()])
  );
  globalThis.document = {
    createElement: tag => new Element(tag),
    createElementNS: () => new Element(),
    getElementById: id => slots[id],
    querySelector: selector => selector === ".logo" ? new Element() : null,
  };
  t.after(() => { delete globalThis.document; });
  return slots;
}

test("sidebar buttons have accessible names and dispatch their own destination", t => {
  const slots = mount(t);
  const visited = [];
  buildRail(id => visited.push(id));
  const buttons = [
    ...slots["start-tools"].children,
    ...slots.tools.children.flatMap(group => group.children.filter(n => n.dataset.view)),
    ...slots["settings-link"].children,
  ];
  const expected = [
    "new", "history", "overview", "pipeline", "genomics", "browser", "crispr",
    "population", "habitat", "food", "critical_habitat", "species", "benchmarks",
    "inspector", "mcp", "settings",
  ];
  for (const button of buttons) {
    const id = button.dataset.view;
    assert.ok(labels[id], id);
    assert.equal(button.attributes["aria-label"], labels[id]);
    button.dispatchEvent(new Event("click"));
    assert.equal(visited.at(-1), id);
  }
  assert.deepEqual(visited.sort(), expected.sort());
  assert.deepEqual(slots["settings-link"].children.map(b => b.dataset.view), ["mcp", "settings"]);
});

test("dashboard cards display supplied counts and open the matching views", t => {
  mount(t);
  const host = new Element();
  const visits = [];
  const runs = Array.from({ length: 7 }, (_, i) => ({
    feature: "habitat", run_id: "run-" + i, started_utc: "2026-12-01T10:00:00Z",
  }));
  const records = { tiger: {}, lion: {}, cat: {} };
  const data = { rescue_margin: { wins: 3, trials: 5, rows: [] } };
  dashboard(host, runs, records, data, view => visits.push(view), () => {});

  const grid = host.children.find(node => node.className === "score-grid");
  const expected = new Map([
    ["Saved analyses", ["7", "history"]],
    ["Species profiles", ["3", "species"]],
    ["Climate sources", ["2", "habitat"]],
    ["Pairing wins", ["3/5", "benchmarks"]],
  ]);
  assert.equal(grid.children.length, expected.size);
  for (const card of grid.children) {
    const name = card.attributes["aria-label"];
    assert.ok(expected.has(name), name);
    const [value, destination] = expected.get(name);
    assert.equal(String(card.children.find(n => n.tag === "strong").textContent), value, name);
    card.dispatchEvent(new Event("click"));
    assert.deepEqual(visits.splice(0), [destination], name);
    expected.delete(name);
  }
});

test("all three corridor tabs keep Wildlife Corridors selected", () => {
  assert.deepEqual(corridorViews, ["critical_habitat", "weaklinks", "corridors"]);
  for (const tab of corridorViews) assert.equal(parentView(tab), "critical_habitat");
  assert.equal(parentView("genomics"), "genomics");
});

test("saved food analyses reopen separately from ordinary habitat runs", () => {
  assert.equal(runView({ feature: "habitat", title: "Food Chain & Carbon" }), "food");
  assert.equal(runView({ feature: "habitat" }), "habitat");
  assert.equal(runView({ feature: "population", title: labels.food }), "population");
});

test("history filters by topic, seed, date and ID, and opens the matching run", t => {
  mount(t);
  const host = new Element();
  const opened = [];
  const runs = [
    { feature: "genomics", seed: 42, run_id: "run-a", started_utc: "2026-11-01T10:00:00Z" },
    { feature: "habitat", seed: 17, run_id: "run-b", started_utc: "2026-12-01T10:00:00Z", demo: true },
  ];
  searchRuns(host, runs, id => opened.push(id));
  const input = host.children.find(n => n.type === "search");
  const list = host.children.find(n => n.className === "run-list");
  function search(value) {
    input.value = value;
    input.oninput();
    return list.children.map(n => n.dataset.runId).filter(Boolean);
  }
  assert.deepEqual(search("  cOmPaRe Dna "), ["run-a"]);
  assert.deepEqual(search("17"), ["run-b"]);
  list.children[0].dispatchEvent(new Event("click"));
  assert.deepEqual(opened, ["run-b"]);
  assert.deepEqual(search("2026-11"), ["run-a"]);
  assert.deepEqual(search("RUN-B"), ["run-b"]);
  assert.deepEqual(search("Demo"), ["run-b"]);
  assert.deepEqual(search("missing"), []);
  assert.deepEqual(search(""), ["run-a", "run-b"]);
});
