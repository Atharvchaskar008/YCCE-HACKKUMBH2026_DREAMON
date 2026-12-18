const canvas = document.querySelector("canvas");
const ctx = canvas.getContext("2d");
const sections = [...document.querySelectorAll("section")];
const nav = [...document.querySelectorAll("nav a")];
const pause = document.querySelector("footer button");
const next = document.querySelector("footer a");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const narrow = matchMedia("(max-width:760px),(max-aspect-ratio:9/10)");
let paused = reduced.matches;
let width, height, chapter, progress, frame, previous = 0, time = 0;
const tau = Math.PI * 2;
let seed = 137;
function random() {
  seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
  return seed / 4294967296;
}

// Paint botanical details once, then project the textured nodes in depth order.
function sprite(type, hue) {
  const tile = document.createElement("canvas");
  tile.width = tile.height = 80;
  const g = tile.getContext("2d");
  g.translate(40, 40);
  const disk = (x, y, r, color) => {
    g.fillStyle = color;
    g.beginPath();
    g.arc(x, y, r, 0, tau);
    g.fill();
  };
  if (type === "moss") {
    disk(0, 0, 30, "#395520");
    for (let i = 0; i < 245; i++) {
      const a = random() * tau, d = Math.sqrt(random()) * 31;
      const x = d * Math.cos(a), y = d * Math.sin(a);
      const light = 46 - (x + y) * .45 + random() * 24 - d * .55;
      disk(x, y, 1 + random() * 5, "hsl(" + hue + " 56% " + light + "%)");
    }
  } else if (type === "leaf") {
    g.rotate(random() * tau);
    for (const side of [1, -1]) {
      g.beginPath();
      g.moveTo(-29, 0);
      g.quadraticCurveTo(-12, 25 * side, 34, 0);
      g.fillStyle = side === 1 ? "#609125" : "#a4c943";
      g.fill();
    }
  } else {
    for (let j = 0; j < 5; j++) {
      disk(0, 19, 13, j < 2 ? "#fafbe8" : "#fff");
      g.rotate(tau / 5);
    }
    disk(0, 0, 9, "#ebbe35");
  }
  return tile;
}
const moss = Array.from({length: 8}, (_, i) => sprite("moss", 75 + i * 2));
const leaves = Array.from({length: 18}, () => sprite("leaf"));
const flower = sprite("flower");
const nodes = [];
function add(y, radius, size, tiles, offset = 0) {
  nodes.push({y, radius, size, offset, tile: tiles[Math.floor(random() * tiles.length)]});
}
for (let i = 0; i <= 240; i++) {
  const y = i * .065;
  for (const side of [-1, 1]) {
    add(y, side, .36 + random() * .09, moss);
    if (random() < .46) add(y, side * (1 + random() * .23), .3 + random() * .28, leaves, .09);
    if (random() < .15) add(y, side * 1.09, .14 + random() * .13, [flower], .15 * side);
  }
  if (i % 6 === 0) {
    for (let j = -11; j <= 11; j++) add(y, j / 12, .215, moss);
  }
}
const motes = Array.from({length: 36}, () => [random(), random(), random() * 15 + 3]);
function paint() {
  ctx.clearRect(0, 0, width, height);
  ctx.strokeStyle = "#ffffff75";
  for (const [x, y, r] of motes) {
    ctx.beginPath();
    ctx.arc(width * x + 14 * Math.sin(time * .3 + r), height * y + 22 * Math.cos(time * .22 + r), r, 0, tau);
    ctx.stroke();
  }
  const mobile = narrow.matches;
  const radius = mobile ? Math.min(width * .135, height * .085) : Math.min(width * .102, height * .146);
  const t = Math.min(1, progress);
  const u = Math.max(0, progress - 1);
  const tilt = Math.min(.65, Math.atan(.36 * width / height));
  const angle = mobile ? 1.18 + .23 * progress : .93 * (1 - t) - tilt * u;
  const x = width * (mobile ? .17 : .55 + .18 * t + .15 * u);
  const y = height * (mobile ? .71 + .065 * progress : .34 - .29 * t + .12 * u);
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(-angle);
  const phase = time * .32 + progress * 2.6 + .7;
  for (const n of nodes) {
    const a = n.y * 1.13 + phase + n.offset;
    n.x = Math.cos(a) * n.radius;
    n.z = Math.sin(a) * n.radius;
  }
  nodes.sort((a,b) => a.z - b.z);
  for (const n of nodes) {
    const size = radius * n.size * (1 + n.z * .12);
    ctx.drawImage(n.tile, n.x * radius - size / 2, n.y * radius - size / 2, size, size);
  }
  ctx.restore();
}
function animate(now) {
  if (now - previous >= 32) {
    time += Math.min(.06, (now - previous) / 1000);
    previous = now;
    paint();
  }
  frame = requestAnimationFrame(animate);
}
function motion() {
  cancelAnimationFrame(frame);
  pause.hidden = false;
  pause.textContent = paused ? "Play motion" : "Pause motion";
  if (!paused && !document.hidden) frame = requestAnimationFrame(animate);
}
function scrollScene() {
  const tops = sections.map(s => s.offsetTop);
  const index = scrollY < tops[1] ? 0 : 1;
  progress = Math.max(0, Math.min(2, index + (scrollY - tops[index]) / (tops[index+1] - tops[index])));
  const active = Math.round(progress);
  if (chapter !== active) {
    chapter = active;
    nav.forEach((link,i) => i === chapter ? link.setAttribute("aria-current", "location") : link.removeAttribute("aria-current"));
    document.querySelector("footer span").textContent = "0" + (active + 1) + " / 03";
    next.href = active === 2 ? "#home" : "#" + sections[active + 1].id;
    next.textContent = active === 2 ? "Back to top ↑" : "Scroll to explore ↓";
  }
  if (paused) paint();
}
function resize() {
  const scale = Math.min(devicePixelRatio, 2);
  width = innerWidth;
  height = innerHeight;
  canvas.width = width * scale;
  canvas.height = height * scale;
  canvas.style.width = width + "px";
  canvas.style.height = height + "px";
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  scrollScene();
  paint();
}
pause.onclick = () => { paused = !paused; motion(); };
reduced.onchange = () => { paused = reduced.matches; motion(); };
document.addEventListener("visibilitychange", motion);
addEventListener("resize", resize);
addEventListener("scroll", scrollScene, {passive:true});
resize();
motion();
