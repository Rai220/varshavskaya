/* Activities with the cat on the real terrain: ballistics, score, hiding places, dance, tour, leaks, interruptions.
 * The cat, his lines and the particles are the real ones, only the sound is a recorder. */
const fs = require("fs"),
  zlib = require("zlib"),
  vm = require("vm"),
  path = require("path"),
  assert = require("assert");
const root = path.join(__dirname, "../.."),
  only = process.argv[2];
const unpack = (name) => {
  const b = zlib.gunzipSync(fs.readFileSync(path.join(root, "assets/live", name))),
    h = b.readUInt32LE(0);
  return [b, h, JSON.parse(b.subarray(4, 4 + h).toString())];
};
const [bytes, h, data] = unpack("streets.bin.gz"),
  [offset, n, w] = data.streams.field,
  D = new Uint8Array(n * w);
for (let x = 0, k = offset + h + 4; x < w; x++) for (let i = x; i < n * w; i += w) D[i] = bytes[k++];
data.fieldBytes = D;
const store = new Map(),
  localStorage = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)) };
const names = "Boulevard,Weather,StreetCat,CatFx,CatTalk,CatPlay,CAT_LINES,CAT_PLACES,PLAY_LINES,PLAY_GOAL,PLAY_TOUR,PlayHideouts,StreetSolids,rng32,nearAngle,TAU";
const M = vm.runInNewContext(
  ["shaders", "weather", "renderer", "navigation", "cat", "cat_fx", "cat_talk", "cat_play"]
    .map((k) => fs.readFileSync(path.join(__dirname, k + ".js"), "utf8"))
    .join("\n") + `;({${names}})`,
  { innerWidth: 1440, innerHeight: 930, console, performance, localStorage, setTimeout, clearTimeout },
);
const { CatFx, CAT_LINES, PLAY_LINES, rng32, nearAngle, TAU } = M,
  level = new M.Boulevard(data),
  solids = new M.StreetSolids(level),
  source = unpack("sberkot.bin")[2];
const report = {},
  cost = { frames: 0, play: 0, all: [] };

/* One street with a player, a cat and a recorder instead of loudspeakers. */
class Stage {
  constructor(seed = 1, { x = 0.78, y = -10.1, yaw = 0, calm = false } = {}) {
    this.R = rng32(seed);
    this.hero = { x, y, z: 0, yaw, pitch: 0, path: [], pace: 1.9 };
    this.eyes();
    this.sky = new M.Weather();
    this.sounds = [];
    this.loops = {};
    this.lines = [];
    this.t = 0;
    this.sound = {
      cat: (kind, o = {}) => {
        this.sounds.push([kind, o]);
        assert(!("x" in o) || Number.isFinite(o.x + o.y + o.z), "sound position " + kind);
        if (kind === "music" || kind === "purr") {
          this.loops[kind] = o.on !== false;
          if (kind === "music") this.beats = this.t;
        }
      },
      beat: () => (this.loops.music ? ((this.t - this.beats) * 116) / 60 : null),
    };
    this.cat = new M.StreetCat(level, source);
    this.fx = new CatFx({ seed: seed + 7, calm });
    this.talk = new M.CatTalk({ cat: this.cat, hero: this.hero, sky: this.sky, random: this.R });
    const say = this.talk.say.bind(this.talk);
    this.talk.say = (key, o) => {
      if (typeof key === "string") assert(CAT_LINES[key], "no such line " + key);
      else assert(key.text);
      this.lines.push(typeof key === "string" ? key : "own");
      return say(key, o);
    };
    const args = { cat: this.cat, hero: this.hero, level, sky: this.sky, sound: this.sound, fx: this.fx, talk: this.talk, notify() {}, random: this.R };
    this.play = new M.CatPlay(args);
    this.play.onChange = (s) => assert(s === null || (s.title && s.text), "empty status");
  }
  eyes() {
    this.hero.z = level.height(this.hero.x, this.hero.y) + 1.6;
  }
  step(dt = 1 / 60) {
    const { hero, cat, play, fx } = this;
    let left = hero.pace * dt;
    while (hero.path.length && left > 0) {
      const [x, y] = hero.path[0],
        d = Math.hypot(x - hero.x, y - hero.y);
      if (d < 0.05) {
        hero.path.shift();
        continue;
      }
      const k = Math.min(1, left / d);
      hero.yaw = Math.atan2(x - hero.x, y - hero.y);
      hero.x += (x - hero.x) * k;
      hero.y += (y - hero.y) * k;
      left -= k * d;
    }
    this.eyes();
    this.t += dt;
    this.sky.update(dt);
    cat.update(dt, hero, this.sky);
    const a = performance.now();
    play.update(dt);
    const b = performance.now();
    this.talk.update(dt);
    const c = performance.now();
    fx.update(dt, level);
    const ms = performance.now() - c + b - a;
    cost.frames++;
    cost.play += ms;
    cost.all.push(ms);
    if (!Number.isFinite(cat.x + cat.y + cat.z + cat.yaw + cat.head[0] + cat.hand[2] + fx.beat + play.splash + play.spin)) throw Error("NaN at " + this.t);
    if (fx.flash && !Object.values(fx.flash).every(Number.isFinite)) throw Error("NaN in a flash");
    if (fx.held && !Number.isFinite(fx.held.x + fx.held.grow)) throw Error("NaN in the paw");
    for (const q of fx.balls) if (q.on && !Number.isFinite(q.x + q.y + q.z)) throw Error("NaN in a ball");
    if (!(fx.beat >= 0 && fx.beat <= 1)) throw Error("beat " + fx.beat);
  }
  run(seconds, each, dt = 1 / 60) {
    for (let i = Math.round(seconds / dt); i-- > 0; ) {
      this.step(dt);
      if (each?.() === true) return true;
    }
    return false;
  }
  look(x, y, z) {
    const u = this.hero;
    u.yaw = Math.atan2(x - u.x, y - u.y);
    u.pitch = Math.atan2(z - u.z, Math.hypot(x - u.x, y - u.y));
  }
  lookAtCat() {
    const { cat } = this;
    this.look(cat.x, cat.y, cat.z + 0.72);
  }
  go(x, y) {
    this.hero.path = level.route(this.hero.x, this.hero.y, x, y);
    return this.hero.path.length > 0;
  }
  near(d = 6) {
    const { hero, cat } = this;
    cat.teleport(hero.x + Math.sin(hero.yaw) * d, hero.y + Math.cos(hero.yaw) * d, hero.yaw + Math.PI);
  }
  // All that a finished or an interrupted activity must leave behind.
  clean(what) {
    const { play, cat, fx, talk } = this;
    assert.equal(play.active, null, what + " active");
    assert.equal(play.status(), null, what + " status");
    assert.equal(fx.held, null, what + " held ball");
    assert.equal(fx.beat, 0, what + " beat");
    assert(!talk.hold, what + " silence");
    assert(!this.loops.music && !this.loops.purr, what + " loops");
    assert(!play.wind && !play.aside && !play.petting, what + " leftovers");
    assert(!cat.gazeAt && !(cat.act && cat.act.def.loop), what + " gesture " + cat.acting);
  }
}
const tests = {
  ballistics() {
    const R = rng32(5);
    let worst = 0;
    for (let i = 0; i < 400; i++) {
      const a = R() * TAU,
        d = 2 + R() * 16,
        from = [0, 0, 40],
        to = [Math.sin(a) * d, Math.cos(a) * d, 40 + (R() - 0.5) * 3],
        fx = new CatFx({ seed: i + 1 });
      // Fast enough for the distance, otherwise there is no such arc.
      fx.throwBall(from, CatFx.aim(from, to, Math.sqrt(9.81 * (d + 3)) + 0.5 + R() * 4), "hero");
      const b = fx.balls.find((q) => q.on),
        dt = [1 / 20, 1 / 30, 1 / 60, 1 / 90][i % 4];
      let near = Infinity;
      for (let k = 0; k < 4 / dt && b.on; k++) {
        const x = b.x,
          y = b.y,
          z = b.z;
        fx.update(dt);
        const l = [b.x - x, b.y - y, b.z - z],
          s = Math.max(0, Math.min(1, ((to[0] - x) * l[0] + (to[1] - y) * l[1] + (to[2] - z) * l[2]) / (l[0] ** 2 + l[1] ** 2 + l[2] ** 2)));
        near = Math.min(near, Math.hypot(x + l[0] * s - to[0], y + l[1] * s - to[1], z + l[2] * s - to[2]));
      }
      worst = Math.max(worst, near);
    }
    // The chord of a coarse frame is a few centimetres away from the arc itself.
    assert(worst < 0.1, "aim error " + worst);
    report.aim = +worst.toFixed(3);
    // Nothing flies through walls, posts or the ground, even at twenty frames a second.
    const fx = new CatFx({ seed: 3 });
    let ends = 0;
    fx.onSplat = (b, x, y, z) => {
      ends++;
      assert(z > level.height(x, y) - 0.12, "under the snow");
      assert(!solids.inside(x, y, z, -0.1), "inside a wall");
    };
    let thrown = 0;
    for (let i = 0; i < 1500; i++) {
      const x = R() * 80 - 40,
        y = R() * 105 - 42;
      if (level.signed(x, y) < 0.4) continue;
      const a = R() * TAU,
        v = 6 + R() * 12;
      if (fx.throwBall([x, y, level.height(x, y) + 1.4], [Math.sin(a) * v, Math.cos(a) * v, R() * 5 - 1], i % 2 ? "hero" : "cat")) thrown++;
      for (let k = 0; k < 160 && fx.flying; k++) fx.update(1 / 20, level);
      assert.equal(fx.flying, 0, "a ball never landed");
    }
    assert(ends >= thrown * 0.97, `only ${ends} of ${thrown} balls left a mark`);
    report.balls = thrown;
  },
  // An honest throw at a cat who does not dodge hits, a wide one does not.
  hits() {
    let hit = 0,
      wide = 0;
    const N = 60;
    for (let i = 0; i < N; i++) {
      const s = new Stage(i + 11, { x: 0.4, y: 15 });
      s.near(3.4 + (i % 10));
      s.cat.stay();
      s.step();
      s.play.willDodge = () => false;
      s.lookAtCat();
      s.hero.yaw += ((i % 3) - 1) * 0.012;
      assert(s.play.throwBall());
      assert(!s.play.throwBall(), "two balls at once");
      s.run(2.2);
      hit += s.play.hits;
      s.play.hits = 0;
      s.play.revenge = 0;
      s.play.unwind();
      s.lookAtCat();
      s.hero.yaw += i % 2 ? 0.5 : -0.5;
      assert(s.play.throwBall());
      s.run(2.2);
      wide += s.play.hits;
    }
    assert(hit >= N * 0.9, `hits ${hit} of ${N}`);
    assert.equal(wide, 0, "a wide throw hit him");
    report.standing = `${hit}/${N}`;
    // The hand of a headset gives a velocity, a hidden cat does not disturb throwing.
    const s = new Stage(4);
    s.near(5);
    s.cat.stay();
    s.step();
    s.play.willDodge = () => false;
    const from = [s.hero.x + 0.2, s.hero.y, s.hero.z - 0.1];
    assert(s.play.throwBall(from, CatFx.aim(from, [s.cat.x, s.cat.y, s.cat.z + 0.7], 9)));
    s.run(1.5);
    assert.equal(s.play.hits, 1, "velocity throw");
    s.cat.enabled = false;
    for (let i = 0; i < 4; i++) {
      assert(s.play.throwBall(), "throw without a cat");
      for (let k = 0; k < 24; k++) s.fx.update(1 / 60, level);
    }
  },
  // He answers a hit on his own, outside of any game, then goes on with his evening.
  revenge() {
    let answered = 0;
    for (let i = 0; i < 12; i++) {
      const s = new Stage(i + 51);
      s.near(6);
      s.cat.stroll();
      s.play.willDodge = () => false;
      s.lookAtCat();
      s.play.throwBall();
      s.run(9);
      if (s.play.hits && s.sounds.filter((q) => q[0] === "throw").length > 1) answered++;
      assert.equal(s.cat.mode, "stroll", "after an answer he is " + s.cat.mode);
      s.clean("revenge");
    }
    assert(answered >= 10, "answered " + answered);
  },
  // Five hits either way. Good throws land about every second time, he is fair to somebody who moves.
  score() {
    let good = 0,
      hit = 0,
      length = 0;
    for (let i = 0; i < 14; i++) {
      const s = new Stage(i + 101);
      s.near(6);
      assert(s.play.start("snowballs"));
      assert(s.talk.hold);
      let wait = 1.5,
        over = null,
        far = 0;
      s.play.throwAtHero = () => false; // only the player throws here
      s.run(160, () => {
        s.lookAtCat();
        far = Math.max(far, s.play.distance);
        if ((wait -= 1 / 60) < 0 && s.cat.acting !== "hit" && s.play.distance < 11 && solids.clear(s.hero.x, s.hero.y, s.hero.z, s.cat.x, s.cat.y, s.cat.z + 0.9, 0.2)) {
          if (s.play.throwBall()) good++;
          wait = 1.7;
        }
        over = s.play.status();
        return over?.over;
      });
      assert(over?.over, "no winner");
      assert.equal(over.score.join(), "5,0");
      length += s.t;
      hit += 5;
      assert.equal(s.play.memory.wins, i + 1);
      assert(s.lines.includes("win.player"));
      s.run(10);
      s.clean("after a victory");
      assert(far < 14, "ran away to " + far);
    }
    report.hitRate = +(hit / good).toFixed(3);
    report.fight = Math.round(length / 14) + " s";
    assert(report.hitRate > 0.4 && report.hitRate < 0.56, "good throws hit " + report.hitRate);
    // A passive player loses, somebody who keeps moving is hit less often.
    const duel = (moving, seed) => {
      const s = new Stage(seed);
      s.near(6);
      s.play.start("snowballs");
      let launches = 0,
        warned = Infinity,
        held = -1;
      const release = s.play.release.bind(s.play);
      s.play.release = (g) => {
        launches++;
        warned = Math.min(warned, s.t - held);
        release(g);
      };
      let k = 1,
        over = null;
      s.run(260, () => {
        if (s.fx.held) {
          if (held < 0) held = s.t;
        } else held = -1;
        s.lookAtCat();
        if (moving && !s.hero.path.length) s.go(0.78 + 2.6 * (k = -k), -10.1);
        over = s.play.status();
        return over?.over;
      });
      if (!moving) {
        assert.equal(over?.score.join(), "0,5", "the cat does not win");
        assert(s.lines.includes("win.cat"));
        s.play.stop();
        s.clean("after a defeat");
      }
      return [launches, over.score[1], warned, s.t];
    };
    const still = [0, 0],
      moves = [0, 0];
    let warn = Infinity;
    for (let i = 0; i < 6; i++)
      for (const [sum, v] of [
        [still, duel(false, 300 + i)],
        [moves, duel(true, 400 + i)],
      ]) {
        sum[0] += v[0];
        sum[1] += v[1];
        warn = Math.min(warn, v[2]);
      }
    report.catStill = +(still[1] / still[0]).toFixed(2);
    report.catMoving = +(moves[1] / moves[0]).toFixed(2);
    report.warning = +warn.toFixed(2);
    assert(warn > 0.9, "throws without a warning");
    assert(report.catStill > 0.5 && report.catStill < 0.97, "standing target " + report.catStill);
    assert(report.catMoving < report.catStill, "a moving target " + report.catMoving);
  },
  // Hiding places for two hundred positions of the player.
  hideouts() {
    const R = rng32(77),
      paths = new M.StreetCat(level, source).paths,
      gone = [];
    // His planner marks closed courtyards in idle moments, a few cells per frame.
    let frames = 0;
    while (paths.warm < 2) paths.idle(60), frames++;
    const spots = new M.PlayHideouts(level, solids, paths);
    spots.find({ x: 0.78, y: -10.1, z: 1.6 }, { x: 0, y: -8 }, R);
    report.plannerWarm = Math.round(frames / 60) + " s";
    let done = 0,
      tails = 0,
      usual = 0,
      sum = 0;
    const t0 = performance.now();
    let slow = 0;
    while (done < 200) {
      const x = R() * 88 - 44,
        y = R() * 113 - 46;
      if (level.signed(x, y) < 0.5 || level.height(x, y) > 0.45 || paths.access(x, y, 0.4) < 0) continue;
      done++;
      const hero = { x, y, z: level.height(x, y) + 1.6, yaw: 0 },
        t = performance.now(),
        s = spots.find(hero, { x: x + 1, y }, R);
      slow = Math.max(slow, performance.now() - t);
      if (!s) {
        gone.push([x.toFixed(1), y.toFixed(1)]);
        continue;
      }
      const d = Math.hypot(s.x - x, s.y - y);
      sum += d;
      assert(d >= 8 && d <= 60, "distance " + d);
      if (d >= 12 && d <= 35) usual++;
      assert(level.signed(s.x, s.y) > 0.4, "inside an obstacle");
      for (const [up, step] of [[0.75, 0.2], [0.75, 0.11]])
        assert(!solids.clear(hero.x, hero.y, hero.z, s.x, s.y, level.height(s.x, s.y) + up, step), "in plain sight");
      if (s.tail.seen) tails++;
      const back = level.route(x, y, s.x, s.y);
      assert(back.length, "the player cannot get there");
    }
    assert(usual >= 140, "usual distance " + usual);
    assert(gone.length === 0, "no place for " + gone.join(" "));
    report.hideouts = { spots: spots.spots.length, failed: gone.length, from12to35: usual, tails, distance: Math.round(sum / (200 - gone.length)), slowest: Math.round(slow) + " ms", all: Math.round(performance.now() - t0) + " ms" };
  },
  // Whole rounds: he runs, hides, meows, the player walks up and finds him. Then he gives up himself.
  hide() {
    let rounds = 0,
      hidden = 0;
    for (let i = 0; i < 10; i++) {
      const at = [[0.78, -10.1], [0.4, 14], [-2, 38], [5.6, -30]][i % 4],
        s = new Stage(500 + i, { x: at[0], y: at[1], yaw: i });
      s.near(1.8);
      s.cat.near();
      assert(s.play.start("hide"));
      s.hero.yaw += Math.PI;
      const counted = s.run(45, () => s.play.game.phase === "seek");
      assert(counted, "never hid");
      const { cat, hero } = s;
      if (!solids.clear(hero.x, hero.y, hero.z, cat.head[0], cat.head[1], cat.head[2], 0.2)) hidden++;
      const d = s.play.distance;
      assert(d > 7, "hid at " + d);
      assert(s.play.game.secret);
      const meows = s.sounds.length;
      s.run(8);
      assert(s.sounds.length > meows, "keeps silent");
      assert(s.play.choose("hint"));
      assert(/метр/.test(s.play.status().text), s.play.status().text);
      if (i % 5 === 4) {
        assert(s.play.choose("giveup"));
        assert(s.run(60, () => s.play.active === null));
      } else {
        assert(s.go(cat.x, cat.y), "no way to him");
        const found = s.run(120, () => s.play.game?.phase === "found");
        assert(found, "was not found");
        assert(s.play.memory.best > 0);
        rounds++;
        assert(s.run(12, () => s.play.active === null));
      }
      s.clean("hide");
    }
    assert(hidden >= 9, "hidden " + hidden);
    assert(JSON.parse(store.get("varshavskaya.sberkot.v1")).best > 0, "the record is not kept");
    report.rounds = rounds;
  },
  dance() {
    for (const calm of [false, true]) {
      const s = new Stage(600, { calm });
      s.near(4);
      s.cat.near();
      assert(s.play.start("dance"));
      s.go(0.9, -7.4);
      s.hero.pace = 1.6;
      assert(s.run(40, () => s.play.game.phase === "dance"), "no music");
      assert(s.loops.music);
      let top = 0,
        low = 1,
        most = 0,
        apart = 0,
        n = 0;
      const lit = [];
      let was = 0;
      s.look(0.66, 60, 40);
      const ended = s.run(60, () => {
        if (s.play.game.phase !== "dance") return true;
        top = Math.max(top, s.fx.beat);
        low = Math.min(low, s.fx.beat);
        most = Math.max(most, s.fx.count);
        if (s.t > s.beats + 4) {
          const e = s.sound.beat() - s.cat.beat;
          apart = Math.max(apart, Math.abs(e));
          n++;
        }
        const f = s.fx.flash,
          l = f ? f.r + f.g + f.b : 0;
        // A rise after a fall is a new flash.
        if (l > was * 1.4 + 0.02 && s.t - (lit.at(-1) ?? -9) > 0.08) lit.push(s.t);
        was = l;
      });
      assert(ended, "endless dance");
      assert(top > 0.9 && low < 0.1, "beat " + low + ".." + top);
      assert(apart < 0.12, "out of step by " + apart);
      const crowd = Math.max(...lit.map((t) => lit.filter((q) => q >= t && q < t + 1).length));
      assert(crowd <= (calm ? 1 : 3), crowd + " flashes a second");
      assert(most <= 4000);
      const booms = s.sounds.filter((q) => q[0] === "boom");
      assert(booms.length >= 24, "booms " + booms.length);
      for (const [, o] of booms) assert(o.delay > 0.08 && o.delay < 0.6, "boom delay " + o.delay);
      assert(s.run(12, () => s.play.active === null));
      s.clean("dance");
      s.run(14);
      assert.equal(s.fx.count, 0, "sparks stay");
      assert(!s.fx.busy && !s.fx.shells.length && !s.fx.events.length && !s.fx.flash, "fireworks leak");
      report[calm ? "danceCalm" : "dance"] = { particles: most, flashes: lit.length, inSecond: crowd, shells: booms.length };
    }
    // A salute alone, asked for while he strolls.
    const s = new Stage(640);
    assert(s.play.choose("salute"));
    s.run(40);
    assert(s.sounds.filter((q) => q[0] === "boom").length >= 13);
    assert(!s.play.show && !s.fx.busy);
  },
  tour() {
    const s = new Stage(700, { x: 2.4, y: -7 });
    s.near(2);
    s.cat.near();
    assert(s.play.start("walk"));
    const seen = new Set();
    let far = 0;
    const done = s.run(420, () => {
      const g = s.play.game;
      if (!g) return true;
      if (g.phase === "tell") seen.add(g.place.key);
      // The player follows the cat, sometimes lags behind.
      if (!s.hero.path.length && s.play.distance > 3.4 && Math.floor(s.t / 20) % 3) {
        const d = s.play.distance;
        s.go(s.cat.x + ((s.hero.x - s.cat.x) * 2) / d, s.cat.y + ((s.hero.y - s.cat.y) * 2) / d);
      }
      far = Math.max(far, s.play.distance);
    });
    assert(done, "the walk never ends");
    assert.deepEqual([...seen].sort(), [...M.PLAY_TOUR].sort());
    for (const k of M.PLAY_TOUR) assert(s.lines.includes("tour." + k), "no story about " + k);
    s.clean("tour");
    report.tour = Math.round(s.t) + " s, lag " + far.toFixed(1) + " m";
    // A lost visitor is left in peace.
    const lost = new Stage(701);
    lost.near(2);
    lost.play.start("walk");
    lost.hero.x = 30;
    lost.hero.y = -20;
    assert(lost.run(140, () => !lost.play.active), "waits for ever");
  },
  petting() {
    const s = new Stage(800);
    s.near(9);
    assert(s.play.choose("pet"));
    assert(s.run(16, () => s.play.petting > 0), "did not come");
    assert(s.loops.purr);
    s.run(2);
    assert.equal(s.cat.acting, "pet");
    assert(s.fx.count > 0, "no hearts");
    s.run(8);
    s.clean("petting");
    // Walking away ends it as well.
    s.near(1.5);
    s.cat.near();
    s.step();
    assert(s.play.pet());
    s.run(0.5);
    s.hero.y -= 1.45;
    s.run(0.5);
    s.hero.y -= 1.45;
    s.run(0.5);
    assert(!s.play.petting && !s.loops.purr);
  },
  asides() {
    // Three circles around him.
    const s = new Stage(900, { x: 0, y: 20 });
    s.near(2);
    s.cat.stay();
    const { x, y } = s.cat;
    let dizzy = false;
    s.run(14, () => {
      const a = s.t * 1.5;
      s.hero.x = x + Math.sin(a) * 1.7;
      s.hero.y = y + Math.cos(a) * 1.7;
      dizzy ||= s.play.aside?.constructor.name === "PlayDizzy";
    });
    assert(dizzy, "never dizzy");
    s.run(5);
    s.clean("dizzy");
    // A quiet visitor gets a snowman or a gentle snowball in front of the boots.
    let men = 0,
      balls = 0;
    for (let i = 0; i < 8; i++) {
      const q = new Stage(920 + i);
      q.near(4.5);
      q.cat.stay();
      q.run(100, () => {
        q.cat.hold = true;
        if (q.cat.mode === "stroll") q.cat.stay();
      }, 1 / 30);
      assert.equal(q.play.splash, 0, "a gentle throw hit the player");
      men += q.fx.props.length;
      balls += q.sounds.filter((k) => k[0] === "throw").length;
      if (q.fx.props.length) {
        const p = q.fx.props[0];
        q.hero.x = p.x;
        q.hero.y = p.y;
        q.step();
        assert.equal(q.fx.props.length, 0, "the snowman is immortal");
      }
    }
    assert(men > 1 && balls > 1, `snowmen ${men}, snowballs ${balls}`);
    report.asides = { men, balls };
  },
  // Any activity can be dropped at any moment, he always goes back to his stroll.
  interruptions() {
    let n = 0;
    for (const name of ["snowballs", "hide", "dance", "walk", "salute", "pet", "snowman", "dizzy", "revenge"])
      for (const after of [0, 0.02, 0.4, 1.1, 2.7, 6.3, 12.4, 21, 47]) {
        const s = new Stage(1000 + n++);
        s.near(1.7);
        s.cat.stroll();
        if (name === "pet") s.play.pet();
        else if (name === "revenge") {
          s.near(6);
          s.play.throwAtHero();
        } else if (name === "snowman" || name === "dizzy") {
          s.play.stillness = s.play.t = 1000;
          s.play.quietUntil = 0;
          if (name === "dizzy") s.play.spin = 30;
        } else assert(s.play.start(name));
        let shift = 0;
        s.run(after, () => {
          if (name === "snowballs" && s.t > shift) {
            shift = s.t + 0.9;
            s.lookAtCat();
            s.play.throwBall();
          }
        });
        s.play.stop();
        s.clean(name + " after " + after);
        // After a petting that is long over he simply keeps company.
        if (name !== "pet" || after < 4) assert.equal(s.cat.mode, "stroll", name + " after " + after);
        const { x, y } = s.cat;
        let gone = 0;
        s.hero.x = 20;
        s.hero.y = -20;
        s.run(
          22,
          () => {
            gone = Math.max(gone, Math.hypot(s.cat.x - x, s.cat.y - y));
            return gone > 1.2;
          },
          1 / 30,
        );
        assert(gone > 1.2, name + " after " + after + " he stands still");
        assert.equal(s.play.active, null);
      }
    // One game replaces another without leftovers.
    const s = new Stage(1300);
    s.near(2);
    for (let i = 0; i < 24; i++) {
      s.play.start(["dance", "hide", "snowballs", "walk"][(i * 7) % 4]);
      s.run(s.R() * 4);
      if (s.R() < 0.3) s.play.throwBall();
      const list = s.play.options();
      assert(list.length > 1 && list.length <= 6, "menu of " + list.length);
      assert.equal(new Set(list.map((o) => o.id)).size, list.length);
      for (const o of list) assert(o.label && o.label.length < 24 && typeof o.hint === "string");
    }
    s.play.stop();
    s.clean("a chain of games");
    s.run(16);
    assert(!s.fx.busy && !s.fx.count, "particles stay");
    report.stops = n;
  },
};
const started = performance.now();
for (const [name, test] of Object.entries(tests)) {
  if (only && only !== name) continue;
  const t = performance.now();
  try {
    test();
  } catch (e) {
    e.message = name + ". " + e.message;
    throw e;
  }
  console.log(name.padEnd(14), Math.round(performance.now() - t) + " ms");
}
cost.all.sort((a, b) => a - b);
const share = (k) => +(cost.all[Math.floor(cost.all.length * k)] || 0).toFixed(3) + " ms";
report.update = { mean: +(cost.play / (cost.frames || 1)).toFixed(4) + " ms", p99: share(0.99), p999: share(0.999), worst: share(0.999999), frames: cost.frames };
console.log(JSON.stringify(report, null, 1));
console.log("all activities are fine,", ((performance.now() - started) / 1000).toFixed(1) + " s");
