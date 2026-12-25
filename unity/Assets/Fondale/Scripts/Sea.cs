// The world as one sees it: the bed, the things on it, the boat, its tracks and the beam of the sonar.
// The engine counts x east, y north and z up. Unity counts x east, y up and z north, so y and z change places here and nowhere else.
using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.Rendering;

namespace Fondale
{
    [Serializable] class BoatInfo { public int corners, triangles; }

    public class Sea
    {
        public readonly Camera cam; public bool chart; public float turn = -2.2f, rise = .42f, far = 15, zoom = 26; public Vector3 aim = new Vector3(38, .4f, 28); public World world; public bool under;   // under: the vehicle is the AUV
       
        readonly Material bed, thing, line, glow, surface, fanMaterial; readonly Texture2D ramp, map; Texture2D colour, bump, fan; readonly Dictionary<string, Mesh> meshes = new Dictionary<string, Mesh>(); readonly GameObject bedObject, thingObject, boat, auv, water; readonly Dictionary<string, GameObject> lines = new Dictionary<string, GameObject>(); public RenderTexture picture;
        public static readonly Color Water = new Color(.07f, .27f, .31f), Back = new Color(.035f, .075f, .095f); static readonly Color32 Dark = new Color32(8, 18, 23, 170);

        public Sea()
        {
            var c = new GameObject("Camera"); cam = c.AddComponent<Camera>(); cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = Water; cam.nearClipPlane = .1f; cam.farClipPlane = 300; cam.fieldOfView = 50; cam.allowHDR = false;
            bed = Load("Seabed"); thing = Load("Thing"); line = Load("Glow"); glow = Load("Glow"); surface = Load("Surface"); fanMaterial = Load("Fan"); glow.SetFloat("_Target", (float)BlendMode.One); line.renderQueue = 3100; glow.renderQueue = 3050;
            ramp = new Texture2D(256, 1, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp }; float[,] s = { { 0, 8, 5, 3 }, { .28f, 62, 30, 12 }, { .55f, 150, 82, 34 }, { .78f, 232, 164, 88 }, { 1, 255, 245, 220 } }; var px = new Color32[256];
            for (int i = 0; i < 256; i++) { float v = i / 255f; int k = 0; while (k < 3 && s[k + 1, 0] < v) k++; float f = (v - s[k, 0]) / (s[k + 1, 0] - s[k, 0]); px[i] = new Color32((byte)(s[k, 1] + f * (s[k + 1, 1] - s[k, 1])), (byte)(s[k, 2] + f * (s[k + 1, 2] - s[k, 2])), (byte)(s[k, 3] + f * (s[k + 1, 3] - s[k, 3])), 255); }
            ramp.SetPixels32(px); ramp.Apply(false); map = new Texture2D(Core.MapW, Core.MapH, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp }; ClearMap(); bed.SetTexture("_Ramp", ramp); bed.SetTexture("_Map", map); fanMaterial.SetTexture("_Ramp", ramp); fanMaterial.SetVector("_Back", Back);
            bedObject = Body("Bed", bed); thingObject = Body("Things", thing); boat = Body("Boat", thing); auv = Body("Auv", thing); water = Body("Surface", surface); picture = new RenderTexture(1240, 760, 0, RenderTextureFormat.ARGB32); picture.Create(); Shader.SetGlobalVector("_Water", Water); Shader.SetGlobalFloat("_Fog", .035f);
            var q = Get("Surface"); q.vertices = new[] { new Vector3(-150, 0, -150), new Vector3(230, 0, -150), new Vector3(230, 0, 210), new Vector3(-150, 0, 210) }; q.triangles = new[] { 0, 1, 2, 0, 2, 3 }; q.bounds = new Bounds(new Vector3(38, 0, 28), new Vector3(400, 2, 400)); Vehicle("Boat"); Vehicle("Auv");
        }
        static Material Load(string n) { var s = Resources.Load<Shader>(n); if (s == null) throw new Exception("the shader " + n + " is missing"); return new Material(s); }
        Mesh Get(string n) { Mesh m; if (!meshes.TryGetValue(n, out m)) { m = new Mesh { name = n, indexFormat = IndexFormat.UInt32 }; m.MarkDynamic(); meshes[n] = m; } return m; }
        GameObject Body(string n, Material m) { var g = new GameObject(n); g.AddComponent<MeshFilter>().sharedMesh = Get(n); var r = g.AddComponent<MeshRenderer>(); r.sharedMaterial = m; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false; return g; }
        static Vector3 At(float x, float y, float z) { return new Vector3(x, z, y); }

        void Vehicle(string name)
        {
            var folder = Application.streamingAssetsPath; var i = JsonUtility.FromJson<BoatInfo>(File.ReadAllText(Path.Combine(folder, name.ToLowerInvariant() + ".json"))); var b = File.ReadAllBytes(Path.Combine(folder, name.ToLowerInvariant() + ".bin")); int n = i.corners; var f = new float[3 * n]; var t = new int[3 * i.triangles]; Buffer.BlockCopy(b, 0, f, 0, 12 * n); Buffer.BlockCopy(b, 20 * n, t, 0, 12 * i.triangles); var v = new Vector3[n]; var u = new Vector3[n]; var c = new Color32[n];
            for (int k = 0; k < n; k++) { v[k] = new Vector3(-f[3 * k + 1], f[3 * k + 2], f[3 * k]); u[k] = new Vector3(-(sbyte)b[16 * n + 4 * k + 1], (sbyte)b[16 * n + 4 * k + 2], (sbyte)b[16 * n + 4 * k]) / 127f; c[k] = new Color32(b[12 * n + 4 * k], b[12 * n + 4 * k + 1], b[12 * n + 4 * k + 2], 255); }   // ahead is Unity's z, left its minus x
            var m = Get(name); m.vertices = v; m.normals = u; m.colors32 = c; m.triangles = t; m.RecalculateBounds();
        }

        // a new seabed: every fourth cell of the map is a corner here, the finer relief is in the picture of slopes
        public void Show(World w)
        {
            world = w; var i = w.info; int s = Math.Max(1, i.step), nx = i.nx / s, ny = i.ny / s; var v = new Vector3[nx * ny]; var uv = new Vector2[nx * ny]; var t = new int[(nx - 1) * (ny - 1) * 6]; float a = s * i.res;
            for (int y = 0; y < ny; y++) for (int x = 0; x < nx; x++) { float h = 0; for (int q = 0; q < s; q++) for (int p = 0; p < s; p++) h += w.height[(y * s + q) * i.nx + x * s + p]; int k = y * nx + x; v[k] = new Vector3((x + .5f) * a, h / (s * s), (y + .5f) * a); uv[k] = new Vector2((x + .5f) / nx, (y + .5f) / ny); }
            for (int y = 0, k = 0; y < ny - 1; y++) for (int x = 0; x < nx - 1; x++) { int q = y * nx + x; t[k++] = q; t[k++] = q + nx; t[k++] = q + 1; t[k++] = q + 1; t[k++] = q + nx; t[k++] = q + nx + 1; }
            var m = Get("Bed"); m.Clear(); m.vertices = v; m.uv = uv; m.triangles = t; m.RecalculateBounds(); Picture(ref colour, w, "colour.jpg"); Picture(ref bump, w, "normal.jpg"); bed.SetTexture("_Colour", colour); bed.SetTexture("_Bump", bump);
            int n = i.corners; var tv = new Vector3[n]; var tn = new Vector3[n]; var tc = new Color32[n]; for (int k = 0; k < n; k++) { tv[k] = At(w.corner[3 * k], w.corner[3 * k + 1], w.corner[3 * k + 2]); tn[k] = At(w.slope[4 * k], w.slope[4 * k + 1], w.slope[4 * k + 2]) / 127f; tc[k] = new Color32(w.colour[4 * k], w.colour[4 * k + 1], w.colour[4 * k + 2], 255); }
            var f = new int[3 * i.triangles]; foreach (var g in i.things) for (int k = 3 * g.t0; k < 3 * (g.t0 + g.nt); k += 3) { f[k] = w.triangle[k] + g.v0; f[k + 1] = w.triangle[k + 2] + g.v0; f[k + 2] = w.triangle[k + 1] + g.v0; } m = Get("Things"); m.Clear(); if (n > 0) { m.vertices = tv; m.normals = tn; m.colors32 = tc; m.triangles = f; m.RecalculateBounds(); }
            water.transform.position = new Vector3(0, i.depth, 0); Shader.SetGlobalFloat("_Fog", .022f + .05f * i.murky); if (i.view != null && i.view.Length == 4) { far = 13; turn = i.view[3] + Mathf.PI; rise = .38f; aim = At(i.view[0] + 7 * Mathf.Cos(i.view[3]), i.view[1] + 7 * Mathf.Sin(i.view[3]), .3f); }
        }
        static void Picture(ref Texture2D t, World w, string file) { if (t == null) t = new Texture2D(2, 2, TextureFormat.RGBA32, true); t.LoadImage(File.ReadAllBytes(Path.Combine(w.folder, file)), false); t.wrapMode = TextureWrapMode.Clamp; t.filterMode = FilterMode.Trilinear; t.anisoLevel = 8; }

        // ---- what moves
        public void Boat(PingNews p, Sonar s)
        {
            var q = Quaternion.LookRotation(new Vector3(Mathf.Cos(p.yaw), 0, Mathf.Sin(p.yaw)), Vector3.up) * Quaternion.Euler(p.pitch * Mathf.Rad2Deg, 0, -p.roll * Mathf.Rad2Deg); (under ? auv : boat).transform.SetPositionAndRotation(At(p.x, p.y, p.z), q);
            var look = q * Quaternion.Euler(s.tilt, 0, 0); Vector3 ahead = look * Vector3.forward, left = look * Vector3.left, up = look * Vector3.up, o = At(p.x, p.y, p.z); float half = s.fov * .5f * Mathf.Deg2Rad, high = s.vbeam * .5f * Mathf.Deg2Rad;
            if (fan == null || fan.width != p.nr || fan.height != p.nb) { fan = new Texture2D(p.nr, p.nb, TextureFormat.R8, false) { wrapMode = TextureWrapMode.Clamp }; bed.SetTexture("_Fan", fan); } fan.LoadRawTextureData(p.fan); fan.Apply(false);
            bed.SetVector("_SonarX", ahead); bed.SetVector("_SonarY", left); bed.SetVector("_SonarZ", up); bed.SetVector("_SonarAt", o); bed.SetVector("_SonarFan", new Vector4(half, s.r0, s.r1, high)); bed.SetFloat("_Live", 1);
            fanMaterial.SetVector("_Geo", new Vector4(half, s.r0, s.r1, picture.width / (float)picture.height)); Graphics.Blit(fan, picture, fanMaterial); Beam(o, ahead, left, up, half, high, s.r1);
        }
        void Beam(Vector3 o, Vector3 ahead, Vector3 left, Vector3 up, float half, float high, float r)   // the upper and lower face of the cone of sound, down to the bed
        {
            const int N = 36; var v = new List<Vector3>(); var c = new List<Color32>(); var t = new List<int>();
            foreach (float e in new[] { -high, high }) for (int i = 0; i <= N; i++)
                { float b = -half + 2 * half * i / N; var d = ahead * (Mathf.Cos(e) * Mathf.Cos(b)) + left * (Mathf.Cos(e) * Mathf.Sin(b)) + up * Mathf.Sin(e); float l = r; for (float q = .5f; q < r; q += .25f) { var p = o + d * q; if (world != null && p.y < Core.HeightAt(world, p.x, p.z)) { l = q; break; } } if (i < N) { int k = v.Count; t.Add(k); t.Add(k + 1); t.Add(k + 3); } v.Add(o); c.Add(new Color32(20, 42, 47, 255)); v.Add(o + d * l); c.Add(new Color32(3, 10, 12, 255)); }
            Lay("Beam", glow, v, c, t);
        }
        void Lay(string n, Material m, List<Vector3> v, List<Color32> c, List<int> t) { GameObject g; if (!lines.TryGetValue(n, out g)) lines[n] = g = Body(n, m); var q = Get(n); q.Clear(); if (v.Count == 0) return; q.SetVertices(v); q.SetColors(c); q.SetTriangles(t, 0); q.RecalculateBounds(); }

        // a line over the bed: points as x and y one after the other, with step numbers to a point
        public void Line(string n, float[] p, int step, Color32 colour, float wide, bool pairs = false, bool edge = false)   // edge: with a dark line below, to stand out on light ground
        {
            var v = new List<Vector3>(); var c = new List<Color32>(); var t = new List<int>(); int k = p == null ? 0 : p.Length / step;
            foreach (var (tint, w) in edge ? new[] { (Dark, 2.2f * wide), (colour, wide) } : new[] { (colour, wide) }) for (int i = 0; i + 1 < k; i += pairs ? 2 : 1)
            {
                float x0 = p[i * step], y0 = p[i * step + 1], x1 = p[i * step + step], y1 = p[i * step + step + 1], l = Mathf.Sqrt((x1 - x0) * (x1 - x0) + (y1 - y0) * (y1 - y0)); if (l < 1e-4f) continue; int m = Math.Max(1, (int)(l / 1.2f)); float nx = -(y1 - y0) / l * w, ny = (x1 - x0) / l * w;
                for (int j = 0; j <= m; j++) { float f = j / (float)m, x = x0 + f * (x1 - x0), y = y0 + f * (y1 - y0), z = (world == null ? 0 : Core.HeightAt(world, x, y)) + .1f; int b = v.Count; v.Add(At(x + nx, y + ny, z)); v.Add(At(x - nx, y - ny, z)); c.Add(tint); c.Add(tint); if (j < m) { t.Add(b); t.Add(b + 1); t.Add(b + 2); t.Add(b + 1); t.Add(b + 3); t.Add(b + 2); } }
            }
            Lay(n, line, v, c, t);
        }
        public void Dots(string n, float[] p, Color32 colour, float r) { var v = new List<Vector3>(); var c = new List<Color32>(); var t = new List<int>(); foreach (var (tint, w) in new[] { (Dark, 1.35f * r), (colour, r) }) for (int i = 0; p != null && i + 1 < p.Length; i += 2) { float z = (world == null ? 0 : Core.HeightAt(world, p[i], p[i + 1])) + .12f; int b = v.Count; v.Add(At(p[i], p[i + 1], z)); c.Add(tint); for (int k = 0; k < 16; k++) { float a = k * Mathf.PI / 8; v.Add(At(p[i] + w * Mathf.Cos(a), p[i + 1] + w * Mathf.Sin(a), z)); c.Add(tint); t.Add(b); t.Add(b + 1 + k); t.Add(b + 1 + (k + 1) % 16); } } Lay(n, line, v, c, t); }
        public void Map(byte[] rgba) { map.LoadRawTextureData(rgba); map.Apply(false); }
        public void ClearMap() { Map(new byte[Core.MapW * Core.MapH * 4]); }
        public void ShowMap(float a) { bed.SetFloat("_ShowMap", a); }
        public void Quiet() { bed.SetFloat("_Live", 0); boat.SetActive(false); auv.SetActive(false); Lay("Beam", glow, new List<Vector3>(), new List<Color32>(), new List<int>()); }
        public void Wake() { boat.SetActive(!under); auv.SetActive(under); }
        public void Only(int tab) { foreach (var q in lines) if (q.Key != "Beam") q.Value.SetActive(q.Key == "Planned" ? tab < 2 : q.Key == "Points" ? tab == 0 : tab > 0); }   // the plan while planning, the tracks after that

        // ---- the camera
        public void Look()
        {
            cam.orthographic = chart; Shader.SetGlobalFloat("_Sun", chart ? .05f : .55f); line.SetFloat("_Test", (float)(chart ? CompareFunction.Always : CompareFunction.LessEqual)); GameObject b; if (lines.TryGetValue("Beam", out b)) b.SetActive(!chart);   // from above: still light, every line on top, and only the sonar's picture on the ground
            if (chart) { cam.orthographicSize = zoom * Mathf.Max(1, 1.357f / cam.aspect); cam.transform.SetPositionAndRotation(new Vector3(aim.x, 60, aim.z), Quaternion.LookRotation(Vector3.down, Vector3.forward)); Shader.SetGlobalFloat("_Fog", 0); water.SetActive(false); return; }
            water.SetActive(true); Shader.SetGlobalFloat("_Fog", world == null ? .035f : .022f + .05f * world.info.murky); var e = aim + far * new Vector3(Mathf.Cos(rise) * Mathf.Cos(turn), Mathf.Sin(rise), Mathf.Cos(rise) * Mathf.Sin(turn)); if (world != null) e.y = Mathf.Max(e.y, Core.HeightAt(world, e.x, e.z) + .35f); var look = Quaternion.LookRotation(aim - e, Vector3.up); cam.transform.SetPositionAndRotation(e + look * Vector3.right * far * .3f, look);   // a little to the side, so that the boat is beside the sonar's picture and not under it
        }
        public void Drag(Vector2 d, bool slide, float height)   // d in parts of the view's height
        {
            if (chart) { aim.x -= d.x * 2 * cam.orthographicSize; aim.z += d.y * 2 * cam.orthographicSize; }
            else if (slide) { var r = cam.transform.right; var f = Vector3.Cross(r, Vector3.up); aim += (r * -d.x + f * d.y) * far * 1.1f; }
            else { turn -= d.x * 3.2f; rise = Mathf.Clamp(rise + d.y * 2.4f, -.12f, 1.5f); }
            aim.x = Mathf.Clamp(aim.x, 0, Core.W); aim.z = Mathf.Clamp(aim.z, 0, Core.H);
        }
        public void Zoom(float f) { if (chart) zoom = Mathf.Clamp(zoom * f, 3, 40); else far = Mathf.Clamp(far * f, 1.6f, 90); }
        public bool Pick(Vector2 uv, out float x, out float y) { x = y = 0; if (world == null) return false; var r = cam.ViewportPointToRay(new Vector3(uv.x, uv.y, 0)); return Core.Hit(world, r.origin.x, r.origin.z, r.origin.y, r.direction.x, r.direction.z, r.direction.y, out x, out y); }   // place in the view to place on the bed
        public bool Seen(float x, float y, float z, out Vector2 uv) { var p = cam.WorldToViewportPoint(At(x, y, z)); uv = p; return p.z > 0 && p.x > .02f && p.x < .98f && p.y > .03f && p.y < .97f; }
    }
}
