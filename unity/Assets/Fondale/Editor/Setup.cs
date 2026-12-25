// Prepares the project the first time it is opened, and builds the app for Mac, Linux and Windows. start.py calls Build without opening the editor.
using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Fondale
{
    [InitializeOnLoad]
    public static class Setup
    {
        const string Place = "Assets/Fondale/Fondale.unity";
        static Setup() { if (!Application.isBatchMode) EditorApplication.delayCall += () => { if (EditorApplication.isPlayingOrWillChangePlaymode) return; bool again = Settings(); Scene(); if (again && EditorUtility.DisplayDialog("Fondale", "Unity has to start once more, so that the mouse works in Fondale.", "Start again", "Later")) EditorApplication.OpenProject(Directory.GetCurrentDirectory()); }; }

        static bool Settings()   // true when the editor has to start again
        {
            PlayerSettings.productName = "Fondale"; PlayerSettings.companyName = "Fondale"; PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.Standalone, "it.fondale.app"); PlayerSettings.colorSpace = ColorSpace.Gamma; PlayerSettings.runInBackground = true; PlayerSettings.fullScreenMode = FullScreenMode.Windowed; PlayerSettings.defaultScreenWidth = 1600; PlayerSettings.defaultScreenHeight = 1000; PlayerSettings.resizableWindow = true; PlayerSettings.macRetinaSupport = true;
            var o = AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/ProjectSettings.asset").FirstOrDefault(); if (o == null) return false; var s = new SerializedObject(o); var p = s.FindProperty("activeInputHandler"); if (p == null || p.intValue == 0) return false; p.intValue = 0; s.ApplyModifiedPropertiesWithoutUndo(); AssetDatabase.SaveAssets(); return true;   // 0: the mouse and keyboard that need no package
        }
        static void Scene()
        {
            if (!File.Exists(Place)) { var s = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); EditorSceneManager.SaveScene(s, Place); AssetDatabase.Refresh(); } else if (!Application.isBatchMode && string.IsNullOrEmpty(SceneManager.GetActiveScene().path)) EditorSceneManager.OpenScene(Place);
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(Place, true) };
        }

        // the three systems: Unity's name for each, where it keeps the players for it, and what the app is called there
        static readonly (string name, BuildTarget target, string players, string file)[] Systems = { ("mac", BuildTarget.StandaloneOSX, "MacStandaloneSupport", "Fondale.app"), ("linux", BuildTarget.StandaloneLinux64, "LinuxStandaloneSupport", "Fondale_Linux/Fondale.x86_64"), ("windows", BuildTarget.StandaloneWindows64, "WindowsStandaloneSupport", "Fondale_Windows/Fondale.exe") };
        static string Here { get { return Application.platform == RuntimePlatform.OSXEditor ? "mac" : Application.platform == RuntimePlatform.LinuxEditor ? "linux" : "windows"; } }

        static void Kind(string players)   // Unity can only build with the kind of player that was installed with it
        {
            var v = new[] { Path.GetDirectoryName(EditorApplication.applicationPath), EditorApplication.applicationContentsPath }.Select(q => Path.Combine(q, "PlaybackEngines", players, "Variations")).FirstOrDefault(Directory.Exists); if (v == null) return; var there = Directory.GetDirectories(v); var kinds = new[] { ScriptingImplementation.Mono2x, ScriptingImplementation.CoreCLR, ScriptingImplementation.IL2CPP }; var ends = new[] { "_mono", "_coreclr", "_il2cpp" };
            for (int i = 0; i < 3; i++) if (there.Any(q => q.EndsWith("player_nondevelopment" + ends[i]))) { PlayerSettings.SetScriptingBackend(NamedBuildTarget.Standalone, kinds[i]); return; }
        }

        [MenuItem("Fondale/Build the app for this computer")] static void Mine() { Build(Here); }
        [MenuItem("Fondale/Build the app for Mac, Linux and Windows")] static void All() { Build("mac,linux,windows"); }
        public static void Build() { var a = Environment.GetCommandLineArgs(); int k = Array.IndexOf(a, "-for"); Build(k >= 0 && k + 1 < a.Length ? a[k + 1] : Here); }
        static void Build(string which)
        {
            Settings(); Scene(); int bad = 0; string last = null;
            foreach (var q in Systems.Where(q => which.Split(',').Contains(q.name)))
            {
                if (!BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.Standalone, q.target)) { bad++; Debug.Log("FONDALE cannot build for " + q.name + " yet. In Unity Hub: Installs, the wheel beside this Unity, Add modules, " + q.name + " build support."); continue; }
                Kind(q.players); var to = Path.GetFullPath(Path.Combine(Directory.GetCurrentDirectory(), "..", q.file)); Directory.CreateDirectory(Path.GetDirectoryName(to)); var r = BuildPipeline.BuildPlayer(new BuildPlayerOptions { scenes = new[] { Place }, locationPathName = to, target = q.target, options = BuildOptions.None });
                if (r.summary.result == BuildResult.Succeeded) { last = to; Debug.Log("FONDALE built " + to); } else { bad++; Debug.Log("FONDALE failed for " + q.name + " with " + r.summary.totalErrors + " errors"); }
            }
            if (Application.isBatchMode) EditorApplication.Exit(bad == 0 ? 0 : 1); else if (last != null) EditorUtility.RevealInFinder(last);
        }
    }
}
