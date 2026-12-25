// The app: three tabs. Plan a mission, watch it, read how it went.
using System;
using System.Collections;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Threading;
using UnityEngine;
using UnityEngine.UIElements;

namespace Fondale
{
    [Serializable] class Gates { public float[] g1, g2, g3; }
    [Serializable] class Tune { public float tilt, r1; }
    [Serializable] class Saved { public string name, folder, sonar; public Tune tune; public float[] track, dive; public float depth, waves, speed, water, over; public int seed; public bool auv; }

    // the dive of the AUV seen from the side: the bed, the surface, and the vehicle between them. A point that is dragged up or down gets a depth of its own
    class Dive : VisualElement
    {
        public float[] line; public int[] stops; public List<float> own; public Action done; int grip = -1; readonly Label deep = new Label();
        public Dive() { AddToClassList("dive"); deep.AddToClassList("deep"); deep.pickingMode = PickingMode.Ignore; deep.style.display = DisplayStyle.None; Add(deep); generateVisualContent += Draw; RegisterCallback<PointerDownEvent>(Down); RegisterCallback<PointerMoveEvent>(e => { if (grip >= 0 && this.HasPointerCapture(e.pointerId)) { while (own.Count <= grip) own.Add(float.NaN); own[grip] = Mathf.Clamp(Mathf.Round(10 * (e.localPosition.y - 14) / (layout.height - 22) * Most) / 10, .3f, Mathf.Max(.4f, line[3 * stops[grip] + 2] - .8f)); Redraw(); } }); RegisterCallback<PointerUpEvent>(e => { if (grip < 0) return; this.ReleasePointer(e.pointerId); grip = -1; Redraw(); done(); }); }
        float Most { get { float m = 1; for (int i = 0; i + 2 < line.Length; i += 3) m = Mathf.Max(m, Mathf.Max(line[i + 1], line[i + 2])); return 1.06f * m; } }
        float X(int k) { return 14 + line[3 * k] / Mathf.Max(1, line[line.Length - 3]) * (layout.width - 28); }
        float Y(float d) { return 14 + d / Most * (layout.height - 22); }
        float Depth(int i) { return i < own.Count && !float.IsNaN(own[i]) ? own[i] : line[3 * stops[i] + 1]; }
        bool Ready { get { return line != null && stops != null && line.Length > 5; } }
        void Down(PointerDownEvent e) { if (!Ready) return; float best = 30; grip = -1; for (int i = 0; i < stops.Length; i++) { float x = X(stops[i]) - e.localPosition.x, y = .4f * (Y(Depth(i)) - e.localPosition.y), d = Mathf.Sqrt(x * x + y * y); if (d < best) { best = d; grip = i; } } if (grip >= 0) this.CapturePointer(e.pointerId); Redraw(); }
        public void Redraw() { if (grip >= 0 && Ready) { deep.text = Depth(grip).ToString("0.0", CultureInfo.InvariantCulture) + " m deep"; float x = X(stops[grip]); deep.style.left = x > layout.width / 2 ? x - 128 : x + 14; deep.style.top = Mathf.Clamp(Y(Depth(grip)) - 13, 0, layout.height - 28); } deep.style.display = grip >= 0 ? DisplayStyle.Flex : DisplayStyle.None; MarkDirtyRepaint(); }
        void Draw(MeshGenerationContext c)
        {
            if (!Ready || !(layout.width > 10)) return; var p = c.painter2D; float w = layout.width, h = layout.height; int n = line.Length / 3;
            p.strokeColor = new Color32(122, 190, 200, 255); p.lineWidth = 1.5f; p.BeginPath(); p.MoveTo(new Vector2(0, Y(0))); p.LineTo(new Vector2(w, Y(0))); p.Stroke();
            p.fillColor = new Color32(107, 91, 67, 255); p.BeginPath(); p.MoveTo(new Vector2(0, h)); p.LineTo(new Vector2(0, Y(line[2]))); for (int i = 0; i < n; i++) p.LineTo(new Vector2(X(i), Y(line[3 * i + 2]))); p.LineTo(new Vector2(w, Y(line[3 * n - 1]))); p.LineTo(new Vector2(w, h)); p.ClosePath(); p.Fill();
            p.strokeColor = new Color32(255, 214, 158, 255); p.lineWidth = 2.5f; p.BeginPath(); if (grip >= 0) for (int i = 0; i < stops.Length; i++) { var q = new Vector2(X(stops[i]), Y(Depth(i))); if (i == 0) p.MoveTo(q); else p.LineTo(q); } else for (int i = 0; i < n; i++) { var q = new Vector2(X(i), Y(line[3 * i + 1])); if (i == 0) p.MoveTo(q); else p.LineTo(q); } p.Stroke();
            for (int i = 0; i < stops.Length; i++) { p.BeginPath(); p.Arc(new Vector2(X(stops[i]), Y(Depth(i))), i == grip ? 9 : 7, 0, 360); p.fillColor = i < own.Count && !float.IsNaN(own[i]) ? new Color32(226, 138, 52, 255) : new Color32(22, 40, 48, 255); p.Fill(); p.lineWidth = 2; p.Stroke(); }
        }
    }

    public class App : MonoBehaviour
    {
        const string Title = "Fondale";
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Begin() { if (FindAnyObjectByType<App>() == null) new GameObject(Title).AddComponent<App>(); }

        readonly Core core = new Core(); readonly Mission mission = new Mission(); readonly ConcurrentQueue<object> news = new ConcurrentQueue<object>(); readonly BlockingCollection<Action> work = new BlockingCollection<Action>(); Thread worker;
        Sea sea; Maker maker; SonarSheet[] sheets; Sonar sonar; Heard heard = new Heard(); PingNews ping; MapNews mapped; string current = ""; Mission under; bool running, moved, follow = true; int hold = -1, turnOf, tab; float[] chosen; float length, seconds, tilt, range; List<string> folders = new List<string>(); int kind;
        VisualElement view, picture, tags, plan, results, hear, bar, legend, more, knobs; Button turnToo; readonly Dictionary<string, Dictionary<string, float>> turned = new Dictionary<string, Dictionary<string, float>>(); Label name_, said, told, clock, good, plain, places, found, above, pathText, tiltV, rangeV, heightV, waterV, detailV, why; Button sense, make, change, stopMake, run, blender, again, bag; Button anew, start, usv, auv, level; VisualElement diving; Dive dive; Label overV; Slider overS; TextField words; SliderInt detail; Slider time, tiltS, rangeS, heightS, waterS; DropdownField worlds, sonars, paths, model; readonly List<Label> tagPool = new List<Label>(); readonly List<Button> tabs = new List<Button>(), speeds = new List<Button>();
        static readonly string[] Levels = { "", "Sketch", "Normal", "Rich", "Full" }, Models = { "claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5" }, ModelNames = { "Opus 5.6, best", "Sonnet 5.6, half the price", "Haiku 5.5, cheapest" };
        static readonly float[] Rates = { 1, 4, 0 }; static readonly Color32 Planned = new Color32(255, 255, 255, 255), Faint = new Color32(255, 255, 255, 60), True = new Color32(255, 255, 255, 255), Believed = new Color32(255, 160, 60, 255), Without = new Color32(120, 150, 165, 230), Same = new Color32(110, 225, 255, 210);
        static string F(float v, string f = "0.0") { return v.ToString(f, CultureInfo.InvariantCulture); }

        void Start()
        {
            Application.targetFrameRate = 60; Application.runInBackground = true; core.tell = n => news.Enqueue(n); maker = new Maker(); sea = new Sea(); var dir = Application.streamingAssetsPath;
            sheets = JsonUtility.FromJson<SonarList>(File.ReadAllText(Path.Combine(dir, "sonars.json"))).list; var g = JsonUtility.FromJson<Gates>(File.ReadAllText(Path.Combine(dir, "gates.json"))); Build();
            worker = new Thread(() => { foreach (var a in work.GetConsumingEnumerable()) try { a(); } catch (Exception e) { news.Enqueue(e); } }) { IsBackground = true, Name = "sonar" }; worker.Start(); try { Native.Open(Path.Combine(dir, "native")); } catch (Exception e) { Say(e.Message, true); return; } work.Add(() => core.Nets(Path.Combine(dir, "nets"), new[] { null, g.g1, g.g2, g.g3 })); Choose(0); Find(null); if (!maker.Ready) Say("Run start.py first: it tells the app where Python and Blender are.", false);
            var a_ = Environment.GetCommandLineArgs(); int k = Array.IndexOf(a_, "-trial"); if (k >= 0 && k + 1 < a_.Length) StartCoroutine(Trial(a_[k + 1]));
        }
        void OnDestroy() { ticket++; work.CompleteAdding(); maker?.Stop(); }
        volatile int ticket;   // a newer wish ends the mission that is on
        void Do(Action a) { ticket++; work.Add(a); }

        // ---- what is on the screen
        static T Add<T>(VisualElement to, T e, string css = null) where T : VisualElement { if (css != null) foreach (var c in css.Split(' ')) e.AddToClassList(c); to.Add(e); return e; }
        static VisualElement Row(VisualElement to) { return Add(to, new VisualElement(), "row"); }
        Button B(VisualElement to, string text, Action a, string css = null) { var b = new Button(a) { text = text }; return Add(to, b, css); }
        Slider S(VisualElement to, string what, float a, float b, float v, out Label shown, Action<float> f) { var r = Row(to); Add(r, new Label(what), "what"); var s = Add(r, new Slider(a, b) { value = v }); shown = Add(r, new Label(), "value"); s.RegisterValueChangedCallback(e => f(e.newValue)); return s; }
        static DropdownField D(VisualElement to, List<string> l, Action<int> f) { var d = Add(to, new DropdownField(l, 0)); d.style.marginTop = 7; d.RegisterValueChangedCallback(e => { int i = d.index; if (i >= 0) f(i); }); return d; }

        void Build()
        {
            var set = ScriptableObject.CreateInstance<PanelSettings>(); set.themeStyleSheet = Resources.Load<ThemeStyleSheet>("FondaleTheme"); set.scaleMode = PanelScaleMode.ScaleWithScreenSize; set.referenceResolution = new Vector2Int(1600, 1000); set.screenMatchMode = PanelScreenMatchMode.MatchWidthOrHeight; set.match = .5f;
            var doc = new GameObject("Screen").AddComponent<UIDocument>(); doc.panelSettings = set; var root = doc.rootVisualElement; root.styleSheets.Add(Resources.Load<StyleSheet>("Fondale")); root.style.flexGrow = 1; var all = Add(root, new VisualElement(), "root");
            var top = Add(all, new VisualElement(), "top"); Add(top, new Label(Title), "title"); for (int i = 0; i < 3; i++) { int k = i; tabs.Add(B(top, new[] { "Plan", "Mission", "Results" }[i], () => Tab(k), "tab")); } name_ = Add(top, new Label(), "name"); var body = Add(all, new VisualElement(), "body");

            // plan: a seabed, a sonar, a vehicle, a path
            plan = Add(body, new VisualElement(), "side"); var l = Add(plan, new ScrollView(), "list"); l.horizontalScrollerVisibility = ScrollerVisibility.Hidden;
            Add(l, new Label("1.  Seabed"), "head"); words = Add(l, new TextField { multiline = true }, "words"); words.value = "a muddy harbour with a sunken car and some bicycles"; var r = Row(l); Add(r, new Label("Detail"), "what"); detail = Add(r, new SliderInt(1, 4) { value = 2 }); detailV = Add(r, new Label(Levels[2]), "value"); detail.RegisterValueChangedCallback(e => detailV.text = Levels[e.newValue]);
            r = Row(l); make = B(r, "Make this seabed", () => Make(false), "grow"); stopMake = B(r, "Stop", () => maker.Stop(), "grow"); said = Add(l, new Label(), "said"); Add(l, new Label("or choose one:"), "small"); worlds = D(l, new List<string> { "" }, i => { if (i < folders.Count) Open(folders[i]); }); sense = B(l, "", () => On(why, why.style.display == DisplayStyle.None), "quiet"); why = Add(l, new Label(), "small");
            Add(l, new Label("2.  Sonar"), "head"); sonars = D(l, sheets.Select(s => s.maker + " " + s.model).ToList(), Choose); turnToo = B(l, "", () => { Tab(1); On(knobs, true); }, "quiet");
            Add(l, new Label("3.  Vehicle"), "head"); r = Row(l); usv = B(r, "USV, at the surface", () => Vehicle(false), "grow on"); auv = B(r, "AUV, dives", () => Vehicle(true), "grow gap"); diving = Add(l, new VisualElement()); overS = S(diving, "Over the bed", 1, 10, 3, out overV, v => { mission.over = v; overV.text = F(v) + " m"; Planned_(); }); overV.text = "3.0 m"; dive = Add(diving, new Dive { own = mission.dive, done = () => Planned_() }); Add(diving, new Label("The dive from the side. Drag a point up or down to give it its own depth."), "small"); level = B(diving, "Follow the bed again", () => { mission.dive.Clear(); Planned_(); }, "quiet"); On(diving, false);
            Add(l, new Label("4.  Path"), "head"); paths = D(l, Paths.Names.ToList(), Route); Add(l, new Label("Click on the chart to add a point. Drag a point to move it, click it to take it away."), "small"); r = Row(l); pathText = Add(r, new Label(), "length grow"); B(r, "Clear", () => { paths.SetValueWithoutNotify(Paths.Names[5]); Route(5); });
            B(l, "More settings", () => On(more, more.style.display == DisplayStyle.None), "quiet"); more = Add(l, new VisualElement()); On(more, false);
            tiltS = S(more, "Looks down", 0, 80, 30, out tiltV, v => { tilt = v; Tuned(); }); rangeS = S(more, "Range", 3, 50, 10, out rangeV, v => { range = v; Tuned(); }); heightS = S(more, "Above the bed", 1, 7.5f, 4, out heightV, v => { mission.height = v; heightV.text = F(v) + " m"; Planned_(); }); waterS = S(more, "Water", 0, 1, .4f, out waterV, v => { mission.water = v; waterV.text = v < .1f ? "clear" : v < .35f ? "hazy" : v < .7f ? "murky" : "very murky"; Still(); });
            Add(more, new Label("Who designs the seabed"), "small"); model = D(more, ModelNames.ToList(), _ => { }); change = B(more, "Change this seabed with my words", () => Make(true), "under"); blender = B(more, "Edit this seabed in Blender", Edit, "under"); again = B(more, "Take over what I did in Blender", () => { Say("Reading what you changed in Blender", false); maker.Again(current); Making(); }, "under");
            start = B(plan, "Start the mission", () => { Tab(1); if (running && under.hold) Rest(false); else Anew(); }, "main go");

            // results: how well it went, and the recording
            results = Add(body, new VisualElement(), "side"); good = Score(results, "How far the robot was from where it believed it was, on average", true); plain = Score(results, "The same, if it never recognised a place", false); places = Score(results, "Places it recognised", false);
            Add(results, new Label("It found"), "head"); found = Add(results, new Label(), "length");
            bag = B(results, "Save as a ROS 2 bag", Bag, "under"); told = Add(results, new Label(), "said"); Add(results, new VisualElement(), "list"); B(results, "Sail again", () => { Tab(1); Anew(); }, "main go");

            // the seabed, and on it, during the mission, what the sonar hears
            view = Add(body, new VisualElement(), "view"); tags = Add(view, new VisualElement()); tags.style.position = Position.Absolute; tags.style.left = tags.style.right = tags.style.top = tags.style.bottom = 0; tags.pickingMode = PickingMode.Ignore; hear = Add(view, new VisualElement(), "hear"); hear.pickingMode = PickingMode.Ignore; picture = Add(hear, new VisualElement(), "picture"); picture.style.backgroundImage = new StyleBackground(Background.FromRenderTexture(sea.picture)); r = Row(hear); r.pickingMode = PickingMode.Ignore; above = Add(r, new Label { pickingMode = PickingMode.Ignore }, "small grow"); B(r, "Sonar settings", () => On(knobs, knobs.style.display == DisplayStyle.None)); knobs = Add(hear, new VisualElement(), "knobs"); On(knobs, false);
            bar = Add(view, new VisualElement(), "bar"); run = B(bar, "Start", () => { if (running) Rest(!under.hold); else Go(); }, "main"); anew = B(bar, "Start again", Anew); for (int i = 0; i < 3; i++) { int k = i; speeds.Add(B(bar, new[] { "1x", "4x", "Fastest" }[i], () => { mission.rate = Rates[k]; if (running) under.rate = Rates[k]; for (int q = 0; q < 3; q++) speeds[q].EnableInClassList("on", q == k); }, i == 1 ? "gap on" : "gap")); } time = Add(bar, new Slider(0, 1), "gap"); time.RegisterValueChangedCallback(_ => { if (!running) Still(); }); clock = Add(bar, new Label(), "clock");
            legend = Add(view, new VisualElement(), "bar legend"); legend.pickingMode = PickingMode.Ignore; foreach (var q in new[] { ("true", "real path"), ("believed", "path it believed"), ("without", "without recognised places"), ("same", "recognised place") }) { Add(legend, new VisualElement(), "key " + q.Item1); Add(legend, new Label(q.Item2), "small"); }
            view.RegisterCallback<GeometryChangedEvent>(_ => Frame()); view.RegisterCallback<PointerDownEvent>(Down); view.RegisterCallback<PointerMoveEvent>(Move); view.RegisterCallback<PointerUpEvent>(Up); view.RegisterCallback<WheelEvent>(e => { sea.Zoom(Mathf.Pow(1.08f, Mathf.Clamp(e.delta.y, -4, 4))); e.StopPropagation(); });
            heightV.text = "4.0 m"; waterV.text = "murky"; Making(); Fresh(); Tab(0);
        }
        static void On(VisualElement e, bool on) { e.style.display = on ? DisplayStyle.Flex : DisplayStyle.None; }
        void Tab(int k)   // 0 plan and 2 results from above, 1 the mission in 3D
        {
            tab = k; for (int i = 0; i < 3; i++) tabs[i].EnableInClassList("here", i == k); On(plan, k == 0); On(results, k == 2); On(hear, k == 1); On(bar, k == 1); On(legend, k == 2); On(tags, k > 0); sea.chart = k != 1; sea.zoom = 28; if (sea.chart) sea.aim = new Vector3(38, sea.aim.y, 28); Way();
        }
        void Way() { sea.Line("Planned", chosen ?? mission.path.ToArray(), 2, tab == 0 ? Planned : Faint, tab == 0 ? .13f : .05f, false, tab == 0); sea.Dots("Points", mission.choose ? null : mission.path.ToArray(), Planned, .5f); }
        static Label Score(VisualElement to, string what, bool main) { var n = Add(to, new Label("-"), main ? "number good" : "number"); Add(to, new Label(what), "small"); return n; }
        void Frame() { var a = view.worldBound; var b = view.panel.visualTree.worldBound; if (b.width < 1 || a.width < 1) return; sea.cam.rect = new Rect(a.x / b.width, 1 - a.yMax / b.height, a.width / b.width, a.height / b.height); }
        void Say(string t, bool bad) { foreach (var q in new[] { said, told }) { q.text = t; q.EnableInClassList("bad", bad); } }

        // ---- making seabeds
        void Make(bool alter) { if (!maker.Ready) { Say("Run start.py first, so that the app knows where Python and Blender are.", true); return; } if (words.value.Trim() == "") { Say("Write what the seabed should be.", true); return; } Say(alter ? "Asking Claude to change it" : "Asking Claude", false); maker.Make(words.value, detail.value, Models[Mathf.Max(0, model.index)], alter ? current : null); Making(); }
        void Making() { bool b = maker.Busy; On(make, !b); On(stopMake, b); foreach (var q in new[] { change, bag, again }) q.SetEnabled(!b); blender.SetEnabled(!b && File.Exists(Path.Combine(current, "seabed.blend"))); }
        void Heard_(string l)
        {
            if (l.StartsWith("SAY ")) Say(l.Substring(4), false); else if (l.StartsWith("FAIL")) Say(l.Substring(4).Trim(), true); else if (l.StartsWith("DONE")) { var f = l.Substring(4).Trim(); if (f == "") return; if (File.Exists(Path.Combine(f, "world.json"))) { Say("Ready.", false); Find(f); } else Say("Saved in " + f, false); }
            else if (l.Contains("pings")) Say(l, false);
        }
        void Find(string open)   // every folder with a world in it, the newest first
        {
            folders.Clear(); foreach (var d in new[] { maker.Worlds, Path.Combine(Application.streamingAssetsPath, "worlds") }) if (Directory.Exists(d)) foreach (var f in new DirectoryInfo(d).GetDirectories().OrderByDescending(q => q.CreationTimeUtc)) if (!f.Name.EndsWith(".part") && File.Exists(Path.Combine(f.FullName, "world.json")) && !folders.Any(q => Path.GetFileName(q) == f.Name)) folders.Add(f.FullName);
            worlds.choices = folders.Select(Called).ToList(); if (folders.Count == 0) { Say("There is no seabed yet. Make the first one.", false); return; } var o = open ?? folders[0]; int i = folders.IndexOf(o); if (i >= 0) worlds.SetValueWithoutNotify(worlds.choices[i]); Open(o);
        }
        static string Called(string folder) { var n = JsonUtility.FromJson<WorldInfo>(File.ReadAllText(Path.Combine(folder, "world.json"))).name; var k = Path.GetFileName(folder).Split('_').Last(); return k.All(char.IsDigit) && !n.EndsWith(k) ? n + " " + k : n; }   // two seabeds of the same name get a number
        void Open(string folder)
        {
            Halt(); current = folder; int mine = ++turnOf; var info = JsonUtility.FromJson<WorldInfo>(File.ReadAllText(Path.Combine(folder, "world.json"))); name_.text = info.name; Making();
            Do(() => { var w = Core.Read(folder, info); core.Load(w); news.Enqueue(new KeyValuePair<int, World>(mine, w)); });
        }
        void Shown(World w) { sea.Show(w); Tab(tab); Sense(w.info.sense); mission.height = Mathf.Max(1, w.info.depth - .4f); mission.water = w.info.murky; heightS.SetValueWithoutNotify(mission.height); heightV.text = F(mission.height) + " m"; waterS.value = mission.water; if (mission.path.Count < 4 && !mission.choose) Route(0); else Planned_(); }
        void Sense(SenseInfo s)   // the guidelines: one line, and behind it the reasons
        {
            bool on = s != null && s.of > 0; On(sense, on); On(why, false); if (!on) return; sense.text = s.holds == s.of ? "Makes sense: all " + s.of + " guidelines hold" : s.holds + " of " + s.of + " guidelines hold"; sense.EnableInClassList("bad", s.holds < s.of);
            why.text = string.Join("\n\n", s.rules.Where(q => !q.ok).Select(q => "BROKEN  " + q.name + ": " + q.said).Concat(s.because)) + "\n\nThe guidelines that hold:\n" + string.Join("\n", s.rules.Where(q => q.ok).Select(q => "\u2022 " + q.name));
        }
        void Edit() { Say("Opening Blender", false); maker.Edit(current); Making(); }

        // ---- the sonar and the path
        // what can be turned on this sonar, with the names of its maker's own program. Each sonar keeps what you turned
        Dictionary<string, float> K() { Dictionary<string, float> d; var q = sheets[kind]; if (!turned.TryGetValue(q.id, out d)) turned[q.id] = d = q.knobs.ToDictionary(k => k.k, k => k.v); return d; }
        void Knobs()
        {
            knobs.Clear(); foreach (var q_ in sheets[kind].knobs)
            {
                var q = q_; Label v = null; Func<string> says = () => K()[q.k].ToString(q.step >= 1 ? "0" : q.step >= .1f ? "0.0" : "0.00", CultureInfo.InvariantCulture) + (q.unit == "" ? "" : " " + q.unit);
                if (q.max - q.min == q.step) { var r = Row(knobs); Add(r, new Label(q.name), "what"); Button b = null; Action look = () => { b.text = K()[q.k] > 0 ? "On" : "Off"; b.EnableInClassList("on", K()[q.k] > 0); }; b = B(r, "", () => { K()[q.k] = 1 - K()[q.k]; look(); Turn(); }); look(); }
                else { S(knobs, q.name, q.min, q.max, K()[q.k], out v, x => { K()[q.k] = Mathf.Clamp(q.min + Mathf.Round((x - q.min) / q.step) * q.step, q.min, q.max); v.text = says(); Turn(); }); v.text = says(); }
                Add(knobs, new Label(q.say), "small");
            }
            B(knobs, "As it comes from the maker", () => { turned.Remove(sheets[kind].id); Knobs(); }, "quiet"); turnToo.text = "Sonar settings: " + string.Join(", ", sheets[kind].knobs.Take(3).Select(q => q.name)); Turn();
        }
        void Turn() { var o = new float[] { 0, 0, 1, 0, 1, 0, 1, 1 }; foreach (var q in sheets[kind].knobs) o[Array.IndexOf(Core.Turns, q.k)] = (K()[q.k] - q.at) * q.per; core.turn = o; Still(); }
        void Choose(int i) { kind = i; Knobs(); var q = sheets[i]; tilt = q.set[3]; range = q.set[7]; rangeS.lowValue = Mathf.Max(2, q.set[6] + 1); rangeS.highValue = Mathf.Min(60, q.rmax); tiltS.SetValueWithoutNotify(tilt); rangeS.SetValueWithoutNotify(range); Tuned(); if (mission.path.Count > 0 && paths.index >= 0 && paths.index < 4) Route(paths.index); }
        void Tuned()
        {
            var v = sheets[kind].set; tiltV.text = F(tilt, "0") + "°"; rangeV.text = F(range) + " m"; sonar = new Sonar { array = sheets[kind].array, driver = sheets[kind].driver, khz = v[0], fov = v[1], vbeam = v[2], tilt = tilt, nb = (int)v[4], nr = (int)v[5], r0 = v[6], r1 = range, hbw = v[8], pulse = v[9], absorb = v[10], snr = v[11], side = v[12] };
            Halt(); var s = sonar; Do(() => core.Set(s)); Still();
        }
        void Vehicle(bool a) { mission.auv = sea.under = a; usv.EnableInClassList("on", !a); auv.EnableInClassList("on", a); On(diving, a); On(heightS.parent, !a); dive.line = null; Planned_(); }
        void Route(int i) { mission.dive.Clear(); mission.choose = i == 4; mission.path = i == 4 ? new List<float> { 18, 16, 22, 16 } : i == 5 ? new List<float>() : Paths.Make(i, Paths.Gap(sonar)); Planned_(); }
        void Planned_() { Halt(); Fresh(); Way(); var m = Copy(); if (core.world == null && sea.world == null) return; Do(() => { core.Plan(m); core.Still(m, 0); }); }
        void Still() { if (running || sea.world == null) return; var m = Copy(); float t = time.value * seconds; if (work.Count < 3) Do(() => core.Still(m, t)); }
        Mission Copy() { return new Mission { path = new List<float>(mission.path), height = mission.height, water = mission.water, speed = mission.speed, waves = mission.waves, err = mission.err, seed = mission.seed, drift = mission.drift, choose = mission.choose, rate = mission.rate, auv = mission.auv, over = mission.over, dive = new List<float>(mission.dive) }; }

        // ---- the mouse on the world
        Vector2 In(Vector2 p) { var b = view.worldBound; return new Vector2((p.x - b.x) / b.width, 1 - (p.y - b.y) / b.height); }
        int Near(float x, float y) { float r = sea.zoom * .035f, best = r * r; int k = -1; for (int i = 0; i + 1 < mission.path.Count; i += 2) { float d = (mission.path[i] - x) * (mission.path[i] - x) + (mission.path[i + 1] - y) * (mission.path[i + 1] - y); if (d < best) { best = d; k = i; } } return k; }
        void Down(PointerDownEvent e) { if (e.target != view) return; view.CapturePointer(e.pointerId); moved = false; hold = -1; float x, y; if (tab == 0 && !mission.choose && e.button == 0 && sea.Pick(In(e.position), out x, out y)) hold = Near(x, y); }
        void Move(PointerMoveEvent e)
        {
            if (!view.HasPointerCapture(e.pointerId)) return; var d = e.deltaPosition; if (Mathf.Abs(d.x) + Mathf.Abs(d.y) > .5f) moved = true; float x, y;
            if (hold >= 0) { if (moved && sea.Pick(In(e.position), out x, out y)) { mission.path[hold] = x; mission.path[hold + 1] = y; Way(); } } else { sea.Drag(new Vector2(d.x, d.y) / view.worldBound.height, e.shiftKey || (e.pressedButtons & 6) != 0, view.worldBound.height); follow = false; }
        }
        void Up(PointerUpEvent e)
        {
            if (!view.HasPointerCapture(e.pointerId)) return; view.ReleasePointer(e.pointerId); if (tab != 0 || mission.choose || e.button != 0) return; float x, y; if (hold >= 0) { paths.SetValueWithoutNotify(Paths.Names[5]); if (!moved) { mission.path.RemoveRange(hold, 2); if (hold / 2 < mission.dive.Count) mission.dive.RemoveAt(hold / 2); } Planned_(); hold = -1; return; }
            if (!moved && sea.Pick(In(e.position), out x, out y)) { paths.SetValueWithoutNotify(Paths.Names[5]); mission.path.Add(Mathf.Clamp(x, 2, 74)); mission.path.Add(Mathf.Clamp(y, 2, 54)); Planned_(); }
        }

        // ---- sailing
        void Fresh() { chosen = null; heard = new Heard(); mapped = null; ping = null; sea.ClearMap(); foreach (var n in new[] { "True", "Believed", "Without" }) sea.Line(n, null, 2, True, .1f); sea.Line("Same", null, 2, Same, .05f, true); good.text = plain.text = places.text = "-"; found.text = "Nothing yet."; }
        void Go() { if (sea.world == null) return; if (!mission.choose && mission.path.Count < 4) { Tab(0); Say("Draw a path of at least two points first.", true); return; } Say("", false); Fresh(); running = follow = true; sea.far = Mathf.Clamp(sea.far, 9, 14); sea.rise = .42f; var m = under = Copy(); Buttons(); Do(() => { }); int t = ticket; work.Add(() => core.Run(m, () => ticket != t)); }
        // Stop is a pause: the vehicle waits where it is, and Go on sails on from there. Anything that changes the plan ends the mission
        void Buttons(string t = "Start") { bool wait = running && under.hold; run.text = running ? wait ? "Go on" : "Stop" : t; On(anew, wait); start.text = wait ? "Go on with the mission" : "Start the mission"; }
        void Rest(bool on) { under.hold = on; Buttons(); }
        void Anew() { Halt(); Go(); }
        void Halt() { if (running) ticket++; running = false; Buttons(); }
        void Bag()
        {
            if (!maker.Ready) { Say("Run start.py first, so that the app knows where Python is.", true); return; } if (mission.path.Count < 4 || mission.choose) { Say("A bag needs a drawn path.", true); return; } var d = Path.Combine(maker.config.root, "missions"); Directory.CreateDirectory(d); int k = 1; string n; do n = Path.GetFileName(current) + "_" + k++; while (File.Exists(Path.Combine(d, n + ".json")));
            var f = Path.Combine(d, n + ".json"); var set = "\"knobs\": {" + string.Join(", ", K().Select(q => "\"" + q.Key + "\": " + q.Value.ToString("0.####", CultureInfo.InvariantCulture))) + "}"; File.WriteAllText(f, JsonUtility.ToJson(new Saved { name = n, folder = current, sonar = sheets[kind].id, tune = new Tune { tilt = tilt, r1 = range }, track = mission.path.ToArray(), depth = mission.height, waves = mission.waves, speed = mission.speed, water = mission.water, seed = mission.seed, auv = mission.auv, over = mission.over, dive = Enumerable.Range(0, mission.path.Count / 2).Select(i => i < mission.dive.Count && !float.IsNaN(mission.dive[i]) ? mission.dive[i] : -1).ToArray() }, true).TrimEnd().TrimEnd('}').TrimEnd() + ",\n    " + set + "\n}"); maker.Bag(f, Path.Combine(d, n + ".mcap")); Say("Writing the bag. This takes a few minutes.", false); Making();
        }

        void Update()
        {
            string l; while (maker.said.TryDequeue(out l)) Heard_(l); if (maker.Busy != (stopMake.style.display == DisplayStyle.Flex)) Making();
            object n; PingNews last = null; MapNews map = null; while (news.TryDequeue(out n))
            {
                if (n is PingNews) { var p = (PingNews)n; if (p.still && running) continue; last = p; if (p.found != null) heard.Add(p); }
                else if (n is MapNews) { if (running) map = (MapNews)n; }
                else if (n is TrackNews) { var t = (TrackNews)n; if (!running) { dive.line = t.dive; dive.stops = t.stops; On(level, mission.dive.Any(d => !float.IsNaN(d))); dive.Redraw(); } if (t.xya.Length > 0) { length = t.metres; seconds = t.seconds; pathText.text = mission.choose ? "The robot picks its way as it goes." : F(length, "0") + " m, " + Clock(seconds) + " at sea"; } else { seconds = t.seconds; pathText.text = mission.choose ? "The robot picks its way as it goes." : "At least two points make a path."; if (running) { chosen = t.path; Way(); } } }
                else if (n is DoneNews) { var d = (DoneNews)n; running = false; Buttons("Start again"); if (tab == 1) Tab(2); if (d.error != null) { good.text = F(d.error[3], "0.00") + " m"; plain.text = F(d.error[0], "0.00") + " m"; places.text = d.places + (d.wrong > 0 ? " (" + d.wrong + " wrong)" : ""); } }
                else if (n is KeyValuePair<int, World>) { var w = (KeyValuePair<int, World>)n; if (w.Key == turnOf) Shown(w.Value); }
                else if (n is Exception) { Say(((Exception)n).Message, true); Debug.LogException((Exception)n); running = false; Buttons(); }
            }
            if (map != null) { mapped = map; sea.Map(map.map); sea.Line("True", map.truth, 2, True, .05f); sea.Line("Without", map.tracks[0], 3, Without, .06f); sea.Line("Believed", map.tracks[3], 3, Believed, .09f); sea.Line("Same", map.places, 2, Same, .035f, true); places.text = (map.places.Length / 4).ToString(); }
            if (last != null) { ping = last; sea.Wake(); sea.Boat(last, sonar); above.text = F(last.above) + " m above the bed, " + (mission.auv ? F(sea.world.info.depth - last.z) + " m deep, " : "") + "heading " + F(Mathf.Repeat(90 - last.yaw * Mathf.Rad2Deg, 360), "0") + "°"; if (running) time.SetValueWithoutNotify(seconds > 0 ? last.time / seconds : 0); clock.text = Clock(last.time) + " of " + Clock(seconds); if (last.found != null) Things(); if (running && !sea.chart && follow) { float e = last.yaw + Mathf.PI + .5f - sea.turn; sea.turn += .05f * Mathf.Atan2(Mathf.Sin(e), Mathf.Cos(e)); } if (running && !sea.chart) sea.aim = Vector3.Lerp(sea.aim, new Vector3(last.x + 3 * Mathf.Cos(last.yaw), mission.auv ? Mathf.Max(.4f, last.z - 1.2f) : .4f, last.y + 3 * Mathf.Sin(last.yaw)), .06f); }
            sea.ShowMap(tab == 0 ? 0 : .85f); sea.Only(tab); sea.Look(); if (tab > 0) Tags();
        }
        // ---- a trial without hands:  Fondale -trial folder   opens a seabed, sails, photographs the screen and writes down what went wrong
        IEnumerator Trial(string to)
        {
            Directory.CreateDirectory(to); int bad = 0, shots = 0; var r = new List<string> { "Unity " + Application.unityVersion + ", " + SystemInfo.operatingSystem + ", " + SystemInfo.processorType + ", " + SystemInfo.graphicsDeviceName + " (" + SystemInfo.graphicsDeviceType + "), window " + Screen.width + " x " + Screen.height }; Func<float> now = () => Time.realtimeSinceStartup; float t0;
            Application.logMessageReceived += (m, s, t) => { if (t == LogType.Log) return; if (t != LogType.Warning) bad++; if (r.Count < 60) r.Add(t + ": " + m + " | " + (s ?? "").Split('\n')[0]); }; Func<string, object> shot = n => { ScreenCapture.CaptureScreenshot(Path.Combine(to, ++shots + "_" + n + ".png")); return new WaitForSeconds(.5f); };
            while (ping == null && now() < 60) yield return null; r.Add("Opened " + name_.text + " " + F(now()) + " s after the start. Path: " + pathText.text); yield return new WaitForSeconds(2); yield return shot("open");
            paths.value = Paths.Names[5]; mission.path = new List<float> { 24, 19, 50, 20, 52, 29, 27, 28, 26, 37, 51, 38 }; Planned_(); yield return new WaitForSeconds(2); r.Add("Drawn path: " + pathText.text); yield return shot("plan");
            mission.rate = 0; Tab(1); Go(); t0 = now(); int n0 = Time.frameCount; yield return new WaitForSeconds(6); r.Add("Under way: " + F((Time.frameCount - n0) / (now() - t0), "0") + " frames a second, clock " + clock.text); yield return shot("mission");
            while (running && now() - t0 < 300) yield return null; yield return new WaitForSeconds(1); r.Add("Sailed in " + F(now() - t0) + " s. Mean error " + good.text + " with places, " + plain.text + " without, " + places.text + " places. Found: " + found.text + ". The app turned to the results by itself: " + (tab == 2 ? "yes" : "no")); yield return shot("results");
            Tab(0); int k = Array.FindIndex(sheets, q => q.id == "m1200d"); if (k >= 0) sonars.value = sonars.choices[k]; On(more, true); yield return new WaitForSeconds(2); r.Add("Other sonar: " + sonars.value); yield return shot("settings"); Tab(1); On(knobs, true); if (K().ContainsKey("gamma")) { K()["gamma"] = 1; Knobs(); } yield return new WaitForSeconds(2); r.Add("Settings of this sonar: " + string.Join(", ", sheets[kind].knobs.Select(q => q.name))); yield return shot("gamma");
            if (maker.Ready && File.Exists(Path.Combine(current, "seabed.blend"))) { t0 = now(); maker.Again(current); while (maker.Busy && now() - t0 < 180) yield return null; yield return new WaitForSeconds(2); r.Add("Blender read back in " + F(now() - t0) + " s. The app says: " + said.text); } else r.Add("Blender was not tried: " + (maker.Ready ? "this seabed has no Blender file" : "start.py has not run"));
            r.Add(bad + " errors"); File.WriteAllLines(Path.Combine(to, "report.txt"), r.ToArray()); Application.Quit(bad == 0 ? 0 : 1);
        }

        static string Clock(float t) { return (int)(t / 60) + ":" + ((int)(t % 60)).ToString("00"); }
        void Things() { var s = heard.Sure.GroupBy(q => Core.Names[q.Kind]).OrderByDescending(g => g.Count()).Select(g => g.Count() + " " + g.Key.ToLowerInvariant() + (g.Count() > 1 && !g.Key.EndsWith("s") ? "s" : "")); found.text = string.Join(", ", s); if (found.text == "") found.text = "Nothing yet."; }
        void Tags()
        {
            int k = 0; float w = view.layout.width, h = view.layout.height; var put = new List<Vector2>(); foreach (var q in heard.Sure) { Vector2 p; if (sea.world == null || !sea.Seen(q.x, q.y, Core.HeightAt(sea.world, q.x, q.y) + .6f, out p) || k > 40) continue; if (!sea.chart && ping != null && (q.x - ping.x) * (q.x - ping.x) + (q.y - ping.y) * (q.y - ping.y) > 250) continue; var here = new Vector2(p.x * w, (1 - p.y) * h); if (put.Any(o => Mathf.Abs(o.x - here.x) < 74 && Mathf.Abs(o.y - here.y) < 26) || (tab == 1 && here.x > w - 720 && here.y < 440)) continue; put.Add(here); if (k == tagPool.Count) tagPool.Add(Add(tags, new Label { pickingMode = PickingMode.Ignore }, "tag")); var t = tagPool[k++]; t.text = Core.Names[q.Kind]; t.style.left = here.x; t.style.top = here.y; t.style.display = DisplayStyle.Flex; }
            for (; k < tagPool.Count; k++) tagPool[k].style.display = DisplayStyle.None;
        }
    }
}
