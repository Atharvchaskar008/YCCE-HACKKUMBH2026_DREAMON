/**
 * Hand-drawn SVG icons for the field app.
 *
 * These replace emoji, for reasons that are technical rather than aesthetic:
 *
 *   Emoji render from a font the DEVICE supplies. On the low-end and older
 *   Android phones this app is actually for, several of the ones we used are
 *   either missing, drawn in a wildly different style, or fall back to a
 *   monochrome text glyph. A guard choosing between eight categories needs
 *   them to look like a set.
 *
 *   Emoji cannot take the page's colours, so a selected category could not
 *   tint its icon, and nothing could respond to contrast settings.
 *
 *   An emoji carries its own cultural reading. A skull for "dead animal" is
 *   a Halloween glyph on many devices, which is the wrong register for
 *   somebody logging a poached tiger.
 *
 * Every icon here is a single path on a 24-unit grid, stroked in
 * currentColor, so it inherits colour and weight from whatever contains it
 * and stays legible at 20px on a cheap screen in daylight.
 */

const NS = "http://www.w3.org/2000/svg";

const PATHS = {
  // A paw print: four toes and a pad. The clearest single mark for a track.
  pugmark: [
    "M7.5 9.5a1.8 2.3 0 1 0 0-.01",
    "M12 7.6a1.9 2.5 0 1 0 0-.01",
    "M16.5 9.5a1.8 2.3 0 1 0 0-.01",
    "M12 12.4c2.6 0 4.6 1.9 4.6 3.9 0 1.6-1.4 2.4-2.6 2-0.7-.2-1.3-.4-2-.4s-1.3.2-2 .4c-1.2.4-2.6-.4-2.6-2 0-2 2-3.9 4.6-3.9z",
  ],
  // An animal lying down: a body outline with legs folded, not a skull.
  carcass: [
    "M4.5 17.5c0-2.3 2.6-4 7-4s7 1.7 7 4",
    "M18.5 17.5h2.2",
    "M4.5 17.5H2.8",
    "M7.5 13.6l-1.3-3.4M11 13.2l-.6-3.6M14.6 13.6l1.1-3.4",
    "M6.2 8.6a1.9 1.9 0 1 0 .01 0",
    "M4.6 7.4l-1.5-1.1M7.9 7.4l1.4-1.2",
    "M5.4 8.1l1.6 1.4M7 8.1l-1.6 1.4",
  ],
  // A snare: a loop with a tether and an anchor peg.
  snare: [
    "M7.6 11.2C5.9 9.6 6.3 6.6 8.9 5.3c2.7-1.4 6.5-.7 8 1.6 1.4 2.1.3 4.7-2.3 5.7-2.3.9-5 .4-6.6-1",
    "M7.6 11.2l4.1-2.4",
    "M11.7 8.8l2.9 3.8",
    "M14.6 12.6l1.1 4.3",
    "M15.7 16.9l-2.6 1.1",
    "M15.7 16.9l2.7.9",
    "M4.5 20.3h15",
  ],
  // Conflict: a house and a paw, meeting at a line.
  conflict: [
    "M3 11l5-4.5L13 11",
    "M4.5 10.2V19h7v-8.8",
    "M12 19h9",
    "M17 15.5a1.4 1.8 0 1 0 0-.01M20 15.5a1.4 1.8 0 1 0 0-.01",
    "M18.5 17.4c1.6 0 2.8 1.1 2.8 2.3",
  ],
  // Felling: a tree with an axe cut at its base.
  felling: [
    "M12 2.6l3.6 5.2h-2.1l3 4.3h-2.3l3.1 4.4H6.7l3.1-4.4H7.5l3-4.3H8.4z",
    "M12 16.5v4.9",
    "M8.6 21.4h6.8",
    "M9.3 18.4l5.4-1.9",
    "M9.3 18.4l5.4 1.9",
  ],
  // Fire: a flame outline, no fill, so it reads at small sizes.
  fire: [
    "M12 3c2.5 3.2 1 4.8 2.6 6.2C16 10.4 17 9.5 17 8c2 2.3 2.4 4.9 1.6 7-1 2.6-3.6 4.3-6.6 4.3S6.4 17.6 5.4 15c-.8-2.1-.3-4.6 1.4-6.4.3 1.3 1.1 2 2 1.8C7.6 7.6 9.2 5 12 3z",
  ],
  // Live sighting: an eye with a paw inside, so it is a WILDLIFE sighting.
  sighting: [
    "M2.5 12s3.6-5.5 9.5-5.5S21.5 12 21.5 12s-3.6 5.5-9.5 5.5S2.5 12 2.5 12z",
    "M12 9.3a2.7 2.7 0 1 0 .01 0",
  ],
  // Something else: a map pin with a question.
  other: [
    "M12 21.5s7-6.1 7-11a7 7 0 1 0-14 0c0 4.9 7 11 7 11z",
    "M10.3 8.6a1.8 1.8 0 1 1 1.8 2c0 .7 0 1.1 0 1.5",
    "M12.1 14.6v.05",
  ],

  // Navigation
  tabReport: ["M5 4.5h9l5 5v10a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1v-14a1 1 0 0 1 1-1z",
              "M14 4.5v5h5", "M8 13.5h8M8 16.5h5"],
  tabHere:   ["M12 21.5s7-6.1 7-11a7 7 0 1 0-14 0c0 4.9 7 11 7 11z",
              "M12 7.8a2.7 2.7 0 1 0 .01 0"],
  tabWatch:  ["M2.5 12s3.6-5.5 9.5-5.5S21.5 12 21.5 12s-3.6 5.5-9.5 5.5S2.5 12 2.5 12z",
              "M12 9.3a2.7 2.7 0 1 0 .01 0"],
  tabQueue:  ["M4 14v4.5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1V14",
              "M12 3.5v11", "M7.5 10L12 14.5 16.5 10"],

  // Status and chrome
  check:    ["M4.5 12.5l5 5 10-11"],
  warn:     ["M12 3.5L22 20H2z", "M12 10v4.5", "M12 17.2v.05"],
  alert:    ["M12 3.5a8.5 8.5 0 1 0 .01 0", "M12 7.5v5.5", "M12 16.3v.05"],
  unknown:  ["M12 3.5a8.5 8.5 0 1 0 .01 0",
             "M9.9 9.6a2.2 2.2 0 1 1 2.2 2.4v1.4", "M12.1 16.2v.05"],
  globe:    ["M12 3.5a8.5 8.5 0 1 0 .01 0", "M3.5 12h17",
             "M12 3.5c2.4 2.4 3.6 5.4 3.6 8.5s-1.2 6.1-3.6 8.5c-2.4-2.4-3.6-5.4-3.6-8.5s1.2-6.1 3.6-8.5z"],
  chevron:  ["M8 10l4 4 4-4"],
};

/**
 * @param name  a key of PATHS
 * @param size  px; 24 is the design size and it scales cleanly
 */
export function icon(name, size = 24) {
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("width", size);
  svg.setAttribute("height", size);
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.8");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  // Decorative: every icon in this app sits beside a word, never instead of
  // one, so announcing it would only repeat the label to a screen reader.
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  for (const d of PATHS[name] || PATHS.other) {
    const p = document.createElementNS(NS, "path");
    p.setAttribute("d", d);
    svg.appendChild(p);
  }
  return svg;
}

export const ICON_NAMES = Object.keys(PATHS);
