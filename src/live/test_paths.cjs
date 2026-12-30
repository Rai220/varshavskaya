/* Deterministic integration tests, using the same compressed field and collisions as the live scene. */
const fs = require("fs"),
  zlib = require("zlib"),
  vm = require("vm"),
  path = require("path"),
  assert = require("assert");
const root = path.join(__dirname, "../..");
const bytes = zlib.gunzipSync(fs.readFileSync(path.join(root, "assets/live/streets.bin.gz"))),
  h = bytes.readUInt32LE(0);
const data = JSON.parse(bytes.subarray(4, 4 + h).toString());
let [offset, n, w] = data.streams.field,
  D = new Uint8Array(n * w);
for (let x = 0, k = offset + h + 4; x < w; x++) for (let i = x; i < n * w; i += w) D[i] = bytes[k++];
data.fieldBytes = D;
let { Walker, Boulevard, Weather, startViews, rng32 } = vm.runInNewContext(
  fs.readFileSync(path.join(__dirname, "renderer.js"), "utf8") +
    "\n" +
    fs.readFileSync(path.join(__dirname, "navigation.js"), "utf8") +
    ";({Walker,Boulevard,Weather,startViews,rng32})",
  { innerWidth: 1440, innerHeight: 930 },
);
const level = new Boulevard(data),
  sky = new Weather(),
  p = new Walker(level, { leavePrint() {} }, sky, { step() {} });
const checks = [],
  failures = [],
  R = rng32(9171);
let travelled = 0,
  steps = 0,
  closest = 1e10,
  most = 0;
for (let a = 0; a < startViews.length; a++) {
  p.jump(a);
  const v = startViews[a];
  assert(level.signed(v.x, v.y) > 0.3);
  for (let b = 0; b < startViews.length; b++) {
    if (a === b) continue;
    checks.push([a, startViews[b].x, startViews[b].y]);
  }
}
for (let t = 0; t < 120; t++) {
  const x = R() * 89 - 44.5,
    y = R() * 115 - 46.66;
  if (level.signed(x, y) < 0.47 || level.height(x, y) > 0.48) {
    t--;
    continue;
  }
  checks.push([t % 5, x, y]);
}
for (const [from, x, y] of checks) {
  p.jump(from);
  let ok = p.go(x, y);
  const count = p.path.length;
  let j = 0;
  for (; j < 4800 && p.path.length; j++) {
    p.update(1 / 35);
    const gap = level.signed(p.x, p.y);
    closest = Math.min(closest, gap);
    most = Math.max(most, p.ground);
    assert(gap >= 0.293, "collision " + gap);
  }
  if (!ok || j === 4800 || Math.hypot(p.x - x, p.y - y) > 0.78)
    failures.push([from, x, y, p.x, p.y, count, j, p.path[0]]);
  steps += j;
}
console.log(
  "Check",
  checks.length,
  "paths,",
  failures.length,
  "failed. Closest contact:",
  closest,
  "max height:",
  most,
);
console.log(failures.slice(0, 5));
for (let from = 0; from < 5; from++) {
  p.jump(from);
  p.tour();
  let j = 0;
  for (; p.auto && j < 140 * 60; j++) p.update(1 / 60);
  console.log("Automatic", from, "time", j / 60, "remaining", p.pending.length, p.path.length);
  assert(!p.auto && j < 140 * 60 && j > 60 * 60);
}
p.jump(1);
for (let i = 0; i < 3000; i++) {
  p.turn(R() * 0.8 - 0.4, 0);
  p.keys.add("ShiftLeft");
  p.keys.add("KeyW");
  p.update(0.1);
  assert(level.signed(p.x, p.y) > 0.293);
}
if (failures.length) process.exitCode = 1;
