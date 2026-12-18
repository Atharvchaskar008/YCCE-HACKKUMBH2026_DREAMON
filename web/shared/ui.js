/** Shared form controls so all panels look like one product. Lead-owned. */
export function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}

export function field(label, control, hint) {
  const l = el("label", "f");
  const s = el("span");
  s.appendChild(el("b", null, label));
  if (hint) s.appendChild(document.createTextNode(" - " + hint));
  l.appendChild(s);
  l.appendChild(control);
  return l;
}

export function numberField(host, name, label, value, opts = {}) {
  const i = el("input");
  i.type = "number";
  i.name = name;
  i.value = value;
  if (opts.min !== undefined) i.min = opts.min;
  if (opts.max !== undefined) i.max = opts.max;
  i.step = opts.step !== undefined ? opts.step : 1;
  host.appendChild(field(label, i, opts.hint));
  return i;
}

export function selectField(host, name, label, options, value, hint) {
  const s = el("select");
  s.name = name;
  for (const [v, t] of options) {
    const o = el("option", null, t);
    o.value = v;
    s.appendChild(o);
  }
  s.value = value;
  host.appendChild(field(label, s, hint));
  return s;
}

export function fileField(host, name, label, hint) {
  const i = el("input");
  i.type = "file";
  i.name = name;
  host.appendChild(field(label, i, hint));
  return i;
}

export function button(label, onClick, primary) {
  const b = el("button", "btn" + (primary ? " primary" : ""), label);
  b.type = "button";
  b.addEventListener("click", onClick);
  return b;
}

export function note(host, text, cls = "tiny muted") {
  const p = el("p", cls, text);
  p.style.margin = "8px 0 0";
  host.appendChild(p);
  return p;
}

export function section(host, title) {
  const d = el("div", "card");
  if (title) d.appendChild(el("h3", null, title));
  host.appendChild(d);
  return d;
}

/** Read a File as text, capped. Used for provenance-only file checks. */
export function readTextFile(input, maxBytes = 2 * 1024 * 1024) {
  const f = input.files && input.files[0];
  if (!f) return Promise.resolve(null);
  if (f.size > maxBytes) {
    return Promise.reject(new Error(
      `${f.name} is ${f.size} bytes; this prototype caps uploads at ${maxBytes} bytes`));
  }
  return f.text().then((text) => ({ name: f.name, size: f.size, text }));
}
