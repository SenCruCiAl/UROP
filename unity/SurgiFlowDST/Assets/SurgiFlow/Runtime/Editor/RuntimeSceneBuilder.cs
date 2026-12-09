// RuntimeSceneBuilder.cs (Editor only)
// Builds the shell-launched runtime scene (SessionHost + composition + desktop instrument controls + session UI) and
// the Windows player the desktop app starts for any package. Headless:
//   Unity.exe -batchmode -quit -projectPath <path> -executeMethod SurgiFlow.Runtime.Editor.RuntimeSceneBuilder.BuildPlayerBatch
// Output folder from SF_BUILD_DIR, default Builds/Runtime (SurgiFlowRuntime.exe).
using System.IO;
using SurgiFlow.Runtime.Interaction;
using SurgiFlow.Runtime.Subsystems;
using SurgiFlow.Runtime.UI;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UIElements;

namespace SurgiFlow.Runtime.Editor
{
    public static class RuntimeSceneBuilder
    {
        const string ScenePath = "Assets/Scenes/Runtime.unity";
        const string PanelPath = "Assets/Settings/RuntimePanelSettings.asset";
        const string ThemePath = "Assets/Settings/RuntimeTheme.tss";
        const string UxmlPath = "Assets/SurgiFlow/Runtime/UI/SimulationShell.uxml";

        [MenuItem("SurgiFlow/Build Runtime Scene")]
        public static void BuildScene()
        {
            var uxml = AssetDatabase.LoadAssetAtPath<VisualTreeAsset>(UxmlPath);
            if (uxml == null) throw new System.Exception("missing " + UxmlPath);

            Directory.CreateDirectory("Assets/Scenes");
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            var camGo = new GameObject("Main Camera") { tag = "MainCamera" };
            var cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = new Color(0.11f, 0.12f, 0.14f);
            cam.fieldOfView = 40f;
            camGo.AddComponent<AudioListener>();

            var light = new GameObject("Key Light").AddComponent<Light>();
            light.type = LightType.Directional; light.intensity = 1.2f;
            light.transform.rotation = Quaternion.Euler(45f, -30f, 0f);
            var fill = new GameObject("Fill Light").AddComponent<Light>();
            fill.type = LightType.Directional; fill.intensity = 0.5f; fill.shadows = LightShadows.None;
            fill.transform.rotation = Quaternion.Euler(-20f, 150f, 0f);

            var uiGo = new GameObject("Simulation Shell UI");
            var doc = uiGo.AddComponent<UIDocument>();
            doc.panelSettings = EnsurePanelSettings();
            doc.visualTreeAsset = uxml;
            var shell = uiGo.AddComponent<SimulationShellController>();

            var sessionGo = new GameObject("Session");
            var composition = sessionGo.AddComponent<SimulationComposition>();
            var content = new GameObject("Content").transform;
            content.SetParent(sessionGo.transform, false);
            var host = sessionGo.AddComponent<SessionHost>();
            var input = sessionGo.AddComponent<DesktopRigidInteraction>();

            Set(host, "composition", composition); Set(host, "shell", shell); Set(host, "contentRoot", content);
            Set(input, "cam", cam); Set(input, "contentRoot", content); Set(input, "shell", shell); Set(input, "composition", composition);

            EditorSceneManager.SaveScene(scene, ScenePath);
            IncludeGltfShaders();
            AssetDatabase.SaveAssets();
            Debug.Log("[SurgiFlow] Runtime scene built: " + ScenePath);
        }

        public static void BuildPlayerBatch()
        {
            BuildScene();
            string outDir = System.Environment.GetEnvironmentVariable("SF_BUILD_DIR");
            if (string.IsNullOrEmpty(outDir)) outDir = "Builds/Runtime";
            // Windowed and resizable, so the session bar at the bottom is never hidden behind the taskbar.
            PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
            PlayerSettings.defaultScreenWidth = 1600; PlayerSettings.defaultScreenHeight = 900;
            PlayerSettings.resizableWindow = true;
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                locationPathName = Path.Combine(outDir, "SurgiFlowRuntime.exe"),
                target = BuildTarget.StandaloneWindows64,
                options = BuildOptions.None,
            });
            Debug.Log("[SurgiFlow] Runtime player build " + report.summary.result + " -> " + outDir);
            if (Application.isBatchMode) EditorApplication.Exit(report.summary.result == BuildResult.Succeeded ? 0 : 1);
        }

        static void Set(Object target, string field, Object value)
        {
            var so = new SerializedObject(target);
            so.FindProperty(field).objectReferenceValue = value;
            so.ApplyModifiedPropertiesWithoutUndo();
        }

        static PanelSettings EnsurePanelSettings()
        {
            var ps = AssetDatabase.LoadAssetAtPath<PanelSettings>(PanelPath);
            if (ps != null) return ps;
            Directory.CreateDirectory("Assets/Settings");
            if (!File.Exists(ThemePath))
            {
                File.WriteAllText(ThemePath, "@import url(\"unity-theme://default\");\n"); // same content Unity's "Create > Panel Settings" writes
                AssetDatabase.ImportAsset(ThemePath);
            }
            ps = ScriptableObject.CreateInstance<PanelSettings>();
            ps.themeStyleSheet = AssetDatabase.LoadAssetAtPath<ThemeStyleSheet>(ThemePath);
            ps.scaleMode = PanelScaleMode.ScaleWithScreenSize;
            ps.referenceResolution = new Vector2Int(1920, 1080);
            AssetDatabase.CreateAsset(ps, PanelPath);
            return ps;
        }

        /// <summary>glTFast creates materials at runtime from its shaders (found by name), so a player only has them if
        /// they are in Always Included Shaders. glTFast 6 ships no runtime variant collection, only an export one.</summary>
        static void IncludeGltfShaders()
        {
            var gs = AssetDatabase.LoadAssetAtPath<Object>("ProjectSettings/GraphicsSettings.asset");
            var so = new SerializedObject(gs);
            var pre = so.FindProperty("m_PreloadedShaders");
            for (int i = pre.arraySize - 1; i >= 0; i--) // the export collection added by an earlier version of this builder
                if (AssetDatabase.GetAssetPath(pre.GetArrayElementAtIndex(i).objectReferenceValue).Contains("glTFExport")) pre.DeleteArrayElementAtIndex(i);
            var arr = so.FindProperty("m_AlwaysIncludedShaders");
            int found = 0;
            foreach (string guid in AssetDatabase.FindAssets("t:Shader", new[] { "Packages/com.unity.cloud.gltfast/Runtime/Shader" }))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                var shader = AssetDatabase.LoadAssetAtPath<Shader>(path);
                if (shader == null || path.Contains("/Export/") || path.Contains("/Legacy/") || path.Contains("Built-In")) continue;
                found++;
                bool present = false;
                for (int i = 0; i < arr.arraySize; i++) present |= arr.GetArrayElementAtIndex(i).objectReferenceValue == shader;
                if (present) continue;
                arr.InsertArrayElementAtIndex(arr.arraySize);
                arr.GetArrayElementAtIndex(arr.arraySize - 1).objectReferenceValue = shader;
                Debug.Log("[SurgiFlow] always included: " + shader.name + " (" + path + ")");
            }
            so.ApplyModifiedPropertiesWithoutUndo();
            if (found == 0) Debug.LogWarning("[SurgiFlow] no glTFast shaders found; models will render magenta");
        }
    }
}
