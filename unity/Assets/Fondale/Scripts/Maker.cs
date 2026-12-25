// Runs the Python side: Claude writes the seabed, Blender builds it. What the program says comes back line by line.
using System;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.IO;
using System.Text;
using UnityEngine;

namespace Fondale
{
    [Serializable] public class Config { public string root = "", python = ""; }
    [Serializable] class Ask { public string words, model, change; public int detail; }

    public class Maker
    {
        public readonly Config config; public readonly ConcurrentQueue<string> said = new ConcurrentQueue<string>(); Process run; volatile bool over = true; public bool Busy { get { return run != null && !over; } }
        static readonly string Home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        public Maker() { config = new Config(); var f = Path.Combine(Home, ".fondale.json"); if (File.Exists(f)) config = JsonUtility.FromJson<Config>(File.ReadAllText(f)); }   // start.py writes there where this computer has Fondale and its Python
        public string Worlds { get { return Path.Combine(config.root, "worlds"); } }
        public bool Ready { get { return config.python != "" && File.Exists(config.python); } }

        public void Make(string words, int detail, string model, string change) { var f = Path.Combine(Application.temporaryCachePath, "ask.json"); File.WriteAllText(f, JsonUtility.ToJson(new Ask { words = words, detail = detail, model = model, change = change ?? "" })); Start("seabed/make.py", "--ask", f); }
        public void Again(string world) { Start("seabed/make.py", "--again", world); }
        public void Edit(string world) { Start("seabed/make.py", "--edit", world); }
        public void Bag(string mission, string bag) { Start("-m", "fondale", "bag", mission, bag); }
        void Start(params string[] a)
        {
            if (Busy) return; string s = "-u"; foreach (var q in a) s += " \"" + (Native.Windows ? q : q.Replace("\\", "\\\\")).Replace("\"", "\\\"") + "\""; var i = new ProcessStartInfo(config.python, s) { WorkingDirectory = config.root, UseShellExecute = false, RedirectStandardOutput = true, RedirectStandardError = true, RedirectStandardInput = true, CreateNoWindow = true, StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8 }; var e_ = i.EnvironmentVariables; e_["FONDALE_APP"] = "1"; e_["PYTHONUTF8"] = "1";
            if (!Native.Windows) e_["PATH"] = Home + "/.local/bin:/opt/homebrew/bin:/usr/local/bin:/snap/bin:" + (Environment.GetEnvironmentVariable("PATH") ?? "/usr/bin:/bin");   // an app started with a click knows few places
            try
            {
                over = false; string last = ""; bool told = false; var p = new Process { StartInfo = i, EnableRaisingEvents = true }; p.OutputDataReceived += (o, e) => { if (string.IsNullOrEmpty(e.Data)) return; if (e.Data.StartsWith("DONE") || e.Data.StartsWith("FAIL")) told = true; said.Enqueue(e.Data); }; p.ErrorDataReceived += (o, e) => { if (!string.IsNullOrEmpty(e.Data)) last = e.Data; };
                p.Exited += (o, e) => { try { p.WaitForExit(); if (!told) said.Enqueue(p.ExitCode == 0 ? "DONE" : "FAIL " + (last == "" ? "It stopped without a word." : last)); } catch (Exception) { said.Enqueue("FAIL It was stopped."); } over = true; }; run = p; p.Start(); p.BeginOutputReadLine(); p.BeginErrorReadLine();
            }
            catch (Exception e) { over = true; said.Enqueue("FAIL " + e.Message); }
        }
        public void Stop() { try { if (Busy) run.StandardInput.Close(); } catch (Exception) { } }   // the program sees this and stops Blender too
    }
}
