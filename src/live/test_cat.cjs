/* Checks of the street cat on the real snow field and collisions.
   node test_cat.cjs            every section, in parallel processes
   node test_cat.cjs tail       one section: places stroll wander follow chase orders gestures tail timing pinch */
const fs = require("fs"),
  zlib = require("zlib"),
  vm = require("vm"),
  path = require("path"),
  assert = require("assert"),
  { spawn } = require("child_process");
const root = path.join(__dirname, "../..");
const sections = {};
const unpack = (file) => zlib.gunzipSync(fs.readFileSync(path.join(root, "assets/live", file)));

function world() {
  const bytes = unpack("streets.bin.gz"),
    h = bytes.readUInt32LE(0),
    data = JSON.parse(bytes.subarray(4, 4 + h).toString()),
    [offset, n, w] = data.streams.field,
    D = new Uint8Array(n * w);
  for (let x = 0, k = offset + h + 4; x < w; x++) for (let i = x; i < n * w; i += w) D[i] = bytes[k++];
  data.fieldBytes = D;
  const code = ["renderer", "navigation", "cat"].map((f) => fs.readFileSync(path.join(__dirname, f + ".js"), "utf8")).join("\n");
  const api = vm.runInNewContext(
    code + ";({Boulevard,Weather,StreetCat,CatPaths,CAT_PLACES,CAT_ACTS,CAT_BPM,rng32,startViews,nearAngle,LIMITS})",
    { innerWidth: 1440, innerHeight: 930 },
  );
  let source;
  if (fs.existsSync(path.join(root, "assets/live/sberkot.bin"))) {
    const b = unpack("sberkot.bin"),
      l = b.readUInt32LE(0);
    source = JSON.parse(b.subarray(4, 4 + l).toString());
  } else {
    throw Error("Build the model first: python src/live/cat_mesh.py");
  }
  return { ...api, source, level: new api.Boulevard(data) };
}

// Everything that must hold in every single frame, whatever he is doing.
class Watch {
  constructor(W, cat) {
    Object.assign(this, { W, cat, gap: 9, slip: 0, near: 9, sink: 9, inside: 9, high: 0, jump: 0, steps: 0, length: 0, turn: 0 });
    this.reach = 0.36 + cat.links.reduce((a, l) => a + l.l, 0);
    this.last = [null, null];
    this.plants = [0, 0];
    this.at = [cat.x, cat.y];
    const old = cat.onStep;
    cat.onStep = (x, y, z, side, ...a) => {
      this.plants[side > 0 ? 1 : 0]++;
      this.steps++;
      assert(Math.abs(z - W.level.height(x, y)) < 1e-6, "a foot lands on the snow");
      old?.(x, y, z, side, ...a);
    };
  }
  point(i, p) {
    const m = this.cat.rig.subarray(i * 12, i * 12 + 12);
    return [0, 4, 8].map((r) => m[r] * p[0] + m[r + 1] * p[1] + m[r + 2] * p[2] + m[r + 3]);
  }
  inverse(i, p) {
    const m = this.cat.rig.subarray(i * 12, i * 12 + 12),
      d = [p[0] - m[3], p[1] - m[7], p[2] - m[11]];
    return [0, 1, 2].map((c) => m[c] * d[0] + m[4 + c] * d[1] + m[8 + c] * d[2]);
  }
  frame(hero, dt, seen = true) {
    const { cat, W } = this,
      P = cat.pivots;
    for (let i = 0; i < cat.rig.length; i++) if (!Number.isFinite(cat.rig[i])) throw Error("rig " + i + " is not finite, " + cat.acting);
    for (const v of [...cat.head, ...cat.hand, ...cat.light, ...cat.key, ...cat.shadow, cat.blink, cat.speed]) assert(Number.isFinite(v));
    const gap = W.level.signed(cat.x, cat.y);
    this.gap = Math.min(this.gap, gap);
    assert(gap > 0.33, `obstacle ${gap} at ${cat.x},${cat.y} ${cat.mode} ${cat.acting}`);
    if (hero) this.near = Math.min(this.near, Math.hypot(cat.x - hero.x, cat.y - hero.y));
    const moved = Math.hypot(cat.x - this.at[0], cat.y - this.at[1]);
    if (seen) this.jump = Math.max(this.jump, moved / dt);
    this.length += moved;
    this.at = [cat.x, cat.y];
    // Contact points of a planted foot, taken from the finished skeleton.
    for (let i = 0; i < 2; i++) {
      const p = P[8 + i * 4],
        now = [this.point(9 + i * 4, [p[0], p[1] + 0.075, 0]), this.point(9 + i * 4, [p[0], p[1] - 0.055, 0])],
        old = this.last[i];
      const foot = cat.feet[i];
      if (!foot.swing) {
        // The sole rolls from the heel to the ball, one of them always rests on the snow.
        const level = [0.075, -0.055].map((y) => foot.pos[2] + y * Math.sin(foot.slope));
        const lift = Math.min(...now.map((q, k) => Math.abs(q[2] - level[k])));
        assert(lift < 2e-3, `a planted foot hangs ${lift} in ${cat.mode} ${cat.acting}`);
      }
      if (!foot.swing && old && old.n === this.plants[i] && !old.swing) {
        const d = Math.min(...now.map((q, k) => Math.hypot(q[0] - old.now[k][0], q[1] - old.now[k][1])));
        this.slip = Math.max(this.slip, d);
        assert(d < 1e-3, `slip ${d} in ${cat.mode} ${cat.acting} heel ${foot.heel} was ${old.heel} slope ${foot.slope}`);
        assert(foot.pos.every((v, k) => v === old.pos[k]), "a planted foot stays where it is");
      }
      this.last[i] = { now, n: this.plants[i], swing: cat.feet[i].swing, pos: [...cat.feet[i].pos], heel: cat.feet[i].heel };
    }
    // Tail joints and the tip.
    for (let i = 1; i < 9; i++) {
      const L = cat.links[Math.min(7, i)],
        q = i < 8 ? this.point(24 + i, P[24 + i]) : this.point(31, P[31].map((v, k) => v + cat.links[7].rest[k] * cat.links[7].l));
      const up = q[2] - W.level.height(q[0], q[1]);
      this.sink = Math.min(this.sink, up);
      assert(up > 0.02, `tail ${i} in the snow ${up} at ${cat.x.toFixed(2)},${cat.y.toFixed(2)} yaw ${cat.yaw.toFixed(2)} ${cat.mode} ${cat.acting}`);
      if (i > 1) {
        const l = this.inverse(q[2] - cat.rig[11] > 0.45 ? 1 : 0, q);
        if (l[2] > 0.28 && l[2] < 0.9) {
          const e = Math.hypot(l[0] / (0.182 + 0.6 * L.r), l[1] / (0.152 + 0.6 * L.r));
          this.inside = Math.min(this.inside, e);
          assert(e > 0.98, `tail ${i} inside the hoodie ${e} ${cat.mode} ${cat.acting}`);
        }
      }
      assert(Math.hypot(q[0] - cat.x, q[1] - cat.y) < this.reach, "tail stays attached");
    }
    this.high = Math.max(this.high, cat.z);
  }
  report(name, extra = "") {
    console.log(
      `${name}: closest wall ${this.gap.toFixed(3)}, visitor ${this.near.toFixed(3)}, slip ${(this.slip * 1000).toFixed(4)} mm, tail above snow ${this.sink.toFixed(3)}, ` +
        `tail to hoodie ${this.inside.toFixed(3)}, top speed ${this.jump.toFixed(2)}, ${this.steps} steps, ${this.length.toFixed(0)} m ${extra}`,
    );
  }
}
const visitor = (W, x, y, yaw = 0) => ({ x, y, yaw, z: W.level.smooth(x, y) + 1.595 });
// A visitor who strolls or runs along level.route, exactly like the walking controls do.
function wander(W, hero, R, speed) {
  let path = [];
  return (dt) => {
    if (!path.length) {
      const p = W.CAT_PLACES[Math.floor(R() * W.CAT_PLACES.length)];
      path = W.level.route(hero.x, hero.y, p.x, p.y).slice();
    }
    let left = (typeof speed === "function" ? speed() : speed) * dt;
    while (path.length && left > 0) {
      const dx = path[0][0] - hero.x,
        dy = path[0][1] - hero.y,
        d = Math.hypot(dx, dy);
      if (d > 0.02) hero.yaw += W.nearAngle(Math.atan2(dx, dy) - hero.yaw) * Math.min(1, dt * 5);
      if (d <= left) {
        [hero.x, hero.y] = path.shift();
        left -= d;
      } else {
        const [x, y] = W.level.slide(hero.x, hero.y, (dx / d) * left, (dy / d) * left);
        hero.x = x;
        hero.y = y;
        break;
      }
    }
    hero.z = W.level.smooth(hero.x, hero.y) + 1.595;
  };
}

// Landmarks can be reached both by his planner and by the visitor's.
sections.places = (W) => {
  const cat = new W.StreetCat(W.level, W.source),
    keys = new Set();
  for (const p of W.CAT_PLACES) {
    assert(!keys.has(p.key));
    keys.add(p.key);
    assert(W.level.signed(p.x, p.y) > 0.45 && W.level.height(p.x, p.y) < 0.2, p.key + " is a comfortable spot");
    assert(W.level.route(0.78, -10.1, p.x, p.y).length, p.key + " for the visitor");
    cat.x = p.x;
    cat.y = p.y;
    assert.equal(cat.place(), p.key);
  }
  for (const k of ["fir", "pharmacy", "ozon", "bakery", "boulevard", "cafes", "entrance", "square", "benches"]) assert(keys.has(k), k);
  const paths = new W.CatPaths(W.level);
  let slices = 0,
    most = 0,
    longest = 0,
    worst = 0,
    count = 0;
  for (const a of W.CAT_PLACES)
    for (const b of W.CAT_PLACES) {
      if (a === b) continue;
      let t = performance.now(),
        n = 1;
      assert(paths.begin(a.x, a.y, b.x, b.y), a.key + " " + b.key);
      worst = Math.max(worst, performance.now() - t);
      for (;;) {
        t = performance.now();
        const done = paths.step(700);
        if (count > 20) worst = Math.max(worst, performance.now() - t);
        if (done) break;
        n++;
      }
      assert.equal(paths.stage, "ready", a.key + " " + b.key);
      const p = paths.path;
      assert(Math.hypot(p.at(-2) - b.x, p.at(-1) - b.y) < 0.01);
      let x = a.x,
        y = a.y,
        l = 0;
      for (let i = 0; i < p.length; i += 2) {
        const d = Math.hypot(p[i] - x, p[i + 1] - y),
          m = Math.ceil(d / 0.1);
        for (let k = 0; k <= m; k++) {
          const g = W.level.signed(x + ((p[i] - x) * k) / m, y + ((p[i + 1] - y) * k) / m);
          assert(g > 0.36, `${a.key} ${b.key} ${g}`);
        }
        l += d;
        x = p[i];
        y = p[i + 1];
      }
      longest = Math.max(longest, l);
      slices += n;
      most = Math.max(most, n);
      count++;
    }
  // The background pass ends and closes the grid for the visitor's first long walk too.
  let idle = 0;
  while (paths.warm < 3 && idle++ < 60000) paths.idle(60);
  assert(paths.warm === 3 && W.level.occ.every((v) => v !== -1));
  const zone = paths.zone.reduce((a, v) => a + v, 0);
  assert(zone > 20000);
  console.log(
    `places: ${W.CAT_PLACES.length}, ${count} walks, longest ${longest.toFixed(0)} m, up to ${most} frames per search (${(slices / count).toFixed(1)} on average), worst slice ${worst.toFixed(2)} ms, warm in ${idle} frames, ${zone} cells`,
  );
};

// Ten minutes of his own life, the visitor stands by the tree.
sections.stroll = (W) => {
  const cat = new W.StreetCat(W.level, W.source),
    sky = new W.Weather(),
    hero = visitor(W, 0.78, -10.1),
    watch = new Watch(W, cat),
    acts = {},
    been = new Set();
  let last = null,
    greets = 0;
  cat.onGreet = () => greets++;
  for (let i = 0; i < 600 * 60; i++) {
    sky.update(1 / 60);
    cat.update(1 / 60, hero, sky);
    watch.frame(hero, 1 / 60);
    if (cat.acting && cat.acting !== last) acts[cat.acting] = (acts[cat.acting] || 0) + 1;
    last = cat.acting;
    if (cat.pause > 0 && !cat.path) been.add(cat.place());
    assert.equal(cat.mode, "stroll");
  }
  assert(watch.near >= 0.7 && watch.jump < 1.6);
  assert(been.size >= 5 && watch.length > 180 && greets > 0, "he does get around");
  watch.report("stroll", [...been].join(" ") + " " + JSON.stringify(acts));
};
// The same with a visitor who walks everywhere and keeps getting in the way.
sections.wander = (W) => {
  for (const [seed, speed] of [[5, 2.21], [77, 4.45]]) {
    const cat = new W.StreetCat(W.level, W.source),
      sky = new W.Weather(),
      hero = visitor(W, 0.78, -10.1),
      step = wander(W, hero, W.rng32(seed), speed),
      watch = new Watch(W, cat);
    for (let i = 0; i < 300 * 45; i++) {
      sky.update(1 / 45);
      step(1 / 45);
      cat.update(1 / 45, hero, sky);
      watch.frame(hero, 1 / 45);
    }
    assert(watch.near >= 0.7);
    watch.report("visitor at " + speed);
  }
};
// Keeps company with a walking visitor.
sections.follow = (W) => {
  const cat = new W.StreetCat(W.level, W.source),
    sky = new W.Weather(),
    hero = visitor(W, 0.78, -10.1),
    R = W.rng32(9),
    watch = new Watch(W, cat);
  let still = 0,
    t = 0;
  const step = wander(W, hero, R, () => (still > 0 ? 0 : 2.21));
  cat.follow(hero);
  const far = [];
  let inView = 0;
  for (let i = 0; i < 300 * 60; i++) {
    const dt = 1 / 60;
    t += dt;
    if (t > 24) {
      t = 0;
      still = 6;
    }
    still -= dt;
    step(dt);
    sky.update(dt);
    cat.update(dt, hero, sky);
    if (i > 600) {
      far.push(cat.distanceTo(hero));
      if (Math.abs(W.nearAngle(Math.atan2(cat.x - hero.x, cat.y - hero.y) - hero.yaw)) < 0.95) inView++;
    }
    watch.frame(hero, dt);
    assert.equal(cat.mode, "follow");
  }
  const n = far.length;
  far.sort((a, b) => a - b);
  const share = inView / n;
  watch.report("follow", `median distance ${far[n >> 1].toFixed(2)}, 95% ${far[Math.floor(n * 0.95)].toFixed(2)}, max ${far.at(-1).toFixed(2)}, in view ${(share * 100).toFixed(0)}%`);
  assert(watch.near >= 0.7 && far[n >> 1] < 2.6 && far[Math.floor(n * 0.95)] < 5.5 && far.at(-1) < 16 && share > 0.5);
};
// Keeps up with a running one. Disappears and reappears only behind his back.
sections.chase = (W) => {
  let hops = 0;
  for (const seed of [3, 41]) {
    const cat = new W.StreetCat(W.level, W.source),
      hero = visitor(W, 0.78, -10.1),
      step = wander(W, hero, W.rng32(seed), 4.45),
      watch = new Watch(W, cat);
    cat.follow(hero);
    const far = [];
    const jump = cat.teleport;
    let hidden = true;
    const out = (x, y) =>
      Math.hypot(x - hero.x, y - hero.y) > 35 || Math.abs(W.nearAngle(Math.atan2(x - hero.x, y - hero.y) - hero.yaw)) > 1.6;
    cat.teleport = function (x, y, yaw) {
      hops++;
      hidden = out(this.x, this.y) && out(x, y);
      assert(hidden, "moved in view");
      jump.call(this, x, y, yaw);
      watch.at = [x, y];
      watch.last = [null, null];
    };
    for (let i = 0; i < 120 * 60; i++) {
      step(1 / 60);
      cat.update(1 / 60, hero, null);
      watch.frame(hero, 1 / 60);
      if (i > 300) far.push(cat.distanceTo(hero));
    }
    far.sort((a, b) => a - b);
    watch.report("chase", `median ${far[far.length >> 1].toFixed(2)}, max ${far.at(-1).toFixed(1)}`);
    assert(far[far.length >> 1] < 5 && watch.jump < 9 && watch.near >= 0.7);
    // The visitor picks another place on the map, far away and looking the other way.
    for (const [x, y] of [[-0.17, 44.58], [5.4, -33.8], [-12, 62]]) {
      const [hx, hy] = W.level.point(W.level.findNear(x, y, 5));
      Object.assign(hero, visitor(W, hx, hy, Math.atan2(hx - cat.x, hy - cat.y)));
      const gone = cat.distanceTo(hero),
        before = hops;
      let i = 0;
      for (; i < 60 * 60 && cat.distanceTo(hero) > 4; i++) {
        cat.update(1 / 60, hero, null);
        watch.frame(hero, 1 / 60, false);
      }
      assert(cat.distanceTo(hero) <= 4);
      console.log(`left ${gone.toFixed(0)} m behind: beside the visitor in ${(i / 60).toFixed(1)} s, ${hops - before} relocations`);
      assert(hops > before || gone < 30);
    }
  }
};
sections.orders = (W) => {
  const run = (cat, hero, watch, until, limit = 200) => {
    let i = 0;
    for (; i < limit * 30 && !until(); i++) {
      cat.update(1 / 30, hero, null);
      watch.frame(hero, 1 / 30);
    }
    assert(until(), `did not make it: ${cat.mode} ${cat.x},${cat.y}`);
    return i / 30;
  };
  const times = [];
  for (const v of W.startViews) {
    const cat = new W.StreetCat(W.level, W.source),
      hero = visitor(W, v.x, v.y, (v.yaw * Math.PI) / 180),
      watch = new Watch(W, cat);
    assert(cat.call(hero));
    assert.equal(cat.mode, "call");
    const t = run(cat, hero, watch, () => cat.mode === "near", 60);
    const a = W.nearAngle(Math.atan2(cat.x - hero.x, cat.y - hero.y) - hero.yaw);
    assert(cat.distanceTo(hero) < 3 && Math.abs(a) < 1.2, "stops in front of the visitor");
    run(cat, hero, watch, () => cat.speed === 0 && !cat.acting, 8);
    assert(Math.abs(W.nearAngle(Math.atan2(hero.x - cat.x, hero.y - cat.y) - cat.yaw)) < 0.4, "and looks at him");
    times.push(+t.toFixed(1));
    // The visitor strolls off, calls again and does not stop at once.
    const step = wander(W, hero, W.rng32(Math.round(v.x * 100) + 900), 1.4);
    let n = 0;
    run(cat, hero, watch, () => (step(1 / 30), ++n > 240), 20);
    cat.call(hero);
    n = 0;
    run(cat, hero, watch, () => (++n < 90 && step(1 / 30), n > 90 && cat.mode === "near"), 60);
    assert(cat.distanceTo(hero) < 3.6, `called again, stops ${cat.distanceTo(hero)} m away`);
  }
  console.log("call from the five views:", times.join(", "), "s");
  for (const p of W.CAT_PLACES) {
    const cat = new W.StreetCat(W.level, W.source),
      hero = visitor(W, 0.78, -10.1),
      watch = new Watch(W, cat);
    let told = null;
    cat.goTo(p.x, p.y, { run: true, then: (ok) => (told = ok) });
    assert.equal(cat.mode, "errand");
    run(cat, hero, watch, () => told !== null, 90);
    assert(told === true && Math.hypot(cat.x - p.x, cat.y - p.y) < 0.3 && cat.mode === "stay" && cat.place() === p.key);
  }
  console.log("errands to", W.CAT_PLACES.length, "places arrived");
  // Leads the way. The visitor stops twice and he waits for him.
  for (const key of ["cafes", "ozon", "entrance"]) {
    const p = W.CAT_PLACES.find((q) => q.key === key),
      cat = new W.StreetCat(W.level, W.source),
      hero = visitor(W, 0.78, -10.1),
      watch = new Watch(W, cat);
    let waited = 0,
      most = 0,
      t = 0,
      came = false;
    cat.onArrive = () => (came = true);
    cat.lead(p.x, p.y);
    for (; !came && t < 200; t += 1 / 30) {
      const d = cat.distanceTo(hero);
      const lazy = (t > 8 && t < 22) || (t > 30 && t < 42);
      if (!lazy && d > 2.2) {
        const r = W.level.visible(hero.x, hero.y, cat.x, cat.y, 0.33) ? [[cat.x, cat.y]] : W.level.route(hero.x, hero.y, cat.x, cat.y);
        const a = Math.atan2(r[0][0] - hero.x, r[0][1] - hero.y);
        hero.yaw = a;
        [hero.x, hero.y] = W.level.slide(hero.x, hero.y, (Math.sin(a) * 2.2) / 30, (Math.cos(a) * 2.2) / 30);
      }
      cat.update(1 / 30, hero, null);
      watch.frame(hero, 1 / 30);
      if (cat.waiting) waited += 1 / 30;
      most = Math.max(most, d);
    }
    assert(came && cat.arrived && cat.mode === "near" && Math.hypot(cat.x - p.x, cat.y - p.y) < 1, key);
    assert(waited > 2 && most < 9.5, "waits for the visitor " + waited + " " + most);
    watch.report("lead to " + key, `${t.toFixed(0)} s, waited ${waited.toFixed(0)} s, never further than ${most.toFixed(1)} m`);
  }
};
sections.gestures = (W) => {
  const cat = new W.StreetCat(W.level, W.source),
    sky = new W.Weather(),
    hero = visitor(W, 0.1, 25.5, Math.PI),
    watch = new Watch(W, cat);
  cat.stay();
  cat.teleport(0.1, 21, 0);
  watch.at = [cat.x, cat.y];
  watch.last = [null, null];
  const R = W.rng32(12);
  const run = (s, f = 72) => {
    for (let i = 0; i < s * f; i++) {
      sky.update(1 / f);
      cat.update(1 / f, hero, sky);
      watch.frame(hero, 1 / f);
    }
  };
  let thrown = null,
    fastest = 0;
  cat.onRelease = (x, y, z) => (thrown = { t: cat.act.t, p: [x, y, z] });
  for (const name of Object.keys(W.CAT_ACTS)) {
    run(0.7);
    const at = [cat.x, cat.y],
      length = cat.gesture(name, name === "point" ? [2.4, 24, 1.4] : name === "hit" ? [0.1, 25, 1.5] : null),
      loop = !!W.CAT_ACTS[name].loop;
    assert.equal(cat.acting, name);
    assert.equal(length === Infinity, loop);
    const before = [...cat.hand],
      reach = [];
    let closed = 0,
      n = 0;
    const T = loop ? 18 : length + 0.05;
    for (let i = 0; i < T * 72; i++) {
      const h = [...cat.hand];
      cat.update(1 / 72, hero, sky);
      watch.frame(hero, 1 / 72);
      fastest = Math.max(fastest, Math.hypot(...h.map((v, k) => v - cat.hand[k])) * 72);
      reach.push(cat.hand[2] - cat.z);
      closed += cat.blink > 0.8;
      n++;
    }
    if (loop) {
      assert.equal(cat.acting, name);
      cat.gesture(null);
    }
    assert.equal(cat.acting, null, name + " ends by itself");
    const moved = Math.hypot(cat.x - at[0], cat.y - at[1]);
    assert(name === "dodge" ? moved > 0.25 && moved < 0.8 : moved < 0.12, name + " moved " + moved);
    const top = Math.max(...reach);
    if (["wave", "cheer", "dance", "stretch"].includes(name)) assert(top > 0.88, name + " raises a paw " + top);
    if (name === "pet" || name === "cover") assert(closed / n > 0.75, name + " keeps the eyes shut");
    run(0.9);
    if (name !== "dodge") assert(Math.hypot(...before.map((v, k) => v - cat.hand[k])) < 0.08, name + " returns the paw");
  }
  assert(thrown && Math.abs(thrown.t - cat.release) < 0.03);
  const f = [Math.sin(cat.yaw), Math.cos(cat.yaw)];
  assert((thrown.p[0] - cat.x) * f[0] + (thrown.p[1] - cat.y) * f[1] > 0.1 && thrown.p[2] - cat.z > 0.75, "the ball leaves in front of him " + thrown.p);
  // Interruptions at random moments, on the move as well.
  const names = Object.keys(W.CAT_ACTS);
  cat.follow(hero);
  for (let i = 0; i < 160; i++) {
    if (i % 9 === 0) cat.goTo(R() * 4 - 2, 21 + R() * 20, { run: R() < 0.5 });
    if (i % 13 === 0) cat.mood = ["calm", "happy", "sly", "shy"][i % 4];
    cat.gesture(R() < 0.15 ? null : names[Math.floor(R() * names.length)]);
    cat.talk = R();
    run(0.1 + R() * 0.7, [30, 60, 90, 144][i % 4]);
  }
  watch.report("gestures", `${names.length} kinds, fastest paw ${fastest.toFixed(1)} m/s, release at ${thrown.t.toFixed(2)} s`);
  assert.equal(cat.gesture("nothing"), 0);
  // A beat set from outside (the music) is followed.
  cat.stay();
  cat.gesture("dance");
  cat.beat = 100;
  cat.update(1 / 60, hero, sky);
  assert(Math.abs(cat.beat - 100 - W.CAT_BPM / 3600) < 1e-9);
  // A snowball flies through the place where he is, not where he is not.
  cat.gesture(null);
  run(1);
  const d = Math.hypot(hero.x - cat.x, hero.y - cat.y),
    u = [(cat.x - hero.x) / d, (cat.y - hero.y) / d];
  const hit = cat.hitTest(hero.x, hero.y, cat.z + 0.95, u[0], u[1], 0);
  assert(hit > d - 0.45 && hit < d, "hit at " + hit + " of " + d);
  assert.equal(cat.hitTest(hero.x, hero.y, cat.z + 0.95, -u[0], -u[1], 0), Infinity);
  assert.equal(cat.hitTest(hero.x, hero.y, cat.z + 1.75, u[0], u[1], 0), Infinity);
};
// Any frame rate, sudden turns, wind and relocations.
sections.tail = (W) => {
  for (const f of [144, 90, 60, 30, 15, 1 / 0.15]) {
    const cat = new W.StreetCat(W.level, W.source),
      sky = new W.Weather(),
      hero = visitor(W, 0.78, -10.1),
      watch = new Watch(W, cat),
      R = W.rng32(31),
      dt = 1 / f;
    sky.intensity = 2;
    sky.wind = 3;
    let lag = 0,
      wild = 0;
    for (let i = 0, t = 0; t < 70; i++, t += dt) {
      if (Math.floor(t / 3.5) !== Math.floor((t - dt) / 3.5)) {
        const k = Math.floor(R() * 7);
        if (k === 0) {
          cat.teleport(R() * 4 - 2, 20 + R() * 25, R() * 6);
          watch.at = [cat.x, cat.y];
          watch.last = [null, null];
        } else if (k === 1) cat.gesture("dance");
        else if (k === 2) cat.gesture("hit");
        else {
          cat.gesture(null);
          cat.goTo(cat.x + R() * 14 - 7, cat.y + R() * 24 - 12, { run: k > 3 });
        }
      }
      sky.update(dt);
      cat.update(dt, hero, sky);
      watch.frame(hero, dt);
      const v = cat.tail.V;
      for (let q = 0; q < 24; q += 3) wild = Math.max(wild, Math.hypot(v[q], v[q + 1], v[q + 2]));
      if (Math.abs(cat.w) > 1.5) {
        // In a turn the tip stays behind the base.
        const s = cat.w > 0 ? 1 : -1,
          tip = [cat.tail.D[18], cat.tail.D[19]];
        lag = Math.max(lag, -(tip[0] * Math.cos(cat.yaw) - tip[1] * Math.sin(cat.yaw)) * -s);
      }
    }
    assert(wild < 60 && lag > 0.12);
    watch.report("tail at " + f.toFixed(0) + " fps", `fastest link ${wild.toFixed(1)} rad/s`);
  }
};
sections.timing = (W) => {
  const cat = new W.StreetCat(W.level, W.source),
    sky = new W.Weather(),
    hero = visitor(W, 0.78, -10.1),
    step = wander(W, hero, W.rng32(8), 2.21);
  const all = {};
  const names = ["stroll", "follow", "dance", "stroll"];
  for (let n = 0; n < names.length; n++) {
    const list = [];
    if (names[n] === "follow") cat.follow(hero);
    else if (names[n] === "dance") cat.gesture("dance");
    else {
      cat.gesture(null);
      cat.stroll();
    }
    for (let i = 0; i < 60 * 60; i++) {
      sky.update(1 / 60);
      if (names[n] === "follow") step(1 / 60);
      const t = performance.now();
      cat.update(1 / 60, hero, sky);
      list.push(performance.now() - t);
    }
    // The first run compiles the code.
    const s = list.slice(n ? 0 : 900).sort((a, b) => a - b),
      mean = s.reduce((a, b) => a + b, 0) / s.length;
    all[n + " " + names[n]] = [mean, s[Math.floor(s.length * 0.99)], s.at(-1)].map((v) => +v.toFixed(3));
  }
  console.log("update, ms [mean, 99%, worst]:", JSON.stringify(all));
  for (const k in all) assert(all[k][0] < 0.4 && all[k][2] < 8, k + " is slow " + all[k]);
};
// The visitor keeps walking right into him, also in corners and against walls.
sections.pinch = (W) => {
  const R = W.rng32(55),
    cat = new W.StreetCat(W.level, W.source),
    watch = new Watch(W, cat);
  let fast = 0,
    n = 0;
  for (const p of [...W.CAT_PLACES, { x: 7.9, y: 14 }, { x: -7.9, y: 5 }, { x: 5.9, y: 45 }, { x: -7.2, y: -21.8 }, { x: -5.2, y: 26 }]) {
    const a = R() * 6.28;
    const s = W.level.findNear(p.x + Math.sin(a) * 2, p.y + Math.cos(a) * 2, 3);
    const [hx, hy] = W.level.point(s),
      hero = visitor(W, hx, hy);
    cat.stay();
    cat.teleport(...W.level.point(W.level.findNear(p.x, p.y, 4)), a);
    watch.at = [cat.x, cat.y];
    watch.last = [null, null];
    for (let i = 0; i < 12 * 60; i++) {
      const b = Math.atan2(cat.x - hero.x, cat.y - hero.y) + 0.25 * Math.sin(i * 0.05);
      hero.yaw = b;
      const v = i % 240 < 120 ? 2.21 : 4.45;
      [hero.x, hero.y] = W.level.slide(hero.x, hero.y, (Math.sin(b) * v) / 60, (Math.cos(b) * v) / 60);
      cat.update(1 / 60, hero, null);
      const [x, y] = watch.at;
      watch.frame(hero, 1 / 60, false);
      n++;
      // Only somebody who runs him into a corner on purpose sees such a quick slip past.
      if (Math.hypot(cat.x - x, cat.y - y) > 0.25) fast++;
    }
  }
  watch.report("pinch", `quick slips past the visitor in ${fast} of ${n} frames`);
  assert(watch.near >= 0.7 && fast < n * 0.002);
};

const pick = process.argv.slice(2);
if (pick.length === 1) {
  const t = performance.now();
  sections[pick[0]](world());
  console.log(`${pick[0]} passed in ${((performance.now() - t) / 1000).toFixed(1)} s`);
} else {
  const names = pick.length ? pick : Object.keys(sections);
  let bad = 0,
    left = names.length;
  const queue = [...names];
  const next = () => {
    const name = queue.shift();
    if (!name) return;
    const p = spawn(process.execPath, [__filename, name], { stdio: ["ignore", "pipe", "pipe"] });
    let text = "";
    p.stdout.on("data", (d) => (text += d));
    p.stderr.on("data", (d) => (text += d));
    p.on("close", (code) => {
      if (code) bad++;
      console.log((code ? "FAILED " + name + "\n" : "") + text.trim().split("\n").slice(0, 24).join("\n"));
      if (!--left) {
        console.log(bad ? bad + " sections failed" : "all " + names.length + " sections passed");
        process.exitCode = bad ? 1 : 0;
      } else next();
    });
  };
  for (let i = 0; i < 5; i++) next();
}
