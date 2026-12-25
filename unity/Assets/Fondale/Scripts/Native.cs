// The sonar engine: the same C code that the Python tools and the web page use. It is opened by its path, in the way of each system, so a new build of it needs no import in Unity.
using System;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;

namespace Fondale
{
    static class Native
    {
        [DllImport("libc", EntryPoint = "dlopen")] static extern IntPtr MacOpen(string path, int how);
        [DllImport("libc", EntryPoint = "dlsym")] static extern IntPtr MacFind(IntPtr library, string name);
        [DllImport("libdl.so.2", EntryPoint = "dlopen")] static extern IntPtr LinuxOpen(string path, int how);
        [DllImport("libdl.so.2", EntryPoint = "dlsym")] static extern IntPtr LinuxFind(IntPtr library, string name);
        [DllImport("kernel32", EntryPoint = "LoadLibraryW", CharSet = CharSet.Unicode, ExactSpelling = true)] static extern IntPtr WindowsOpen(string path);
        [DllImport("kernel32", EntryPoint = "GetProcAddress", CharSet = CharSet.Ansi, ExactSpelling = true)] static extern IntPtr WindowsFind(IntPtr library, string name);
        public static readonly bool Windows = RuntimeInformation.IsOSPlatform(OSPlatform.Windows), Mac = RuntimeInformation.IsOSPlatform(OSPlatform.OSX);

        public delegate void V(); public delegate void Vi(int a); public delegate void Vu(uint a); public delegate void Vf(float a); public delegate void Vfu(float a, uint b); public delegate void Vffu(float a, float b, uint c); public delegate void Vfff(float a, float b, float c); public delegate void Vf4(float a, float b, float c, float d); public delegate void Vf5(float a, float b, float c, float d, float e); public delegate void Array(float a, float b, float c, float d, float e, float f, float[] g); public delegate void Plant(int a, float b, float c, float d, float e, float f, float g); public delegate void Va(int a, float[] b); public delegate void Turn(float gain, float tvg, float gamma, float low, float bright, int assist, int smooth, float sound);
        public delegate void Vff(float a, float b); public delegate void Vif(int a, float b); public delegate void Show(IntPtr ping, byte[] picture, int per); public delegate int I(); public delegate int Ii(int a); public delegate int Iiif(int a, int b, float c); public delegate int Ia(float[] a); public delegate IntPtr P(); public delegate IntPtr Pi(int a); public delegate IntPtr Pii(int a, int b); public delegate float Fi(int a);
        public delegate int Mesh(float[] v, int[] t, int n, float db, float grain, int closed, uint seed); public delegate void Sonar(float khz, float fov, float vbeam, float tilt, int nb, int nr, float r0, float r1, float hbw, float pulse, float absorb, float snr, float side); public delegate IntPtr Ping(float x, float y, float z, float yaw, float pitch, float roll, int mode);
        public delegate int Boat(float[] xy, int n, float speed, float depth, float waves, float err, uint seed, float maxt); public delegate void Dive(int how, float keep, float top, float[] z, int n); public delegate int Slam(IntPtr ping, float dt, float dyaw, float pitch, float roll, float tx, float ty, float ta, float t); public delegate IntPtr Weights(int slot, ushort[] half, int n); public delegate int Find(IntPtr ping, float threshold, float scale, float[] found, int most);
        public delegate void Ground(float x, float y, float pitch, float roll, float height, float[] g); public delegate void Live(float x0, float y0, float budget, int gx, int gy, int dir); public delegate void See(int k, float x, float y, float a, float eff);

        // each of these has the name of a function in the C code
        public static Iiif sw_world_new, sw_graph_add; public static P sw_h, sw_mu, sw_track, sw_pose, sw_odo; public static V sw_mesh_clear, sw_slam_flush, sw_graph_reset; public static Vfu sw_stones, sw_murk; public static Vu sw_seed; public static Vf sw_time; public static Vffu sw_drift; public static Vfff sw_slam_reset; public static Va sw_gate; public static Vi sw_graph_finish;
        public static I sw_nk; public static Ii sw_graph_n, sw_graph_nc; public static Vf5 sw_faces; public static Vf5 sw_driver; public static Vf4 sw_shade; public static Show sw_show; public static Turn sw_set; public static Array sw_array; public static Plant sw_plant; public static Vif sw_gas; public static Pi sw_plants, sw_kf, sw_kf_L, sw_kf_w, sw_graph_x; public static Pii sw_graph_c; public static Fi sw_graph_eff; public static Ia sw_live_next;
        public static Mesh sw_mesh; public static Vff sw_mesh_skin, sw_beam; public static Vf sw_mesh_hollow; public static Sonar sw_sonar; public static Ping sw_ping; public static Boat sw_boat; public static Dive sw_dive; public static Slam sw_slam_ping; public static Weights sw_weights; public static Find sw_find; public static Ground sw_fan2ground; public static Live sw_live_begin; public static See sw_live_see;

        public static void Open(string folder)
        {
            var f = Path.Combine(folder, Windows ? "fondale.dll" : Mac ? "libfondale.dylib" : "libfondale.so"); if (!File.Exists(f)) throw new Exception("The sonar engine is missing. Run start.py first.");
            var l = Windows ? WindowsOpen(f) : Mac ? MacOpen(f, 2) : LinuxOpen(f, 2); if (l == IntPtr.Zero) throw new Exception("The sonar engine does not open on this computer. Run start.py again.");
            foreach (var q in typeof(Native).GetFields(BindingFlags.Public | BindingFlags.Static)) { if (!typeof(Delegate).IsAssignableFrom(q.FieldType)) continue; var s = Windows ? WindowsFind(l, q.Name) : Mac ? MacFind(l, q.Name) : LinuxFind(l, q.Name); if (s == IntPtr.Zero) throw new Exception("The sonar engine is too old: " + q.Name + " is missing. Run start.py again."); q.SetValue(null, Marshal.GetDelegateForFunctionPointer(s, q.FieldType)); }
        }
        public static float[] Read(IntPtr p, int n) { var a = new float[n]; Marshal.Copy(p, a, 0, n); return a; }
    }
}
