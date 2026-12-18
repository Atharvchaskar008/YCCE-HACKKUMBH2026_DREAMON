import test from "node:test";
import assert from "node:assert/strict";
import {graphFor, reportSource, screeningSummary} from "../web/shared/reports.js";
import {nearestPosition} from "../web/shared/charts.js";

test("hover uses measured coordinates, including spaced windows and irregular intervals", () => {
  const positions = [0,30,60,90,105];
  assert.deepEqual([-1,29,30,47,90,99,200].map(x => nearestPosition(positions,x)),
    [0,30,30,60,90,105,105]);
});

test("a synthetic upload stays labelled and reports the measured fraction", () => {
  const source = reportSource({feature:"genomics", citations:[
    {kind:"input", id:"GN-S1", value:"SYNTHETIC_A - upload"},
    {kind:"input", id:"GN-S2", value:"SYNTHETIC_B - upload"},
    {id:"GN-S5", value:"396/400 aligned columns = 99%"}
  ]});
  assert.match(source,/synthetic test data/);
  assert.match(source,/396\/400/);
});

function run(feature, values, title) {
  return {feature, title, metrics: Object.entries(values).map(([id,value]) => ({id,value}))};
}

test("the two habitat views chart different measured quantities", () => {
  const data = run("habitat", {"HA-M1":2480, "HA-M2":2808, "HA-M14":17, "HA-M15":13});
  const habitat = graphFor(data);
  const food = graphFor({...data, title:"Food Chain & Carbon"});
  assert.deepEqual(habitat.series[0].points, [["Before",2480],["After",2808]]);
  assert.deepEqual(food.series[0].points, [["Before",17],["After",13]]);
});

test("zero is valid and missing points do not become bars", () => {
  assert.equal(graphFor(run("habitat", {"HA-M1":20,"HA-M2":0})).series[0].points[1][1],0);
  for (const v of [null, undefined, "unknown", NaN]) {
    assert.equal(graphFor(run("habitat", {"HA-M1":20,"HA-M2":v})),null);
  }
});

test("pipeline counts never appear as a DNA match percentage", () => {
  assert.equal(graphFor(run("pipeline", {"PL-M1":12})),null);
  const chart = graphFor(run("pipeline", {"PL-M6":70,"PL-M7":20}));
  assert.match(chart.label,/extinction risk/);
});

test("comparison uses only recorded position windows and falls back to counts", () => {
  const data = run("genomics", {"GN-M2":38, "GN-M3":16});
  const points = [[0,2],[30,3]];
  data.charts = [{id:"GN-C1",kind:"line",series:[{points}]}];
  assert.deepEqual(graphFor(data).series[0].points,points);
  points[1][1] = null;
  assert.equal(graphFor(data).kind,"bar");
});

test("wildlife crossings compare the original map to the edited map", () => {
  const data = run("critical_habitat", {"CH-M3":2});
  data.tables = [{id:"CH-T1",rows:[[],[],["Connected regions",1,2]]}];
  assert.deepEqual(graphFor(data).series[0].points,[["Original map",1],["Current map",2]]);
});

const report = (total, flags) => ({feature:"crispr",metrics:[
  {id:"CR-M2",value:total},{id:"CR-M3",value:flags}
]});
test("model counts never establish real-world safety", () => {
  assert.deepEqual(graphFor(report(8,4)).series[0].points,[["Flagged",4],["Unflagged",4]]);
  assert.match(screeningSummary(report(8,0)).message,/does not mean zero risk/);
  assert.equal(screeningSummary(report(8,3)).title,"Real-world risk unknown");
  assert.deepEqual(graphFor(report(8,3)).series[0].points,[["Flagged",3],["Unflagged",5]]);
  for (const invalid of [[0,0],[1,2],[null,0],[8,null],[4,-1],[4,0.2]]) {
    assert.equal(graphFor(report(...invalid)),null);
  }
});
