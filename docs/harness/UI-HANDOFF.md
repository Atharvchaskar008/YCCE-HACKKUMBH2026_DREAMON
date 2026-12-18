# UI handoff — read before touching `web/`

The interface was rebuilt on a design system taken from the SAKER repository.
Everything below is what you need to work in it without undoing it.

Branch: `demo/dashboard-1250` · Live: https://dreamon-green.vercel.app

---

## 1. Where things live, and the load order that matters

```
web/theme.css        tokens — colour, type, space, motion.  ← edit tokens HERE
web/styles.css       the older sheet. Still does layout work.
web/dashboard.css    rail and shell layout.
web/components.css   cards, bento, tables, buttons.         ← edit components HERE
```

They load in this order, set in `web/index.html`:

```
styles.css  →  dashboard.css  →  theme.css  →  components.css
```

**`theme.css` loads after `styles.css` on purpose.** The older sheet declares its
own `:root` with the previous palette and a serif heading face. When it loaded
last it silently overrode every token — the accent stayed teal and every heading
rendered in the old serif, while the page still returned HTTP 200. If you reorder
these, that regression comes straight back.

## 2. The rules the system holds to

**One accent.** `--accent` is `#0700ff` in light, `#6b85ff` in dark. It is for data
and for the single primary action on a screen. Everything structural is ink and
line. If you find yourself reaching for a second accent, the hierarchy is wrong
somewhere else.

**The chart palette is validated, not chosen.** Light `#0700ff` + `#d95f02`, dark
`#6b85ff` + `#e0762a`. Both pass the lightness band, chroma floor, colour-vision
separation, normal-vision floor and contrast checks against their own surface.
**If you change a series colour, re-run the validator** — two of the dark oranges
tried before this one failed the lightness band and looked fine to the eye.

**Status colours are reserved.** `--good`, `--warning`, `--critical` never become
"series 3".

**Dark mode is designed, not inverted.** It has its own steps in
`:root[data-theme="dark"]`, re-validated against the dark surface.

**Measurements get tabular figures** so a column of them does not jitter, and an
unknown value is set in muted italics (`.unknown`) so it can never be mistaken
for a measurement. That is a correctness rule, not a style one — this project's
whole claim is that it never reports a guess as a figure.

## 3. Motion

One easing curve (`--ease`), 200–280ms, movements of 1–4px. Three animations
exist and each carries meaning:

| Where | What | Why |
|---|---|---|
| Result panels | arrive ~40ms apart in reading order | leads the eye down the page |
| Chart lines | draw once, left to right | reads the series as a path through time |
| Bars | grow out of the baseline | grows from where the measurement starts |

`prefers-reduced-motion` is honoured completely — content still arrives, it just
arrives finished. **Keep that.** Do not add an animation a reader would notice as
an animation.

## 4. How to actually see your changes

The MCP browser servers do not connect on this machine, but Python Playwright is
installed and works. This is how every screenshot in the rebuild was taken:

```python
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width":1440,"height":1000}, device_scale_factor=2)
    pg.on("pageerror", lambda e: print("pageerror:", e))
    pg.goto("http://127.0.0.1:8765/", wait_until="networkidle")
    pg.wait_for_timeout(2000)
    pg.screenshot(path="shot.png", full_page=True)
    b.close()
```

**Use it.** Three real bugs shipped past HTTP-200 checks and `node --check` and
were only caught by looking: the inverted cascade, a hero card reserving two grid
rows and filling one, and ASCII arrows where real glyphs belonged. A page that
serves is not a page that reads.

## 5. Still open, if you want them

- **Dark mode has not been looked at.** The tokens are validated; the rendered
  page has not been seen. Screenshot it first.
- **A result page with charts has not been looked at** either — that is where the
  draw-in animation and the series colours actually appear.
- The two stat cards on the overview (`Loaded`, `Saved runs`) carry more empty
  space than they earn. A sparkline or a second figure would fix it.
- `web/inspector.js` (the sequence browser) was written before this system and
  styles itself. Its layout classes are given the shared language at the bottom
  of `components.css`, but the module could be brought fully into it.

## 6. What not to do

- Do not touch `features/`, `shared/`, `server.py` or `mcp_server.py`. Three
  people are working in those.
- Do not hardcode a number into the markup. Every figure on the overview is read
  from the running server. A dashboard that prints a figure it did not measure is
  the exact failure this project exists to avoid.
- Do not name an AI vendor or assistant anywhere in the repository — a pre-commit
  hook rejects the commit, deliberately.
