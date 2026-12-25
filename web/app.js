{ // The app: three tabs. Plan a mission, watch it, read how it went. The same steps as in the Unity app. The sums are done in worker.js, the picture in sea.js.
  const $ = i => document.getElementById(i), all = q => document.querySelectorAll(q), clock = t => (t / 60 | 0) + ":" + String(t % 60 | 0).padStart(2, "0"), phone = matchMedia("(max-width:820px)"), set = (e, l) => e.replaceChildren(...l.map(([t, v]) => new Option(t, v ?? t)));
  const THINGS = ["", "tyre", "ROV", "bicycle", "wheel", "barrel", "crab pot", "anchor", "mooring block", "pipe", "boat", "boulder", "chain"], LEVELS = ["", "Sketch", "Normal", "Rich", "Full"], RATES = [1, 4, 0], PATHS = ["Lawnmower", "Lawnmower and a cross line", "Crossing loops", "Out and back", "Let the robot choose", "My own"], CHOOSE = 4, OWN = 5;
  const PLANNED = [255, 255, 255, 255], FAINT = [255, 255, 255, 60], TRUE = [255, 255, 255, 255], BELIEVED = [255, 160, 60, 255], WITHOUT = [120, 150, 165, 230], SAME = [110, 225, 255, 210];
  const M = { path: [], height: 4, water: .4, speed: .8, waves: .1, err: 1, seed: 1, choose: false, rate: 4, auv: false, over: 3, dive: [] };   // dive: a depth of its own for a point of the path, or null
  let sea, picture, sheets, worlds = [], local = false, here = null, turn = 0, tab = 0, kind = 0, S, running = false, held = false, side = null, grip = -1, busy = false, chosen = null, heard = [], ping = null, seconds = 0, dirty = true, asked = false, more = false, last = 0, follow = true;
  const work = new Worker("worker.js"), send = (t, o = {}) => work.postMessage({ t, ...o }), say = (t, bad = false) => all(".said").forEach(e => { e.textContent = t; e.classList.toggle("bad", bad); });

  // ---- the tabs
  function show(k) {   // 0 plan and 2 results from above, 1 the mission in 3D
    tab = k; for (let i = 0; i < 3; i++) $("t" + i).setAttribute("aria-selected", i === k); $("plan").hidden = k !== 0; $("results").hidden = k !== 2; $("hear").hidden = $("bar").hidden = k !== 1; $("tags").hidden = !k; $("legend").hidden = k !== 2; document.querySelector("main").classList.toggle("sail", k === 1); if (!sea) return;
    sea.chart = k !== 1; sea.aside = phone.matches ? [0, -.3] : [.38, 0]; sea.only = k; sea.show = k ? .85 : 0; sea.zoom = 28; if (sea.chart) sea.aim = [38, 28, sea.aim[2]]; way(); dirty = true;
  }
  function way() { sea.line("Planned", chosen || M.path, tab ? FAINT : PLANNED, tab ? .05 : .13, !tab); sea.dots("Points", M.choose ? null : M.path, PLANNED, phone.matches ? 1 : .5); dirty = true; }
  for (let i = 0; i < 3; i++) $("t" + i).onclick = () => show(i);

  // ---- seabeds: a list of them, one of them, and new ones from words
  async function list() { const r = await (await fetch("worlds.json", { cache: "no-store" })).json(); local = !!r.local; worlds = r.list; if (r.claude) { claudeNow(r.claude); if (!rosSet) { rosSet = true; rosFill(r.ros, r.rmw); } } document.body.classList.toggle("local", local); set($("worlds"), worlds.map(w => [w.name, w.folder])); making(); }
  const bitmap = async f => createImageBitmap(await (await fetch(f)).blob(), { imageOrientation: "flipY", colorSpaceConversion: "none", premultiplyAlpha: "none" });
  let pictures;
  function open(folder) { halt(); here = worlds.find(w => w.folder === folder) || worlds[0]; if (!here) return $("wait").textContent = "There is no seabed yet. Make the first one."; $("worlds").value = here.folder; $("wait").hidden = false; $("wait").textContent = "Opening " + here.name; pictures = Promise.all(["colour.jpg", "normal.jpg"].map(f => bitmap(here.folder + "/" + f))); pictures.catch(() => { }); send("world", { folder: new URL(here.folder, location).href, turn: ++turn, coarse: phone.matches }); making(); }
  async function world(d) {
    const [colour, bump] = await pictures; if (d.turn !== turn) return; sea.world(d, colour, bump); colour.close(); bump.close(); $("name").textContent = d.info.name; $("wait").hidden = true; sense(d.info.sense); M.height = Math.max(1, d.info.depth - .4); M.water = d.info.murky; $("height").value = M.height; $("water").value = M.water; words();
    if (M.path.length < 2 && !M.choose) route(0); else plan(); show(tab);
  }
  function sense(s) {   // the guidelines: one line, and behind it the reasons
    $("sense").hidden = !s; if (!s) return; const e = (t, x) => Object.assign(document.createElement(t), { textContent: x }), l = document.createElement("ul"), h = $("sense").firstElementChild; $("sense").open = false; h.textContent = s.holds === s.of ? `Makes sense: all ${s.of} guidelines hold` : `${s.holds} of ${s.of} guidelines hold`; h.classList.toggle("bad", s.holds < s.of);
    l.append(...s.rules.filter(q => q.ok).map(q => e("li", q.name))); $("sense").lastElementChild.replaceChildren(...s.rules.filter(q => !q.ok).map(q => Object.assign(e("p", q.name + ": " + q.said), { className: "bad" })), ...s.because.map(t => e("p", t)), e("p", "The guidelines that hold:"), l);
  }
  function making() { $("make").hidden = busy; $("stop").hidden = !busy; for (const i of ["change", "bag", "again", "rosSave"]) $(i).disabled = busy; $("rosGo").disabled = busy && !streaming; $("edit").disabled = busy || !here?.blend; }
  async function ask(what, body) {   // the program on this computer does it and tells how it goes, line by line
    if (busy) return; busy = true; making(); try { const r = await fetch("api/" + what, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }), read = r.body.pipeThrough(new TextDecoderStream()).getReader(); let rest = ""; for (; ;) { const { value, done } = await read.read(); if (done) break; rest += value; let i; while ((i = rest.indexOf("\n")) >= 0) { await told(rest.slice(0, i).trim()); rest = rest.slice(i + 1); } } }
    catch { say("Fondale does not answer. Start it again in the terminal.", true); } busy = false; making();
  }
  async function told(l) { if (l.startsWith("SAY ")) say(l.slice(4)); else if (l.startsWith("FAIL")) { say(l.slice(4).trim(), true); if (/Seabed generation (stopped|: nothing)/.test(l)) $("guide").open = true; } else if (l.includes("pings")) say(l); else if (l.startsWith("DONE ")) { const f = l.slice(5).trim(), n = "worlds/" + f.split(/[\\/]/).pop(); await list(); if (worlds.some(w => w.folder === n)) { say("Ready."); open(n); } else say("Saved in " + f); } }
  const make = change => { const w = $("words").value.trim(); if (!w) return say("Seabed generation: nothing was written. Write a sentence about the ground and what lies on it.", true); say(change ? "Seabed generation: asking Claude to change it" : "Seabed generation: asking Claude"); ask("make", { words: w, detail: +$("detail").value, model: $("model").value, change: change ? here.folder : "" }); };
  $("make").onclick = () => make(false); $("change").onclick = () => make(true); $("stop").onclick = () => fetch("api/stop", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }); $("edit").onclick = () => ask("edit", { folder: here.folder }); $("again").onclick = () => { say("Reading what you changed in Blender"); ask("again", { folder: here.folder }); }; $("detail").oninput = e => $("detailV").textContent = LEVELS[e.target.value]; $("worlds").onchange = e => open(e.target.value);
  let rosSet = false, streaming = false;
  const plain = () => ({ folder: here.folder, sonar: sheets[kind].id, tune: { tilt: S.tilt, r1: S.r1 }, knobs: K(), path: M.path, depth: M.height, waves: M.waves, speed: M.speed, water: M.water, seed: M.seed, auv: M.auv, over: M.over, dive: M.path.map((_, i) => M.dive[i] ?? null) });
  function claudeNow(c) { $("claudeNow").textContent = c.words; $("claudeNow").className = c.kind ? "" : "bad"; all("#claudeKind option")[1].disabled = !c.code; }
  function rosFill(r, rmw) { $("rosDomain").value = r.domain_id; $("rosSpace").value = r.namespace; $("rosPing").value = r.ping_rate; $("rosImu").value = r.imu_rate; $("rosPose").value = r.pose_rate; $("rosTime").value = String(r.time_factor); set($("rosRmw"), [["the one of this computer", ""], ...rmw.map(x => [x, x])]); $("rosRmw").value = r.rmw; $("rosFace").value = r.interface; $("rosLocal").checked = r.localhost_only; $("rosSonar").value = r.topics.sonar; $("rosImuT").value = r.topics.imu; $("rosPoseT").value = r.topics.pose; rosWords(); }
  const rosRead = () => ({ domain_id: +$("rosDomain").value, namespace: $("rosSpace").value.trim(), ping_rate: +$("rosPing").value, imu_rate: +$("rosImu").value, pose_rate: +$("rosPose").value, time_factor: +$("rosTime").value, rmw: $("rosRmw").value, interface: $("rosFace").value.trim(), localhost_only: $("rosLocal").checked, topics: { sonar: $("rosSonar").value.trim(), imu: $("rosImuT").value.trim(), pose: $("rosPoseT").value.trim() } });
  function rosWords() { const r = rosRead(); $("rosNow").textContent = `domain ${r.domain_id}, sonar at ${r.ping_rate} Hz`; }
  all("#rosMore input, #rosMore select").forEach(e => e.oninput = rosWords);
  $("rosGo").onclick = async () => { if (streaming) return fetch("api/stop", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }); if (M.path.length < 2 || M.choose) return say("ROS 2 needs a drawn path.", true); streaming = true; $("rosGo").textContent = "Stop the ROS 2 stream"; say("Starting in ROS 2"); await ask("live", { ...plain(), ros: rosRead() }); streaming = false; $("rosGo").textContent = "Start it in ROS 2"; };
  $("rosSave").onclick = () => { if (M.path.length < 2 || M.choose) return say("A config file needs a drawn path.", true); ask("config", { ...plain(), ros: rosRead() }); };
  all("#guide .try").forEach(b => b.onclick = () => { $("words").value = b.textContent; $("guide").open = false; $("words").focus(); });
  const claudeShape = () => { const k = $("claudeKind").value; $("claudeSecret").hidden = k === "subscription"; $("claudeKeepL").hidden = k !== "key"; };
  $("claudeSet").onclick = () => { $("claudeForm").hidden = !$("claudeForm").hidden; claudeShape(); }; $("claudeKind").onchange = claudeShape;
  $("claudeSave").onclick = async () => { const r = await (await fetch("api/key", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kind: $("claudeKind").value, secret: $("claudeSecret").value, keep: $("claudeKeep").checked }) })).json(); $("claudeSecret").value = ""; $("claudeSaid").textContent = r.words; $("claudeSaid").className = "small" + (r.ok ? "" : " bad"); if (r.claude) claudeNow(r.claude); if (r.ok) setTimeout(() => $("claudeForm").hidden = true, 2500); };
  $("bag").onclick = () => { if (M.path.length < 2 || M.choose) return say("A bag needs a drawn path.", true); say("Writing the bag. This takes a few minutes."); ask("bag", { folder: here.folder, sonar: sheets[kind].id, tune: { tilt: S.tilt, r1: S.r1 }, knobs: K(), path: M.path, depth: M.height, waves: M.waves, speed: M.speed, water: M.water, seed: M.seed, auv: M.auv, over: M.over, dive: M.path.map((_, i) => M.dive[i] ?? null) }); };

  // ---- the sonar and the path
  function choose(i) { kind = i; const q = sheets[i], v = q.set; knobs(); S = Object.fromEntries(["khz", "fov", "vbeam", "tilt", "nb", "nr", "r0", "r1", "hbw", "pulse", "absorb", "snr", "side"].map((k, j) => [k, v[j]])); S.array = q.array; S.driver = q.driver; $("range").min = Math.max(2, v[6] + 1); $("range").max = Math.min(60, q.rmax); $("tilt").value = S.tilt; $("range").value = S.r1; tuned(); const p = +$("paths").value; if (M.path.length && p < 4) route(p); }
  // what can be turned on this sonar: gain, TVG slope, gamma and so on, with the names of its own program. It works while the vehicle sails, too
  const turned = {}, K = () => turned[sheets[kind].id] ??= Object.fromEntries(sheets[kind].knobs.map(q => [q.k, q.v]));
  function knobs() {
    const l = sheets[kind].knobs, e = (t, o, ...c) => { const n = Object.assign(document.createElement(t), o); n.append(...c); return n; }, rows = [];
    for (const q of l) {
      const id = "k_" + q.k, v = e("span", { className: "value" }), on = q.max === 1 && q.step === 1, tell = () => v.textContent = on ? "" : (q.step < 1 ? K()[q.k].toFixed(q.step < .1 ? 2 : 1) : K()[q.k]) + (q.unit ? " " + q.unit : ""); let c;
      if (on) { c = e("button", { id, textContent: K()[q.k] ? "On" : "Off", onclick() { K()[q.k] = 1 - K()[q.k]; c.textContent = K()[q.k] ? "On" : "Off"; c.setAttribute("aria-pressed", !!K()[q.k]); tune(); } }); c.setAttribute("aria-pressed", !!K()[q.k]); }
      else c = e("input", { id, type: "range", min: q.min, max: q.max, step: q.step, value: K()[q.k], oninput() { K()[q.k] = +c.value; tell(); tune(); } });
      tell(); rows.push(e("div", { className: "row" }, e("label", { htmlFor: id, textContent: q.name }), c, v), e("p", { className: "small", textContent: q.say }));
    }
    $("knobs").replaceChildren(...rows, e("button", { className: "quiet", textContent: "As it comes from the maker", onclick() { delete turned[sheets[kind].id]; knobs(); } })); $("turnToo").textContent = "Sonar settings: " + l.slice(0, 3).map(q => q.name).join(", "); tune();
  }
  function tune() { const o = { gain: 0, tvg: 0, gamma: 1, low: 0, bright: 1, assist: 0, smooth: 1, sound: 1 }; for (const q of sheets[kind].knobs) o[q.k] = (K()[q.k] - q.at) * q.per; send("turn", { v: Object.values(o) }); }
  const settings = on => { $("knobs").hidden = !on; $("turn").setAttribute("aria-expanded", on); }; $("turn").onclick = () => settings($("knobs").hidden); $("turnToo").onclick = () => { show(1); settings(true); };
  function tuned() { words(); halt(); send("sonar", { s: S }); still(); }
  function words() { $("tiltV").textContent = S.tilt.toFixed(0) + "°"; $("rangeV").textContent = S.r1.toFixed(1) + " m"; $("heightV").textContent = M.height.toFixed(1) + " m"; $("over").value = M.over; $("overV").textContent = M.over.toFixed(1) + " m"; const w = M.water; $("waterV").textContent = w < .1 ? "clear" : w < .35 ? "hazy" : w < .7 ? "murky" : "very murky"; }
  function ways(k) {   // ways to cover the area, with a gap between the lines that suits the width of the picture
    const g = clamp(Math.round(7.8 * S.r1 * Math.sin(Math.min(rad(S.fov), 2.8) / 2)) / 10, 1.5, 7); if (k < 2) { const p = []; for (let i = 0; i < 5; i++) { const y = 28 + (i - 2) * g; p.push(...(i % 2 ? [[60, y], [14, y]] : [[14, y], [60, y]])); } return k ? [...p, [37, 28 + 2 * g], [37, 28 - 2 * g]] : p; }
    if (k === 2) return Array.from({ length: 33 }, (_, i) => { const t = i / 8 * Math.PI; return [38 + 21 * Math.sin(t / 2 + .6), 28 + 14 * Math.sin(t)]; }); return k === 3 ? [[14, 28 - 8 * g / 7], [58, 28 - 6 * g / 7], [61, 28], [58, 28 + 5 * g / 7], [14, 28 + 3 * g / 7]] : k === CHOOSE ? [[18, 16], [22, 16]] : [];
  }
  function route(k) { $("paths").value = k; M.choose = k === CHOOSE; M.path = ways(k); M.dive = []; plan(); }
  function plan() { halt(); fresh(); way(); if (sea.info) send("plan", { m: M }); }
  function still() { if (running || !sea.info) return; if (asked) { more = true; return; } asked = true; send("still", { m: M, time: $("time").value * seconds }); }   // one question at a time while a slider moves
  // ---- the vehicle: a boat, or an AUV and its dive, seen from the side
  function vehicle(auv) { M.auv = sea.under = auv; $("usv").setAttribute("aria-pressed", !auv); $("auv").setAttribute("aria-pressed", auv); $("diving").hidden = !auv; $("boatOnly").hidden = auv; side = null; plan(); }
  const own = () => M.dive.some(d => d != null), box = () => { const c = $("dive"), w = c.clientWidth, h = c.clientHeight, L = side.line, long = L.at(-1)[0] || 1, deep = 1.06 * Math.max(...L.map(q => Math.max(q[1], q[2]))); return { w, h, X: s => 14 + s / long * (w - 28), Y: d => 14 + d / deep * (h - 22), D: y => (y - 14) / (h - 22) * deep }; }, stop = i => side.line[side.stops[i]];
  function profile() {
    const c = $("dive"), g = c.getContext("2d"), r = devicePixelRatio || 1; if (!M.auv || !c.clientWidth) return; c.width = c.clientWidth * r; c.height = c.clientHeight * r; g.scale(r, r); $("level").hidden = !own(); if (!side || side.stops.length !== M.path.length) return; const { w, h, X, Y } = box(), L = side.line, bed = [...L]; g.font = "600 17px system-ui,sans-serif";
    g.strokeStyle = "#7abec8"; g.lineWidth = 1.5; g.beginPath(); g.moveTo(0, Y(0)); g.lineTo(w, Y(0)); g.stroke(); g.fillStyle = "#6b5b43"; g.beginPath(); g.moveTo(0, h); g.lineTo(0, Y(bed[0][2])); bed.forEach(q => g.lineTo(X(q[0]), Y(q[2]))); g.lineTo(w, Y(bed.at(-1)[2])); g.lineTo(w, h); g.fill();
    g.strokeStyle = "#ffd69e"; g.lineWidth = 2.5; g.beginPath(); if (grip >= 0) M.path.forEach((_, i) => g.lineTo(X(stop(i)[0]), Y(M.dive[i] ?? stop(i)[1]))); else L.forEach(q => g.lineTo(X(q[0]), Y(q[1]))); g.stroke(); if (M.choose) return;
    M.path.forEach((_, i) => { const x = X(stop(i)[0]), y = Y(M.dive[i] ?? stop(i)[1]); g.beginPath(); g.arc(x, y, i === grip ? 9 : 7, 0, 7); g.fillStyle = M.dive[i] != null ? "#e28a34" : "#162830"; g.fill(); g.strokeStyle = "#ffd69e"; g.lineWidth = 2; g.stroke(); }); const i = grip; if (i >= 0) { const x = X(stop(i)[0]), d = M.dive[i] ?? stop(i)[1], t = d.toFixed(1) + " m deep", b = g.measureText(t).width + 14, l = x > w / 2 ? x - 14 - b : x + 14, y = clamp(Y(d) - 13, 2, h - 28); g.fillStyle = "rgba(8,18,23,.9)"; g.fillRect(l, y, b, 26); g.fillStyle = "#fff"; g.fillText(t, l + 7, y + 19); }
  }
  const sink = (i, d) => { while (M.dive.length < M.path.length) M.dive.push(null); M.dive[i] = clamp(Math.round(10 * d) / 10, .3, Math.max(.4, stop(i)[2] - .8)); profile(); }, dv = $("dive");
  dv.onpointerdown = e => { if (side?.stops.length !== M.path.length || M.choose) return; const b = dv.getBoundingClientRect(), { X, Y } = box(), x = e.clientX - b.left, y = e.clientY - b.top; let best = 30; grip = -1; M.path.forEach((_, i) => { const d = Math.hypot(X(stop(i)[0]) - x, .4 * (Y(M.dive[i] ?? stop(i)[1]) - y)); if (d < best) { best = d; grip = i; } }); if (grip < 0) return; dv.setPointerCapture(e.pointerId); profile(); };
  dv.onpointermove = e => { if (grip >= 0 && e.buttons) sink(grip, box().D(e.clientY - dv.getBoundingClientRect().top)); }; dv.onpointerup = dv.onpointercancel = () => { if (grip >= 0) { grip = -1; plan(); } };
  dv.onkeydown = e => { const k = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].indexOf(e.key); if (k < 0 || side?.stops.length !== M.path.length || M.choose) return; e.preventDefault(); if (k < 2) grip = clamp(grip + (k ? 1 : -1), 0, M.path.length - 1); else if (grip >= 0) sink(grip, (M.dive[grip] ?? stop(grip)[1]) + (k === 2 ? -.1 : .1)); profile(); }; dv.onblur = () => { if (grip >= 0) { grip = -1; plan(); } };
  $("usv").onclick = () => vehicle(false); $("auv").onclick = () => vehicle(true); $("level").onclick = () => { M.dive = []; plan(); }; $("over").oninput = e => { M.over = +e.target.value; words(); }; $("over").onchange = plan;

  $("sonars").onchange = e => choose(+e.target.value); $("paths").onchange = e => route(+e.target.value); $("none").onclick = () => route(OWN); $("open").onclick = () => { const h = $("more").hidden = !$("more").hidden; $("open").setAttribute("aria-expanded", !h); if (!h) $("more").scrollIntoView({ block: "nearest" }); };
  $("tilt").oninput = e => { S.tilt = +e.target.value; tuned(); }; $("range").oninput = e => { S.r1 = +e.target.value; tuned(); }; $("height").oninput = e => { M.height = +e.target.value; words(); }; $("height").onchange = plan; $("water").oninput = e => { M.water = +e.target.value; words(); still(); }; $("time").oninput = () => { if (!running) still(); };

  // ---- fingers and mouse on the seabed
  const cv = $("sea"), fingers = new Map(); let hold = -1, moved = false, first;
  const place = e => { const b = cv.getBoundingClientRect(); return sea.pick((e.clientX - b.left) / b.width, (e.clientY - b.top) / b.height); }, near = p => { let b = (sea.half * (phone.matches ? .07 : .035)) ** 2, k = -1; M.path.forEach(([x, y], i) => { const d = (x - p[0]) ** 2 + (y - p[1]) ** 2; if (d < b) { b = d; k = i; } }); return k; };
  cv.onpointerdown = e => { if (!sea?.info) return; cv.setPointerCapture(e.pointerId); fingers.set(e.pointerId, [e.clientX, e.clientY]); if (fingers.size > 1) { hold = -1; moved = true; return; } moved = false; first = [e.clientX, e.clientY]; const p = tab === 0 && !M.choose && !e.button && place(e); hold = p ? near(p) : -1; };
  cv.onpointermove = e => {
    const a = fingers.get(e.pointerId); if (!a) return; const h = cv.clientHeight, b = [e.clientX, e.clientY], dx = (b[0] - a[0]) / h, dy = (b[1] - a[1]) / h; fingers.set(e.pointerId, b); if (Math.hypot(b[0] - first[0], b[1] - first[1]) > (e.pointerType === "touch" ? 7 : 2)) moved = true; if (!moved) return; dirty = true;
    if (fingers.size > 1) { const o = [...fingers].find(([k]) => k !== e.pointerId)[1], d = q => Math.hypot(q[0] - o[0], q[1] - o[1]); sea.nearer(d(a) / Math.max(20, d(b))); sea.drag(dx / 2, dy / 2, true); } else if (hold >= 0) { const p = place(e); if (p) { M.path[hold] = p; way(); } } else { sea.drag(dx, dy, e.shiftKey || e.buttons & 6); follow = false; }
  };
  cv.onpointerup = cv.onpointercancel = e => {
    if (!fingers.delete(e.pointerId) || fingers.size || tab || M.choose || e.button > 0 || e.type === "pointercancel") return; if (hold >= 0) { $("paths").value = OWN; if (!moved) { M.path.splice(hold, 1); M.dive.splice(hold, 1); } hold = -1; plan(); return; }
    const p = !moved && place(e); if (p) { $("paths").value = OWN; M.path.push([clamp(p[0], 2, 74), clamp(p[1], 2, 54)]); plan(); }
  };
  cv.addEventListener("wheel", e => { e.preventDefault(); sea?.nearer(Math.exp(clamp(e.deltaY, -80, 80) * .003)); dirty = true; }, { passive: false }); cv.oncontextmenu = e => e.preventDefault();

  // ---- sailing
  function fresh() { chosen = null; heard = []; ping = null; sea.clear(); for (const n of ["True", "Believed", "Without", "Same"]) sea.line(n); for (const i of ["good", "plain", "places"]) $(i).textContent = "-"; $("found").textContent = "Nothing yet."; dirty = true; }
  function go() { if (!sea.info) return; if (!M.choose && M.path.length < 2) { show(0); return say("Draw a path of at least two points first.", true); } say(""); grip = -1; fresh(); show(1); running = follow = true; button(); sea.far = clamp(sea.far, 9, 14); sea.rise = .42; send("run", { m: M }); }
  // Stop is a pause: the vehicle waits where it is, and Go on sails on from there. Anything that changes the plan ends the mission
  function button(t = "Start") { $("run").textContent = running ? held ? "Go on" : "Stop" : t; $("anew").hidden = !running || !held; $("start").textContent = running && held ? "Go on with the mission" : "Start the mission"; }
  function rest(on) { held = on; send("pace", { hold: on }); button(); if (!on) show(1); }
  function halt() { if (running) send("stop"); running = held = false; button(); }
  const anew = () => { halt(); go(); }; $("start").onclick = () => running && held ? rest(false) : anew(); $("repeat").onclick = $("anew").onclick = anew; $("run").onclick = () => running ? rest(!held) : go(); all("#bar [data-k]").forEach(b => b.onclick = () => { M.rate = RATES[b.dataset.k]; all("#bar [data-k]").forEach(q => q.setAttribute("aria-pressed", q === b)); if (running) send("pace", { rate: M.rate }); });

  const news = {
    world, got(d) { if (here) $("wait").textContent = `Opening ${here.name}, ${(d.got / 1e6).toFixed(0)} MB`; }, vehicle(d) { sea.vehicle(d.name, d.data, d.info); dirty = true; }, fail(d) { say(d.text, true); if (!sea.info) $("wait").textContent = d.text; running = held = false; button(); },
    track(d) { seconds = d.seconds; if (d.dive !== undefined && !running) { side = d.dive; profile(); } if (d.way) { if (running) { chosen = d.way; way(); } } $("length").textContent = M.choose ? "The robot picks its way as it goes." : d.metres ? d.metres.toFixed(0) + " m, " + clock(seconds) + " at sea" : "At least two points make a path."; },
    ping(d) {
      if (d.look) { sea.heard(d, S); picture.draw(d, S); dirty = true; return; } if (d.still) { asked = false; if (more) { more = false; still(); } if (running) return; } ping = d; sea.heard(d, S); picture.draw(d, S); $("above").textContent = d.above.toFixed(1) + " m above the bed, " + (M.auv ? (sea.info.depth - d.z).toFixed(1) + " m deep, " : "") + "heading " + (((90 - d.yaw * 180 / Math.PI) % 360 + 360) % 360).toFixed(0) + "°"; $("clock").textContent = clock(d.time) + " of " + clock(seconds); dirty = true; if (d.still) return;
      $("time").value = seconds ? d.time / seconds : 0; if (d.found) things(d); if (tab === 1 && follow) { const e = d.yaw + Math.PI + .5 - sea.turn; sea.turn += .05 * Math.atan2(Math.sin(e), Math.cos(e)); } if (tab === 1) sea.aim = sea.aim.map((v, i) => v + .06 * ([d.x + 3 * Math.cos(d.yaw), d.y + 3 * Math.sin(d.yaw), M.auv ? Math.max(.4, d.z - 1.2) : .4][i] - v));
    },
    map(d) { if (!running) return; sea.map(d.map); sea.line("True", d.truth, TRUE, .05); sea.line("Without", d.without, WITHOUT, .06); sea.line("Believed", d.believed, BELIEVED, .09); sea.lines("Same", d.same, SAME, .035); $("places").textContent = d.same.length; dirty = true; },
    done(d) { running = held = false; button("Start again"); if (tab === 1) show(2); if (!d.error) return; $("good").textContent = d.error[3].toFixed(2) + " m"; $("plain").textContent = d.error[0].toFixed(2) + " m"; $("places").textContent = d.places + (d.wrong ? ` (${d.wrong} wrong)` : ""); } };
  work.onmessage = ({ data: d }) => news[d.t](d); work.onerror = e => $("wait").textContent = "The sonar engine could not start: " + e.message;

  // things that the finder has heard: hits within 1.2 m of each other are one thing
  function things(d) {
    const c = Math.cos(d.ea), s = Math.sin(d.ea); for (const [u, v, sure, k, share] of d.found) { const x = d.ex + c * u - s * v, y = d.ey + s * u + c * v; let b = null, best = 1.2; for (const q of heard) { const e = Math.hypot(q.x - x, q.y - y); if (e < best) { best = e; b = q; } } if (!b) heard.push(b = { x, y, sure: 0, hits: 0, votes: new Float32Array(13) }); const f = sure / (b.sure + sure); b.x += (x - b.x) * f; b.y += (y - b.y) * f; b.sure += sure; b.hits++; b.votes[k] += sure * share; }
    const n = {}; for (const q of known()) n[THINGS[q.kind]] = (n[THINGS[q.kind]] || 0) + 1; $("found").textContent = Object.entries(n).sort((a, b) => b[1] - a[1]).map(([t, k]) => k + " " + t + (k > 1 ? "s" : "")).join(", ") || "Nothing yet.";
  }
  const known = () => heard.filter(q => q.hits >= 3 && q.sure / q.hits > .5).map(q => ({ ...q, kind: q.votes.indexOf(Math.max(...q.votes.subarray(1)), 1) }));
  function tags() {
    const w = cv.clientWidth, h = cv.clientHeight, p = tab === 1 ? $("hear").getBoundingClientRect() : null, o = cv.getBoundingClientRect(), put = [], t = $("tags"); for (const q of known()) { if (put.length > 40) break; if (tab === 1 && ping && Math.hypot(q.x - ping.x, q.y - ping.y) > 15.8) continue; const a = sea.seen(q.x, q.y, sea.height(q.x, q.y) + .6); if (!a) continue; const x = a[0] * w, y = a[1] * h; if (p && x > p.left - o.left - 90 && x < p.right - o.left && y > p.top - o.top - 26 && y < p.bottom - o.top || put.some(e => Math.abs(e[0] - x) < 74 && Math.abs(e[1] - y) < 26)) continue; const n = THINGS[q.kind]; put.push([x, y, n[0].toUpperCase() + n.slice(1)]); }
    while (t.children.length < put.length) t.append(document.createElement("span")); [...t.children].forEach((e, i) => { const q = put[i]; e.hidden = !q; if (q) { e.textContent = q[2]; e.style.transform = `translate(${q[0].toFixed(1)}px,${q[1].toFixed(1)}px)`; } });
  }
  const calm = matchMedia("(prefers-reduced-motion:reduce)").matches;
  function frame(t) { requestAnimationFrame(frame); if (!dirty && (tab !== 1 || calm || t - last < 33)) return; last = t; dirty = false; sea.draw(calm ? 0 : t / 1000, phone.matches ? 1.6 : 2); if (tab) tags(); }
  addEventListener("resize", () => { dirty = true; picture?.draw(null, S); profile(); });

  (async () => {
    try {
      sea = new Sea(cv); picture = new Picture($("fan")); await list(); send("init", { base: new URL(".", location).href, web: !local }); sheets = (await (await fetch("data/sonars.json")).json()).list; set($("sonars"), sheets.map((q, k) => [q.maker + " " + q.model, k])); set($("paths"), PATHS.map((p, k) => [p, k])); making(); choose(0); show(0); open(worlds[0]?.folder); requestAnimationFrame(frame);
    } catch (e) { $("wait").textContent = String(e.message || e); throw e; }
  })();
}
