// Everything that touches the sonar engine, away from the page: the same C code as in the Unity app, and the same steps as its Core.cs. Any new wish ends the mission that is on; only a pause or another speed lets it live.
const RULES = 4, EVERY = 10, MW = 1520, MH = 1120, DRIFT = [[0, 0], [.27, .31], [.54, .62]], NETS = ["imagine", "finder", "painter", "planner"], KEYS = ["khz", "fov", "vbeam", "tilt", "nb", "nr", "r0", "r1", "hbw", "pulse", "absorb", "snr", "side"];   // a ping every 0.2 s, a map with 5 cm to a pixel
let x, W, S, T = [], nT = 0, cum, way, pics = [], job = 0, map = new Uint8Array(MW * MH * 2), drawn = 0, five, two, packed, got = 0, held = false, pace = 4, beat = 0, wake = () => { };
const f32 = (p, n) => new Float32Array(x.memory.buffer, p, n), get = (p, n) => f32(p, n).slice(), tell = (t, o = {}, give = []) => postMessage({ t, ...o }, give);
const put = a => { const p = x.malloc(a.byteLength); new Uint8Array(x.memory.buffer, p, a.byteLength).set(new Uint8Array(a.buffer, a.byteOffset, a.byteLength)); return p; }, lend = (a, f) => { const p = put(a), r = f(p); x.free(p); return r; };
const pause = () => new Promise(r => { const c = new MessageChannel(); c.port1.onmessage = r; c.port2.postMessage(0); }), clock = () => performance.now() / 1000;
let line = Promise.resolve(), K = [0, 0, 1, 0, 1, 0, 1, 1], heard = null, said = null;   // one wish after the other. K: what is turned on the sonar, in the order of sw_set; heard: the last echoes and where the vehicle was
onmessage = ({ data: d }) => { if (d.t === "turn") { K = d.v; if (x) { x.sw_set(...K); if (heard) tell("ping", { ...said, ...news(...heard), look: true }); } return; } if (d.t === "pace") { held = d.hold ?? held; pace = d.rate ?? pace; beat++; return wake(); } if (d.t !== "still") wake(); const mine = d.t === "still" ? job : ++job; line = line.then(() => ({ init, world, sonar, plan, still, run, stop() { } })[d.t](d, mine)).catch(e => tell("fail", { text: String(e && e.message || e) })); };

async function init({ base, web }) {
  packed = web;
  const file = async (n, how) => { const r = await fetch(base + n); if (!r.ok) throw Error("The file " + n + " is missing."); return r[how](); }, code = await WebAssembly.compile(await file("sw.wasm", "arrayBuffer")), out = {}; for (const i of WebAssembly.Module.imports(code)) (out[i.module] ??= {})[i.name] = () => 0;
  x = (await WebAssembly.instantiate(code, out)).exports; x._initialize?.(); five = x.malloc(480); two = x.malloc(12);
  const [gates, nets] = await Promise.all([file("data/gates.json", "json"), Promise.all(NETS.map(n => read(base + "data/nets/" + n)))]); nets.forEach((b, k) => lend(b, p => x.sw_weights(k, p, b.byteLength >> 1))); for (let m = 1; m < RULES; m++) lend(new Float32Array(gates["g" + m]), p => x.sw_gate(m, p)); for (const name of ["boat", "auv"]) { const [i, b] = await Promise.all([file(`data/${name}.json`, "json"), read(base + "data/" + name)]); tell("vehicle", { name, info: i, data: b.buffer }, [b.buffer]); }
}
// a file of numbers: as it is from this computer, or packed into text on the web
async function read(name) {
  const r = await fetch(name + (packed ? ".packed.json" : ".bin")); if (!r.ok) throw Error("The file " + name + " is missing."); if (!packed) return new Uint8Array(await r.arrayBuffer());
  const count = new TransformStream({ transform(c, on) { got += c.length; tell("got", { got }); on.enqueue(c); } }), s = atob((await new Response(r.body.pipeThrough(count)).json()).packed), a = new Uint8Array(s.length); for (let i = 0; i < a.length; i++) a[i] = s.charCodeAt(i); return new Uint8Array(await new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream("deflate"))).arrayBuffer());
}

// ---- a seabed that Blender built: maps of the bed, and every thing with its corners, colours and triangles
async function world({ folder, turn, coarse }) {
  const r = await fetch(folder + "/world.json"); if (!r.ok) throw Error("This seabed is not there any more."); const w = await r.json(), n = w.nx * w.ny; let h, mu, b, weed;
  if (packed) { const a = await read(folder + "/bed"); h = new Int16Array(n); for (let j = 0, k = 0; j < w.ny; j++) for (let i = 0, v = 0; i < w.nx; i++, k++) { v += (a[k] | a[n + k] << 8) << 16 >> 16; h[k] = v; } mu = a.subarray(2 * n, 3 * n); weed = a.subarray(3 * n); b = (await read(folder + "/things")).buffer; }   // each height as its step from the one before
  else { const raw = await Promise.all(["height.i16", "echo.u8", "things.bin", "plants.u8"].map(f => fetch(folder + "/" + f).then(r => r.ok ? r.arrayBuffer() : new ArrayBuffer(0)))); h = new Int16Array(raw[0]); mu = new Uint8Array(raw[1]); b = raw[2]; weed = new Uint8Array(raw[3]); }
  got = 0; W = null; nT = 0; x.sw_world_new(w.nx, w.ny, w.res); const H = f32(x.sw_h(), n); for (let i = 0; i < n; i++) H[i] = h[i] * .001; new Uint8Array(x.memory.buffer, x.sw_mu(), n).set(mu.subarray(0, n)); x.sw_stones(w.stones_db, w.seed); x.sw_mesh_clear(); x.sw_faces(...(w.faces || [0, 0, 0, 0, 1])); for (let k = 0, q = w.weed || []; k < q.length; k += 7) { x.sw_plant(...q.slice(k, k + 7)); if (w.gas) x.sw_gas(q[k], w.gas[k / 7]); } if (weed.length >= 2 * n) for (const k of [0, 1]) { const p = x.sw_plants(k); new Uint8Array(x.memory.buffer, p, n).set(weed.subarray(k * n, (k + 1) * n)); }
  const V = new Float32Array(b, 0, 3 * w.corners), F = new Int32Array(b, 20 * w.corners, 3 * w.triangles); w.things.forEach((t, k) => { if (t.heard) x.sw_mesh_skin(t.mirror || 0, t.wave || .1), x.sw_mesh_hollow(t.hollow || 0), lend(V.subarray(3 * t.v0, 3 * (t.v0 + t.nv)), p => lend(F.subarray(3 * t.t0, 3 * (t.t0 + t.nt)), q => x.sw_mesh(p, q, t.nt, t.db, t.grain, 1, w.seed + k))); });
  for (const t of w.things) for (let k = 3 * t.t0; k < 3 * (t.t0 + t.nt); k++) F[k] += t.v0;   // for the picture all corners stand in one row
  const s = w.step * (coarse ? 2 : 1), gx = w.nx / s | 0, gy = w.ny / s | 0, bed = new Float32Array(gx * gy), Z = f32(x.sw_h(), n); for (let j = 0; j < gy; j++) for (let i = 0; i < gx; i++) { let v = 0; for (let q = 0; q < s; q++) for (let p = 0; p < s; p++) v += Z[(j * s + q) * w.nx + i * s + p]; bed[j * gx + i] = v / (s * s); }
  W = w; tell("world", { info: w, folder, turn, bed, gx, gy, things: b }, [bed.buffer, b]);
}
const high = (a, b) => f32(x.sw_h(), W.nx * W.ny)[Math.max(0, Math.min(W.ny - 1, b / W.res | 0)) * W.nx + Math.max(0, Math.min(W.nx - 1, a / W.res | 0))];
function sonar({ s }) { S = s; heard = null; x.sw_set(...K); x.sw_sonar(...KEYS.map(k => s[k])); const a = s.array || Array(14).fill(0); lend(new Float32Array(a.slice(6, 14)), p => x.sw_array(...a.slice(0, 6), p)); const d = s.driver || [0, 0, 0, -99, 0, 0, .5, 0, 0]; x.sw_driver(d[0], d[1], d[2], d[5], d[8]); x.sw_shade(d[6], d[3], d[7], .85); x.sw_beam(d.length > 10 ? d[9] : 0, d.length > 10 ? d[10] : 2); }

// ---- the vehicle sails the path once in the engine; everything after that reads its track: time x y z yaw pitch roll, turn, measured pitch, measured roll
function sail(p, m) {   // an AUV keeps its height over the bed, or, where points have a depth of their own, goes from depth to depth
  const own = !m.choose && m.dive.some(d => d != null); lend(new Float32Array(p.map(([a, b], i) => own && m.dive[i] != null ? W.depth - m.dive[i] : high(a, b) + m.over)), q => x.sw_dive(m.auv ? own ? 2 : 1 : 0, m.over, W.depth, q, p.length));
  nT = lend(new Float32Array(p.flat()), q => x.sw_boat(q, p.length, m.speed, m.height, m.waves, m.err, m.seed, 3000)); T = get(x.sw_track(), nT * 10); cum = new Float32Array(nT); let c = 0; for (let k = 0; k < nT; k++) cum[k] = c += T[k * 10 + 7];
}
function plan({ m }) { if (!W) return; if (m.path.length < 2) { nT = 0; return tell("track", { metres: 0, seconds: 0 }); } sail(m.path, m); let l = 0; for (let k = 1; k < nT; k++) l += Math.hypot(T[k * 10 + 1] - T[k * 10 - 9], T[k * 10 + 2] - T[k * 10 - 8]); tell("track", { metres: l, seconds: nT * .02, dive: m.auv ? profile(m.path) : null }); still({ m, time: 0 }); }
function profile(p) {   // the dive seen from the side: metres along the track, depth of the vehicle, depth of the bed; and where on it the points of the path lie
  const line = []; let l = 0; for (let k = 0; k < nT; k++) { const o = 10 * k; if (k) l += Math.hypot(T[o + 1] - T[o - 9], T[o + 2] - T[o - 8]); if (k % 20 === 0 || k === nT - 1) line.push([l, W.depth - T[o + 3], W.depth - high(T[o + 1], T[o + 2]), T[o + 1], T[o + 2]]); }
  let from = 0; const stops = p.map(([a, b]) => { let best = 1e9, at = from; for (let i = from; i < line.length; i++) { const d = Math.hypot(line[i][3] - a, line[i][4] - b); if (d < best) { best = d; at = i; } else if (best < 1.6 && d > best + 1.5) break; } from = at; return at; }); return { line, stops };
}
function still({ m, time }) { if (!W || nT < 2) return; x.sw_murk(m.water, m.seed); const k = Math.min(nT - 1, Math.round(time / .02 / EVERY) * EVERY), o = k * 10; x.sw_seed(k + 1); x.sw_time(T[o]); const n = news(ping(o), o); send({ ...n, still: true, ex: n.x, ey: n.y, ea: n.yaw, above: n.z - high(n.x, n.y) }); }
const ping = o => x.sw_ping(T[o + 1], T[o + 2], T[o + 3], T[o + 4], T[o + 5], T[o + 6], 0), send = n => { said = n; tell("ping", n, [n.fan.buffer]); };
function news(I, o) {   // two range cells to one, from 0 to 255
  heard = [I, o]; const { nb, nr } = S, h = nr >> 1, q = x.malloc(nb * h); x.sw_show(I, q, 2); const fan = new Uint8Array(x.memory.buffer, q, nb * h).slice(); x.free(q); return { time: T[o], x: T[o + 1], y: T[o + 2], z: T[o + 3], yaw: T[o + 4], pitch: T[o + 5], roll: T[o + 6], fan, nb, nr: h };
}

// ---- a mission: ping, estimate, recognise places, report
async function run({ m }, me) {
  let live = m.choose, last = 0, np = 0, sent = -1, fresh = null; if (!W) return;
  if (live) { way = [[18, 16]]; x.sw_live_begin(14, 12, 240, 1, 1, 0); } else { sail(m.path, m); if (nT < 2) return tell("done"); }
  x.sw_murk(m.water, m.seed); x.sw_drift(...DRIFT[1], m.seed % 100000 + 77); x.sw_graph_reset(); if (live) { x.sw_seed(m.seed); extend(m); } x.sw_seed(m.seed); x.sw_slam_reset(T[1], T[2], T[4]); pics = []; map.fill(0); const t0 = clock(); let tick = t0, zero = t0, seen = beat; held = false; pace = m.rate;
  for (let k = 0; k < nT; k += EVERY) {
    const o = k * 10; while (held && me === job) await new Promise(r => wake = r); if (me !== job) return; if (beat !== seen) { seen = beat; zero = clock() - T[o] / (pace || 1); }   // after a pause or at another speed the clock goes on from here
    while (live) { const e = way.at(-1); if (Math.hypot(e[0] - T[o + 1], e[1] - T[o + 2]) >= 2.4) break; if (!extend(m)) live = false; }
    x.sw_time(T[o]); const I = ping(o), made = x.sw_slam_ping(I, EVERY * .02, cum[k] - last, T[o + 8], T[o + 9], T[o + 1], T[o + 2], T[o + 4], T[o]); last = cum[k]; if (made) keyframe(x.sw_nk() - 1, live);
    if (np++ % 4 === 2) { const n = x.sw_find(I, .3, 1, five, 24); if (n) { const q = get(five, 5 * n), H = f32(x.sw_odo(), 8)[4] || m.height; fresh = []; for (let i = 0; i < n; i++) { x.sw_fan2ground(q[5 * i], q[5 * i + 1], T[o + 8], T[o + 9], H, two); const g = f32(two, 2); fresh.push([g[0], g[1], q[5 * i + 2], q[5 * i + 3], q[5 * i + 4]]); } } }
    const now = clock(); if (now - sent > .03 || k + EVERY >= nT || fresh) { const p = f32(x.sw_pose(), 4); send({ ...news(I, o), ex: p[0], ey: p[1], ea: p[2], above: f32(x.sw_odo(), 8)[4], found: fresh }); fresh = null; sent = now; }
    if (pace) while (me === job && beat === seen && clock() - zero < T[o] / pace - .004) await new Promise(r => setTimeout(r, Math.min(30, 1000 * (T[o] / pace - clock() + zero)))); if (clock() - tick > .024) { await pause(); tick = clock(); }
  }
  x.sw_slam_flush(); if (x.sw_graph_n(0) < x.sw_nk()) keyframe(x.sw_nk() - 1); for (let r = 1; r < RULES; r++) x.sw_graph_finish(r); const n = x.sw_nk(); if (!n) return tell("done"); keyframe(n - 1, false, true);
  const K = Array.from({ length: n }, (_, k) => get(x.sw_kf(k), 12)), nc = x.sw_graph_nc(3); let wrong = 0; for (let k = 0; k < nc; k++) wrong += f32(x.sw_graph_c(3, k), 14)[12] === 0; tell("done", { error: [0, 1, 2, 3].map(r => error(graph(r), K)), places: nc, wrong, seconds: clock() - t0 });
}
function extend(m) { if (!x.sw_live_next(two)) return false; way.push([...f32(two, 2)]); sail(way, m); tell("track", { seconds: nT * .02, way }); return true; }   // ask the learned planner for the next stretch and sail on
const graph = r => get(x.sw_graph_x(r), 3 * x.sw_graph_n(r));

// a new viewpoint: into the graphs, look for places seen before, and draw the map that the robot now believes in
function keyframe(k, live, again) {
  if (!again) { for (let r = 0; r < RULES; r++) x.sw_graph_add(r, 3, .9); pics.push(picture(k)); } const X = [graph(0), graph(3)], g = X[1], n = g.length / 3; if (live && n) x.sw_live_see(k, g[3 * n - 3], g[3 * n - 2], g[3 * n - 1], x.sw_graph_eff(3));
  const all = again || clock() - drawn > .6; if (all) { map.fill(0); drawn = clock(); } for (let i = all ? 0 : n - 1; i < n && i < pics.length; i++) paint(pics[i], g[3 * i], g[3 * i + 1], g[3 * i + 2]);   // all of it now and then, since a place recognised moves the whole map
  const same = []; for (let i = 0; i < x.sw_graph_nc(3); i++) { const [a, b] = f32(x.sw_graph_c(3, i), 14); if (a < n && b < n) same.push([[g[3 * a], g[3 * a + 1]], [g[3 * b], g[3 * b + 1]]]); } const truth = []; for (let i = 0; i < n; i++) { const q = f32(x.sw_kf(i), 12); truth.push([q[3], q[4]]); }
  const m = map.slice(), pts = a => Array.from({ length: a.length / 3 }, (_, i) => [a[3 * i], a[3 * i + 1]]); tell("map", { map: m, without: pts(X[0]), believed: pts(g), truth, same }, [m.buffer]);
}
function picture(k) { const a = f32(x.sw_kf_L(k), 23296), w = f32(x.sw_kf_w(k), 23296), o = new Uint8Array(112 * 208 * 2); for (let q = 0; q < 4; q++) for (let i = 0; i < 5824; i++) { const j = (((i / 104 | 0) * 2 + (q >> 1)) * 208 + i % 104 * 2 + (q & 1)) * 2; o[j] = Math.max(0, Math.min(255, 105 + a[q * 5824 + i] * 52)); o[j + 1] = w[q * 5824 + i] > .3 ? 255 : 0; } return o; }   // 112 cells ahead by 208 across, 10 cm each
function paint(p, X, Y, a) {
  const c = Math.cos(a), s = Math.sin(a), u = [0, 11.2, 0, 11.2], v = [-10.4, -10.4, 10.4, 10.4], xs = u.map((q, i) => X + c * q - s * v[i]), ys = u.map((q, i) => Y + s * q + c * v[i]), i0 = Math.max(0, Math.min(...xs) * 20 | 0), i1 = Math.min(MW - 1, Math.max(...xs) * 20 | 0), j0 = Math.max(0, Math.min(...ys) * 20 | 0), j1 = Math.min(MH - 1, Math.max(...ys) * 20 | 0);
  for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) { const dx = (i + .5) * .05 - X, dy = (j + .5) * .05 - Y, g = (c * dx + s * dy) * 10, l = (c * dy - s * dx + 10.4) * 10; if (g < 0 || l < 0 || g >= 112 || l >= 208) continue; const q = ((g | 0) * 208 + (l | 0)) * 2; if (!p[q + 1]) continue; const o = 2 * (j * MW + i); map[o] = map[o + 1] ? map[o] + p[q] + 1 >> 1 : p[q]; map[o + 1] = 255; }
}
// mean distance to the truth after the best rigid fit, the number that the BRINA paper reports
function error(X, K) {
  const n = Math.min(X.length / 3, K.length); if (n < 3) return 0; let ax = 0, ay = 0, bx = 0, by = 0, s = 0, c = 0, m = 0; for (let i = 0; i < n; i++) { ax += X[3 * i] / n; ay += X[3 * i + 1] / n; bx += K[i][3] / n; by += K[i][4] / n; }
  for (let i = 0; i < n; i++) { const u = X[3 * i] - ax, v = X[3 * i + 1] - ay, p = K[i][3] - bx, q = K[i][4] - by; c += u * p + v * q; s += u * q - v * p; } const t = Math.atan2(s, c), C = Math.cos(t), D = Math.sin(t); for (let i = 0; i < n; i++) { const u = X[3 * i] - ax, v = X[3 * i + 1] - ay; m += Math.hypot(C * u - D * v + bx - K[i][3], D * u + C * v + by - K[i][4]) / n; } return m;
}
