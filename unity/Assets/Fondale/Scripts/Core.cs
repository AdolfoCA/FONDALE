// Everything that touches the engine. It knows nothing of Unity, so it can be tested without it. Only one thread at a time may use it.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

namespace Fondale
{
    // what Blender leaves in a world folder, and the list of sonars
    [Serializable] public class ThingInfo { public string name, stuff; public bool heard; public float db, grain, x, y, z, mirror, wave, hollow; public float[] lo, hi; public int v0, nv, t0, nt; }
    [Serializable] public class RuleInfo { public int n; public string name, said; public bool ok; }
    [Serializable] public class SenseInfo { public int holds, of; public string[] because; public RuleInfo[] rules; }   // which of the guidelines the seabed keeps, and why it looks as it does
    [Serializable] public class WorldInfo { public string name, story; public SenseInfo sense; public int nx, ny, step, seed, corners, triangles; public float res, depth, murky, stones_db; public float[] view, faces, weed, gas; public ThingInfo[] things; }
    [Serializable] public class Knob { public string k, name, unit, say; public float min, max, step, v, at, per; }   // what can be turned on a sonar, with its maker's own name; the engine gets (value - at) * per
    [Serializable] public class SonarSheet { public string id, maker, model, url; public float khz, fov, vbeam, beams, bw, rmin, rmax, res; public float[] set, array, driver; public Knob[] knobs; }
    [Serializable] public class SonarList { public SonarSheet[] list; }

    public class World { public string folder; public WorldInfo info; public float[] height, corner; public byte[] colour; public sbyte[] slope; public int[] triangle; }
    public class Sonar { public float[] array, driver; public float khz, fov, vbeam, tilt, r0, r1, hbw, pulse, absorb, snr, side; public int nb, nr; }   // angles in degrees
    public class Mission { public List<float> path = new List<float>(); public float height = 4, water = .4f, speed = .8f, waves = .1f, err = 1; public int seed = 1, drift = 1; public bool choose; public volatile float rate = 4; public volatile bool hold; public bool auv; public float over = 3; public List<float> dive = new List<float>(); }   // hold: the mission waits where it is. dive: a depth of its own for a point of the path, or NaN

    // what the engine reports while it works
    public class TrackNews { public float[] xya, path, dive; public int[] stops; public float seconds, metres; }   // dive: metres along the track, depth of the vehicle and of the bed, for each of its samples; stops: at which of them the points of the path lie
    public class PingNews { public float time, x, y, z, yaw, pitch, roll, ex, ey, ea, metres, above; public byte[] fan; public int nb, nr; public float[] found; public bool still; }
    public class MapNews { public byte[] map; public float[][] tracks; public float[] places, truth; public int views; }   // places: pairs of points that were recognised as the same
    public class DoneNews { public float[] error; public int places, wrong, views; public float seconds, metres; }

    public class Core
    {
        public const float W = 76, H = 56; public const int MapW = 1520, MapH = 1120, Rules = 4, Every = 10;   // the map has 5 cm to a pixel; a ping every 0.2 s
        public World world; public Sonar sonar; public Action<object> tell = _ => { };
        float[] T = new float[0], cum = new float[0]; int nT; List<float> way; List<byte[]> pics = new List<byte[]>(); readonly byte[] map = new byte[MapW * MapH * 4];
        public static readonly string[] Names = { "", "Tyre", "ROV", "Bicycle", "Wheel", "Barrel", "Crab pot", "Anchor", "Mooring block", "Pipe", "Boat", "Boulder", "Chain" };
        public static readonly string[] Turns = { "gain", "tvg", "gamma", "low", "bright", "assist", "smooth", "sound" }; public volatile float[] turn; float[] turned;   // the settings of the sonar, also while it sails: they hold from the next ping on
        void Turned() { var t = turn; if (t == null || t == turned) return; turned = t; Native.sw_set(t[0], t[1], t[2], t[3], t[4], (int)t[5], (int)t[6], t[7]); }
        static readonly float[] Drift = { 0, 0, .27f, .31f, .54f, .62f };   // metres and degrees that the raw track wanders off, on top of the engine's own error

        // ---- a world folder: maps of the bed, and every thing with its corners, colours and triangles
        public static World Read(string folder, WorldInfo info)
        {
            int n = info.nx * info.ny; var w = new World { folder = folder, info = info, height = new float[n], corner = new float[3 * info.corners], colour = new byte[4 * info.corners], slope = new sbyte[4 * info.corners], triangle = new int[3 * info.triangles] };
            var raw = File.ReadAllBytes(Path.Combine(folder, "height.i16")); var h = new short[n]; Buffer.BlockCopy(raw, 0, h, 0, 2 * n); for (int i = 0; i < n; i++) w.height[i] = h[i] * .001f;
            var b = File.ReadAllBytes(Path.Combine(folder, "things.bin")); int o = 12 * info.corners, q = 20 * info.corners; Buffer.BlockCopy(b, 0, w.corner, 0, o); Buffer.BlockCopy(b, o, w.colour, 0, 4 * info.corners); Buffer.BlockCopy(b, 16 * info.corners, w.slope, 0, 4 * info.corners); Buffer.BlockCopy(b, q, w.triangle, 0, 12 * info.triangles); return w;
        }
        public void Load(World w)
        {
            var i = w.info; world = w; Native.sw_world_new(i.nx, i.ny, i.res); Marshal.Copy(w.height, 0, Native.sw_h(), w.height.Length); var mu = File.ReadAllBytes(Path.Combine(w.folder, "echo.u8")); Marshal.Copy(mu, 0, Native.sw_mu(), i.nx * i.ny); Native.sw_stones(i.stones_db, (uint)i.seed); Native.sw_mesh_clear(); int n = i.nx * i.ny; var c = i.faces; if (c != null && c.Length > 4) Native.sw_faces(c[0], c[1], c[2], c[3], c[4]); else Native.sw_faces(0, 0, 0, 0, 1);
            var g = i.weed; for (int k = 0; g != null && k + 6 < g.Length; k += 7) { Native.sw_plant((int)g[k], g[k + 1], g[k + 2], g[k + 3], g[k + 4], g[k + 5], g[k + 6]); if (i.gas != null && k / 7 < i.gas.Length) Native.sw_gas((int)g[k], i.gas[k / 7]); } var leaf = Path.Combine(w.folder, "plants.u8"); if (File.Exists(leaf)) { var p = File.ReadAllBytes(leaf); for (int k = 0; k < 2 && p.Length >= 2 * n; k++) Marshal.Copy(p, k * n, Native.sw_plants(k), n); }
            for (int k = 0; k < i.things.Length; k++) { var t = i.things[k]; if (!t.heard) continue; var v = new float[3 * t.nv]; var f = new int[3 * t.nt]; Array.Copy(w.corner, 3 * t.v0, v, 0, v.Length); Array.Copy(w.triangle, 3 * t.t0, f, 0, f.Length); Native.sw_mesh_skin(t.mirror, t.wave > 0 ? t.wave : .1f); Native.sw_mesh_hollow(t.hollow); Native.sw_mesh(v, f, t.nt, t.db, t.grain, 1, (uint)(i.seed + k)); }
            nT = 0;
        }
        public static float HeightAt(World w, float x, float y) { int i = (int)(x / w.info.res), j = (int)(y / w.info.res); i = Math.Max(0, Math.Min(w.info.nx - 1, i)); j = Math.Max(0, Math.Min(w.info.ny - 1, j)); return w.height[j * w.info.nx + i]; }
        // where a ray meets the bed, in metres east, north and up
        public static bool Hit(World w, double ox, double oy, double oz, double dx, double dy, double dz, out float x, out float y) { x = y = 0; double step = .1; for (double s = 0; s < 260; s += step) { double px = ox + s * dx, py = oy + s * dy, pz = oz + s * dz; if (px > 0 && py > 0 && px < W && py < H && pz <= HeightAt(w, (float)px, (float)py)) { x = (float)px; y = (float)py; return true; } if (pz < -12 && dz < 0) return false; } return false; }

        public void Set(Sonar s) { sonar = s; Native.sw_sonar(s.khz, s.fov, s.vbeam, s.tilt, s.nb, s.nr, s.r0, s.r1, s.hbw, s.pulse, s.absorb, s.snr, s.side); var a = s.array; var off = new float[8]; if (a != null && a.Length > 13) { Array.Copy(a, 6, off, 0, 8); Native.sw_array(a[0], a[1], a[2], a[3], a[4], a[5], off); } else Native.sw_array(0, 0, 0, 0, 0, 0, off); var d = s.driver != null && s.driver.Length > 8 ? s.driver : new float[] { 0, 0, 0, -99, 0, 0, .5f, 0, 0 }; Native.sw_driver(d[0], d[1], d[2], d[5], d[8]); Native.sw_shade(d[6], d[3], d[7], .85f); Native.sw_beam(d.Length > 10 ? d[9] : 0, d.Length > 10 ? d[10] : 2); }
        public void Nets(string folder, float[][] gates) { string[] n = { "imagine", "finder", "painter", "planner" }; for (int k = 0; k < n.Length; k++) { var f = Path.Combine(folder, n[k] + ".bin"); if (!File.Exists(f)) continue; var b = File.ReadAllBytes(f); var u = new ushort[b.Length / 2]; Buffer.BlockCopy(b, 0, u, 0, u.Length * 2); Native.sw_weights(k, u, u.Length); } for (int m = 1; m < Rules && gates != null && m < gates.Length; m++) if (gates[m] != null) Native.sw_gate(m, gates[m]); }

        // ---- the vehicle sails the path once in the engine; everything after that reads its track: time x y z yaw pitch roll, turn, measured pitch, measured roll
        void Sail(List<float> p, Mission m)   // an AUV keeps its height over the bed, or, where points have a depth of their own, goes from depth to depth
        {
            var a = p.ToArray(); int n = a.Length / 2; bool own = false; var z = new float[n]; for (int i = 0; i < n; i++) { bool o = !m.choose && i < m.dive.Count && !float.IsNaN(m.dive[i]); own |= o; z[i] = o ? world.info.depth - m.dive[i] : HeightAt(world, a[2 * i], a[2 * i + 1]) + m.over; } Native.sw_dive(m.auv ? own ? 2 : 1 : 0, m.over, world.info.depth, z, n);
            nT = Native.sw_boat(a, a.Length / 2, m.speed, m.height, m.waves, m.err, (uint)m.seed, 3000); T = Native.Read(Native.sw_track(), nT * 10); cum = new float[nT]; float c = 0; for (int k = 0; k < nT; k++) cum[k] = c += T[k * 10 + 7];
        }
        public void Plan(Mission m)
        {
            if (m.path.Count < 4) { nT = 0; tell(new TrackNews { xya = new float[0], path = m.path.ToArray() }); return; }
            Sail(m.path, m); var o = new List<float>(); float l = 0; for (int k = 0; k < nT; k++) { if (k % 25 == 0) { o.Add(T[k * 10 + 1]); o.Add(T[k * 10 + 2]); o.Add(T[k * 10 + 4]); } if (k > 0) l += Dist(k, k - 1); } var t = new TrackNews { xya = o.ToArray(), seconds = nT * .02f, metres = l, path = m.path.ToArray() }; if (m.auv) Profile(t); tell(t);
        }
        void Profile(TrackNews t)   // the dive seen from the side
        {
            var d = new List<float>(); var xy = new List<float>(); float l = 0; for (int k = 0; k < nT; k++) { if (k > 0) l += Dist(k, k - 1); if (k % 20 != 0 && k != nT - 1) continue; float x = T[k * 10 + 1], y = T[k * 10 + 2]; d.Add(l); d.Add(world.info.depth - T[k * 10 + 3]); d.Add(world.info.depth - HeightAt(world, x, y)); xy.Add(x); xy.Add(y); }
            t.dive = d.ToArray(); t.stops = new int[t.path.Length / 2]; for (int i = 0, from = 0; i < t.stops.Length; i++) { float best = 1e9f; for (int k = from; k < xy.Count / 2; k++) { float x = xy[2 * k] - t.path[2 * i], y = xy[2 * k + 1] - t.path[2 * i + 1], e = (float)Math.Sqrt(x * x + y * y); if (e < best) { best = e; from = k; } else if (best < 1.6f && e > best + 1.5f) break; } t.stops[i] = from; }
        }
        float Dist(int a, int b) { float x = T[a * 10 + 1] - T[b * 10 + 1], y = T[a * 10 + 2] - T[b * 10 + 2]; return (float)Math.Sqrt(x * x + y * y); }
        public void Still(Mission m, float time) { if (nT < 2) return; Turned(); Native.sw_murk(m.water, (uint)m.seed); int k = Math.Min(nT - 1, (int)Math.Round(time / .02 / Every) * Every), o = k * 10; Native.sw_seed((uint)k + 1); Native.sw_time(T[o]); var n = News(Native.sw_ping(T[o + 1], T[o + 2], T[o + 3], T[o + 4], T[o + 5], T[o + 6], 0), o); n.still = true; n.ex = n.x; n.ey = n.y; n.ea = n.yaw; n.above = n.z - HeightAt(world, n.x, n.y); tell(n); }

        PingNews News(IntPtr I, int o) { return new PingNews { time = T[o], x = T[o + 1], y = T[o + 2], z = T[o + 3], yaw = T[o + 4], pitch = T[o + 5], roll = T[o + 6], fan = Fan(I), nb = sonar.nb, nr = sonar.nr / 2 }; }
        byte[] Fan(IntPtr I) { var o = new byte[sonar.nb * (sonar.nr / 2)]; Native.sw_show(I, o, 2); return o; }   // two range cells to one, from 0 to 255

        // ---- a mission: ping, estimate, recognise places, report
        public void Run(Mission m, Func<bool> quit)
        {
            bool live = m.choose; float ax = 14, ay = 12;
            if (live) { way = new List<float> { ax + 4, ay + 4 }; Native.sw_live_begin(ax, ay, 240, 1, 1, 0); } else { Plan(m); if (nT < 2) { tell(new DoneNews()); return; } }
            Native.sw_murk(m.water, (uint)m.seed); Native.sw_drift(Drift[2 * m.drift], Drift[2 * m.drift + 1], (uint)(m.seed % 100000 + 77)); Native.sw_graph_reset(); if (live) { Native.sw_seed((uint)m.seed); Extend(m); } Native.sw_seed((uint)m.seed); Native.sw_slam_reset(T[1], T[2], T[4]);
            pics.Clear(); Array.Clear(map, 0, map.Length); var clock = Stopwatch.StartNew(); double sent = -1, zero = 0; float last = 0, pace = m.rate; int np = 0; float[] fresh = null; var f5 = new float[5 * 24];
            for (int k = 0; k < nT; k += Every)
            {
                while (m.hold && !quit()) { pace = -1; Thread.Sleep(10); } if (quit()) return; if (pace != m.rate) { pace = m.rate; zero = clock.Elapsed.TotalSeconds - (pace > 0 ? T[k * 10] / pace : 0); }   // after a pause or at another speed the clock goes on from here
                while (live) { int e = way.Count; float gx = way[e - 2] - T[k * 10 + 1], gy = way[e - 1] - T[k * 10 + 2]; if (gx * gx + gy * gy >= 2.4f * 2.4f) break; if (!Extend(m)) live = false; }
                int o = k * 10; Turned(); Native.sw_time(T[o]); var I = Native.sw_ping(T[o + 1], T[o + 2], T[o + 3], T[o + 4], T[o + 5], T[o + 6], 0); int made = Native.sw_slam_ping(I, Every * .02f, cum[k] - last, T[o + 8], T[o + 9], T[o + 1], T[o + 2], T[o + 4], T[o]); last = cum[k];
                if (made != 0) Keyframe(Native.sw_nk() - 1, live, false);
                if (np++ % 4 == 2) { int n = Native.sw_find(I, .3f, 1, f5, 24); if (n > 0) { var od = Native.Read(Native.sw_odo(), 8); var g = new float[2]; fresh = new float[7 * n]; for (int i = 0; i < n; i++) { Native.sw_fan2ground(f5[5 * i], f5[5 * i + 1], T[o + 8], T[o + 9], od[4] > 0 ? od[4] : m.height, g); fresh[7 * i] = g[0]; fresh[7 * i + 1] = g[1]; for (int j = 0; j < 3; j++) fresh[7 * i + 2 + j] = f5[5 * i + 2 + j]; fresh[7 * i + 5] = f5[5 * i]; fresh[7 * i + 6] = f5[5 * i + 1]; } } }
                double now = clock.Elapsed.TotalSeconds; if (now - sent > .03 || k + Every >= nT || fresh != null) { var p = Native.Read(Native.sw_pose(), 4); var od = Native.Read(Native.sw_odo(), 8); var n = News(I, o); n.ex = p[0]; n.ey = p[1]; n.ea = p[2]; n.metres = p[3]; n.above = od[4]; n.found = fresh; fresh = null; tell(n); sent = now; }
                if (pace > 0) while (!quit() && !m.hold && m.rate == pace && clock.Elapsed.TotalSeconds - zero < T[o] / pace) Thread.Sleep(2);
            }
            Native.sw_slam_flush(); if (Native.sw_graph_n(0) < Native.sw_nk()) Keyframe(Native.sw_nk() - 1, false, false); for (int r = 1; r < Rules; r++) Native.sw_graph_finish(r); int nk = Native.sw_nk(); if (nk < 1) { tell(new DoneNews()); return; } Keyframe(nk - 1, false, true);
            var K = new float[nk][]; for (int k = 0; k < nk; k++) K[k] = Native.Read(Native.sw_kf(k), 12); var err = new float[Rules]; for (int r = 0; r < Rules; r++) err[r] = Error(Graph(r), K); int nc = Native.sw_graph_nc(3), bad = 0; for (int k = 0; k < nc; k++) if (Native.Read(Native.sw_graph_c(3, k), 14)[12] == 0) bad++;
            tell(new DoneNews { error = err, places = nc, wrong = bad, views = nk, seconds = (float)clock.Elapsed.TotalSeconds, metres = K[nk - 1][7] });
        }
        bool Extend(Mission m) { var p = new float[3]; if (Native.sw_live_next(p) == 0) return false; way.Add(p[0]); way.Add(p[1]); Sail(way, m); tell(new TrackNews { xya = new float[0], seconds = nT * .02f, path = way.ToArray() }); return true; }   // ask the learned planner for the next stretch and sail on
        static float[] Graph(int r) { int n = Native.sw_graph_n(r); return n > 0 ? Native.Read(Native.sw_graph_x(r), 3 * n) : new float[0]; }

        // a new viewpoint: into the graphs, look for places seen before, and draw the map that the robot now believes in
        void Keyframe(int k, bool live, bool again)
        {
            if (!again) { for (int r = 0; r < Rules; r++) Native.sw_graph_add(r, 3, .9f); pics.Add(Picture(k)); }
            var X = new float[Rules][]; for (int r = 0; r < Rules; r++) X[r] = Graph(r); var x = X[3]; int n = x.Length / 3; if (live && n > 0) Native.sw_live_see(k, x[3 * n - 3], x[3 * n - 2], x[3 * n - 1], Native.sw_graph_eff(3));
            Array.Clear(map, 0, map.Length); for (int i = 0; i < n && i < pics.Count; i++) Paint(pics[i], x[3 * i], x[3 * i + 1], x[3 * i + 2]);
            int nc = Native.sw_graph_nc(3); var c = new float[4 * nc]; for (int i = 0; i < nc; i++) { var q = Native.Read(Native.sw_graph_c(3, i), 14); int a = (int)q[0], b = (int)q[1]; if (a >= n || b >= n) continue; c[4 * i] = x[3 * a]; c[4 * i + 1] = x[3 * a + 1]; c[4 * i + 2] = x[3 * b]; c[4 * i + 3] = x[3 * b + 1]; }
            var t = new float[2 * n]; for (int i = 0; i < n; i++) { var q = Native.Read(Native.sw_kf(i), 12); t[2 * i] = q[3]; t[2 * i + 1] = q[4]; } tell(new MapNews { map = (byte[])map.Clone(), tracks = X, places = c, truth = t, views = n });
        }
        static byte[] Picture(int k) { var a = Native.Read(Native.sw_kf_L(k), 4 * 56 * 104); var w = Native.Read(Native.sw_kf_w(k), 4 * 56 * 104); var o = new byte[112 * 208 * 2]; for (int q = 0; q < 4; q++) for (int i = 0; i < 5824; i++) { int x = i / 104 * 2 + (q >> 1), y = i % 104 * 2 + (q & 1), j = (x * 208 + y) * 2; o[j] = (byte)Math.Max(0, Math.Min(255, 105 + a[q * 5824 + i] * 52)); o[j + 1] = (byte)(w[q * 5824 + i] > .3f ? 255 : 0); } return o; }   // 112 cells ahead by 208 across, 10 cm each
        void Paint(byte[] p, float x, float y, float a)
        {
            float c = (float)Math.Cos(a), s = (float)Math.Sin(a), x0 = 1e9f, x1 = -1e9f, y0 = 1e9f, y1 = -1e9f; for (int i = 0; i < 4; i++) { float u = (i & 1) * 11.2f, v = (i >> 1) * 20.8f - 10.4f, X = x + c * u - s * v, Y = y + s * u + c * v; x0 = Math.Min(x0, X); x1 = Math.Max(x1, X); y0 = Math.Min(y0, Y); y1 = Math.Max(y1, Y); }
            int i0 = Math.Max(0, (int)(x0 * 20)), i1 = Math.Min(MapW - 1, (int)(x1 * 20)), j0 = Math.Max(0, (int)(y0 * 20)), j1 = Math.Min(MapH - 1, (int)(y1 * 20));
            for (int j = j0; j <= j1; j++) for (int i = i0; i <= i1; i++) { float dx = (i + .5f) * .05f - x, dy = (j + .5f) * .05f - y, u = (c * dx + s * dy) * 10, v = (-s * dx + c * dy + 10.4f) * 10; int g = (int)u, l = (int)v; if (u < 0 || v < 0 || g >= 112 || l >= 208) continue; int q = (g * 208 + l) * 2; if (p[q + 1] == 0) continue; int o = 4 * (j * MapW + i); bool was = map[o + 3] > 0; map[o] = (byte)(was ? (map[o] + p[q] + 1) / 2 : p[q]); map[o + 3] = 255; }
        }
        // mean distance to the truth after the best rigid fit, the number that the BRINA paper reports
        static float Error(float[] X, float[][] K)
        {
            int n = Math.Min(X.Length / 3, K.Length); if (n < 3) return 0; double ax = 0, ay = 0, bx = 0, by = 0, s = 0, c = 0, m = 0; for (int i = 0; i < n; i++) { ax += X[3 * i]; ay += X[3 * i + 1]; bx += K[i][3]; by += K[i][4]; } ax /= n; ay /= n; bx /= n; by /= n;
            for (int i = 0; i < n; i++) { double u = X[3 * i] - ax, v = X[3 * i + 1] - ay, p = K[i][3] - bx, q = K[i][4] - by; c += u * p + v * q; s += u * q - v * p; } double t = Math.Atan2(s, c), C = Math.Cos(t), S = Math.Sin(t); for (int i = 0; i < n; i++) { double u = X[3 * i] - ax, v = X[3 * i + 1] - ay, p = C * u - S * v + bx - K[i][3], q = S * u + C * v + by - K[i][4]; m += Math.Sqrt(p * p + q * q); } return (float)(m / n);
        }
    }

    // things that the finder has heard: hits within 1.2 m of each other are one thing
    public class Heard
    {
        public class Spot { public float x, y, sure; public int hits; public float[] votes = new float[13]; public int Kind { get { int k = 1; for (int i = 2; i < 13; i++) if (votes[i] > votes[k]) k = i; return k; } } }
        public readonly List<Spot> all = new List<Spot>();
        public void Add(PingNews p) { for (int i = 0; p.found != null && i + 6 < p.found.Length; i += 7) { float u = p.found[i], v = p.found[i + 1], s = p.found[i + 2], c = (float)Math.Cos(p.ea), d = (float)Math.Sin(p.ea), x = p.ex + c * u - d * v, y = p.ey + d * u + c * v; int kind = (int)p.found[i + 3]; Spot b = null; float best = 1.2f; foreach (var q in all) { float e = (float)Math.Sqrt((q.x - x) * (q.x - x) + (q.y - y) * (q.y - y)); if (e < best) { best = e; b = q; } } if (b == null) all.Add(b = new Spot { x = x, y = y }); float f = s / (b.sure + s); b.x += (x - b.x) * f; b.y += (y - b.y) * f; b.sure += s; b.hits++; if (kind > 0 && kind < 13) b.votes[kind] += s * p.found[i + 4]; } }
        public IEnumerable<Spot> Sure { get { foreach (var q in all) if (q.hits >= 3 && q.sure / q.hits > .5f) yield return q; } }
    }

    // ways to cover the area
    public static class Paths
    {
        public static readonly string[] Names = { "Lawnmower", "Lawnmower and a cross line", "Crossing loops", "Out and back", "Let the robot choose", "My own" };
        public static List<float> Make(int k, float gap) { var p = new List<float>(); Action<double, double> a = (x, y) => { p.Add((float)x); p.Add((float)y); };
            if (k <= 1) { for (int i = 0; i < 5; i++) { double y = 28 + (i - 2) * gap; if (i % 2 == 0) { a(14, y); a(60, y); } else { a(60, y); a(14, y); } } if (k == 1) { a(37, 28 + 2 * gap); a(37, 28 - 2 * gap); } }
            else if (k == 2) for (int i = 0; i < 33; i++) { double t = i / 32.0 * 4 * Math.PI; a(38 + 21 * Math.Sin(t / 2 + .6), 28 + 14 * Math.Sin(t)); }
            else if (k == 3) { a(14, 28 - 8 * gap / 7); a(58, 28 - 6 * gap / 7); a(61, 28); a(58, 28 + 5 * gap / 7); a(14, 28 + 3 * gap / 7); } return p; }
        public static float Gap(Sonar s) { return (float)Math.Max(1.5, Math.Min(7, Math.Round(7.8 * s.r1 * Math.Sin(Math.Min(s.fov * Math.PI / 180, 2.8) / 2)) / 10)); }   // metres between lines that suit the width of the picture
    }
}
