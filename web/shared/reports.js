import { el, button } from "./ui.js";
import { drawChart } from "./charts.js";

export function readFlagExample(text) {
  const [header, ...rows] = text.trim().split(/\r?\n/);
  if (header !== "item,status" || !rows.length)
    throw new Error("Choose a CSV with item,status as the first line and one row per item.");
  const seen = new Set();
  let flagged = 0;
  for (const [index, row] of rows.entries()) {
    const fields = row.split(",").map(s => s.trim());
    const [item, status] = fields;
    if (fields.length !== 2 || !item || seen.has(item) || !["flagged", "unflagged"].includes(status))
      throw new Error("Check line " + (index + 2) + ". Use a unique item and either flagged or unflagged.");
    seen.add(item);
    if (status === "flagged") flagged++;
  }
  return {total: rows.length, flagged};
}

// Presentation only. Never submit a request or touch the active report.
export function flagExample() {
  const panel = el("details", "study-box flag-example");
  const file = el("input");
  file.type = "file";
  file.accept = ".csv,text/csv";
  file.setAttribute("aria-label", "Upload demo CSV");
  const output = el("div");
  output.setAttribute("aria-live", "polite");
  panel.append(el("summary", "", "Upload demo CSV"), el("p", "",
    "Counts labels from a CSV. No DNA analysis or risk prediction."), file, output);
  file.addEventListener("change", async () => {
    const selected = file.files[0];
    output.replaceChildren();
    if (!selected) return;
    try {
      if (selected.size > 100000) throw new Error("Choose a CSV under 100 KB.");
      const {total, flagged} = readFlagExample(await selected.text());
      if (file.files[0] !== selected) return;
      output.append(el("h3", "", "CSV demo · " + flagged + " of " + total + " labelled flagged"));
      drawChart(output, {kind: "bar", label: "Labels in " + selected.name,
        series: [{name: "Items", points: [["Flagged", flagged], ["Unflagged", total - flagged]]}]});
    } catch (error) {
      if (file.files[0] === selected) output.append(el("p", "banner err", error.message));
    }
  });
  return panel;
}

// Use the run's own values. Missing points must never turn into zeroes.
// Display only the counts already recorded. A flag count is not a probability.
export function screeningSummary(run) {
  const read = id => run.metrics?.find(m => m.id === id)?.value;
  const total = read("CR-M2"), flagged = read("CR-M3");
  const valid = Number.isSafeInteger(total) && total > 0 &&
    Number.isSafeInteger(flagged) && flagged >= 0 && flagged <= total;
  return {
    title: "Real-world risk unknown",
    message: !valid ? "Screening counts are missing or inconsistent. No risk estimate is available."
      : flagged === 0 ? "The model flagged none of the " + total + " items reviewed. This does not mean zero risk."
      : "The model flagged " + flagged + " of " + total + " items reviewed. These counts cannot predict harm.",
    points: valid ? [["Flagged", flagged], ["Unflagged", total - flagged]] : null,
  };
}

export function graphFor(run) {
  const value = id => run.metrics?.find(m => m.id === id)?.value;
  const bars = (label, points) => points.every(([, n]) => Number.isFinite(n) && n >= 0)
    ? {kind: "bar", label, series: [{name: label, points}]} : null;
  switch (run.feature) {
    case "habitat":
      return run.title === "Food Chain & Carbon"
        ? bars("Carbon stored (million tonnes)", [["Before", value("HA-M14")], ["After", value("HA-M15")]])
        : bars("Suitable habitat (km²)", [["Before", value("HA-M1")], ["After", value("HA-M2")]]);
    case "weaklinks":
      return bars("Separate habitat areas", [["Before", value("WL-M3")], ["After removal", value("WL-M4")]]);
    case "corridors":
      return bars("Largest connected area (km²)", [["Before", value("CO-M7")], ["After restoration", value("CO-M8")]]);
    case "critical_habitat": {
      const before = run.tables?.find(t => t.id === "CH-T1")?.rows?.[2]?.[1];
      return bars("Connected regions", [["Original map", before], ["Current map", value("CH-M3")]]);
    }
    case "pipeline":
      return bars("Simulated extinction risk (%)", [["Random pairing", value("PL-M6")], ["Pairing and rescue", value("PL-M7")]]);
    case "crispr":
      return screeningSummary(run).points ? bars("Model flags (counts only)", screeningSummary(run).points) : null;
    case "population":
    case "genomics": {
      const dna = run.feature === "genomics";
      const chart = run.charts?.find(c => c.id === (dna ? "GN-C1" : "PO-C2"));
      if (chart?.series?.length && chart.series.every(s => s.points?.length >= 2 &&
          s.points.every(p => Number.isFinite(p?.[0]) && Number.isFinite(p?.[1])))) {
        return {...chart, label: dna ? (chart.label?.startsWith("DNA differences") ? chart.label :
          "DNA differences including gaps (%)") : "Simulated population by generation"};
      }
      return dna ? bars("DNA differences", [["Letter changes", value("GN-M2")], ["Gap events", value("GN-M3")]])
        : bars("Genetic diversity score", [["Random pairing", value("PO-M1")], ["Planned pairing", value("PO-M2")]]);
    }
    default: return null;
  }
}

function describeSource(run) {
  const cite = id => run.citations?.find(c => c.id === id)?.value;
  if (run.feature === "genomics") {
    const inputs = [cite("GN-S1"), cite("GN-S2")];
    if (!inputs.every(Boolean)) return "Sequence sources unavailable.";
    const counts = cite("GN-S5");
    return [inputs.join(" / "), counts && "Matching positions: " + counts].filter(Boolean).join(" · ");
  }
  if (run.feature === "critical_habitat") return run.citations?.find(c => c.id === "CH-S1")?.label || "Map source unavailable";
  if (run.feature === "habitat") return ["Model estimates", run.citations?.find(c => c.id === "HA-S1")?.label,
    cite("HA-S1") || "Terrain source unavailable"].filter(Boolean).join(" · ");
  if (run.feature === "crispr") {
    const id = run.inputs_digest?.replace(/^sha256:/, "").slice(0, 12);
    return [cite("CR-S1") || "Sequence source unavailable",
      id && "Run input ID " + id, "Model screening cannot establish safety."].filter(Boolean).join(" · ");
  }
  if (run.feature === "population") return "Population simulation · " + (cite("PO-S1") || "Settings unavailable");
  if (run.feature === "pipeline") return "Simulation using " +
    ["GEN/GN-S1", "GEN/GN-S2"].map(id => cite(id) || "unknown sequence").join(" / ");
  return "Simulation results. Real outcomes may differ.";
}

export function reportSource(run) {
  const synthetic = run.citations?.some(c => c.kind === "input" &&
    /\b(?:cached:|synth(?:etic)?\b|synth(?:etic)?_)/i.test(String(c.value)));
  return [run.demo && "Saved demo", synthetic && "Includes synthetic test data",
    describeSource(run)].filter(Boolean).join(" · ");
}

export function reportGraph(run) {
  const host = el("section", "study-box report-graph");
  const chart = graphFor(run);
  if (chart) drawChart(host, chart);
  else host.append(el("p", "", "This run lacks the measurements needed for a graph. Check the inputs and run it again."));
  return host;
}

export function printButton(run, title) {
  return button("Print / Save PDF", () => {
    let host = document.getElementById("print-report");
    if (!host) {
      host = el("div", "print-only");
      host.id = "print-report";
      document.body.append(host);
    }
    const screening = run.feature === "crispr" && screeningSummary(run);
    host.replaceChildren(el("h1", "", "DREAMON · " + title), el("p", "tiny", run.run_id),
      el("p", "", reportSource(run)), el("p", "", screening ? screening.title + ". " + screening.message : run.summary || run.headline), reportGraph(run));
    const missing = run.metrics?.find(m => ["HA-M5", "CO-M11", "WL-M10"].includes(m.id))?.value;
    if (missing > 0) host.append(el("p", "", `The totals exclude ${missing} squares with missing data.`));
    window.print();
  });
}
