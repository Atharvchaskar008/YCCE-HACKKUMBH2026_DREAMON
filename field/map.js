/**
 * The habitat grid on a real map.
 *
 * Drawn as inline SVG over an OpenStreetMap raster, not with a mapping
 * library, for three reasons that all come from the job rather than taste:
 *
 *   A library is hundreds of kilobytes on a low-end phone over a bad
 *   connection, for a grid of 192 rectangles we already know the corners of.
 *
 *   The tiles must be cacheable by our own service worker so the map opens
 *   with the radio off. Hand-drawn tiles go through the same fetch path as
 *   everything else and are cached by the same rule.
 *
 *   Nothing here needs a key, a billing account or an outbound call to a
 *   third party. The sheet names MapLibre and Deck.gl; this keeps the same
 *   open-tile approach without the payload.
 *
 * THE RULE THIS FILE MUST NOT BREAK: an unsurveyed cell is drawn HATCHED,
 * never shaded as though it were poor habitat. The whole project rests on
 * unknown not being zero, and a map that paints an unvisited cell the same
 * as a dead one breaks that in the most visible way available.
 */

const TILE = 256;
const OSM = "https://tile.openstreetmap.org";

function lon2x(lon, z) { return (lon + 180) / 360 * Math.pow(2, z); }
function lat2y(lat, z) {
  const r = lat * Math.PI / 180;
  return (1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2 * Math.pow(2, z);
}

/**
 * @param host   element to draw into
 * @param cells  [{lat, lon, hsi, records}]
 * @param opts   {cellDeg, you: {lat, lon}, labels: {unknown, good, poor}}
 */
export function drawGrid(host, cells, opts = {}) {
  const cellDeg = opts.cellDeg || 0.3;
  const pad = cellDeg;
  const lats = cells.map((c) => c.lat), lons = cells.map((c) => c.lon);
  const north = Math.max(...lats) + pad, south = Math.min(...lats) - pad;
  const west = Math.min(...lons) - pad, east = Math.max(...lons) + pad;

  const z = 7;                       // whole landscape on a phone screen
  const x0 = Math.floor(lon2x(west, z)), x1 = Math.ceil(lon2x(east, z));
  const y0 = Math.floor(lat2y(north, z)), y1 = Math.ceil(lat2y(south, z));

  const W = (x1 - x0) * TILE, H = (y1 - y0) * TILE;
  const px = (lon) => (lon2x(lon, z) - x0) * TILE;
  const py = (lat) => (lat2y(lat, z) - y0) * TILE;

  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label",
    "Habitat suitability across the Central India tiger landscape. "
    + "Hatched cells were never surveyed and are not scored.");
  svg.style.cssText = "width:100%;height:auto;display:block;border-radius:12px";

  const mk = (tag, attrs, parent) => {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    (parent || svg).appendChild(n);
    return n;
  };

  // Hatch pattern for unsurveyed ground.
  const defs = mk("defs", {});
  const pat = mk("pattern", { id: "unsurveyed", width: 8, height: 8,
                              patternUnits: "userSpaceOnUse",
                              patternTransform: "rotate(45)" }, defs);
  mk("rect", { width: 8, height: 8, fill: "#ffffff", "fill-opacity": .55 }, pat);
  mk("line", { x1: 0, y1: 0, x2: 0, y2: 8, stroke: "#6b7280", "stroke-width": 2.5 }, pat);

  // Basemap tiles. Each is an ordinary image request, so the service worker
  // caches them like anything else and the map opens offline afterwards.
  for (let x = x0; x < x1; x++) {
    for (let y = y0; y < y1; y++) {
      mk("image", {
        href: `${OSM}/${z}/${x}/${y}.png`,
        x: (x - x0) * TILE, y: (y - y0) * TILE,
        width: TILE, height: TILE, opacity: 0.85,
      });
    }
  }

  // Suitability cells.
  const half = cellDeg / 2;
  for (const c of cells) {
    const x = px(c.lon - half), y = py(c.lat + half);
    const w = px(c.lon + half) - x, h = py(c.lat - half) - y;
    const known = typeof c.hsi === "number" && !Number.isNaN(c.hsi);
    mk("rect", {
      x, y, width: Math.max(w, 1), height: Math.max(h, 1),
      fill: known ? "#14532d" : "url(#unsurveyed)",
      "fill-opacity": known ? (0.15 + 0.7 * Math.min(1, Math.max(0, c.hsi))) : 1,
      stroke: "#ffffff", "stroke-width": 0.5, "stroke-opacity": 0.35,
    });
  }

  // The guard's own position, last so nothing covers it.
  if (opts.you && Number.isFinite(opts.you.lat)) {
    const cx = px(opts.you.lon), cy = py(opts.you.lat);
    mk("circle", { cx, cy, r: 11, fill: "#ffffff", "fill-opacity": .9 });
    mk("circle", { cx, cy, r: 7, fill: "#b42318" });
  }

  host.replaceChildren(svg);

  const key = document.createElement("p");
  key.className = "lede";
  key.style.cssText = "font-size:15px;margin-top:10px";
  key.textContent = (opts.labels && opts.labels.legend)
    || "Darker green is better habitat. Hatched cells were never surveyed - "
     + "that is not the same as poor habitat. Red dot is you.";
  host.appendChild(key);
  return svg;
}
