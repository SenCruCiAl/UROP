// InstrumentMotionTests.cs
// Drives the real content packages with a virtual keyboard: holding W must take a correctly placed needle through the
// planned targets, and nothing else. Guards the Blender helper nodes (<node>_pivot, <node>_axis) and the zones' hulls.
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using NUnit.Framework;
using SurgiFlow.Runtime.Content;
using SurgiFlow.Runtime.Interaction;
using SurgiFlow.Runtime.Procedure;
using SurgiFlow.Runtime.Subsystems;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.TestTools;

namespace SurgiFlow.Runtime.Tests
{
    public sealed class InstrumentMotionTests
    {
        readonly List<string> _events = new List<string>();
        GameObject _session, _cam;
        Transform _content;
        DataDrivenProcedureModule _module;
        Keyboard _kb;
        Mouse _mouse;
        InputSettings.BackgroundBehavior _background;
#if UNITY_EDITOR
        InputSettings.EditorInputBehaviorInPlayMode _editorInput;
#endif

        int Count(string name) => _events.FindAll(e => e == name).Count;

        IEnumerator Load(string id)
        {
            string dir = Path.GetFullPath(Path.Combine(Application.dataPath, "../../../packages", id));
            _background = InputSystem.settings.backgroundBehavior;
            InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus; // batch mode has no focus
#if UNITY_EDITOR
            _editorInput = InputSystem.settings.editorInputBehaviorInPlayMode;
            InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
#endif
            _kb = InputSystem.AddDevice<Keyboard>(); _mouse = InputSystem.AddDevice<Mouse>();
            _kb.MakeCurrent(); _mouse.MakeCurrent();

            _cam = new GameObject("cam") { tag = "MainCamera" };
            _cam.AddComponent<Camera>();
            _session = new GameObject("session");
            _session.SetActive(false);
            var composition = _session.AddComponent<SimulationComposition>();
            _content = new GameObject("content").transform;
            _content.SetParent(_session.transform, false);
            var input = _session.AddComponent<DesktopRigidInteraction>();
            typeof(DesktopRigidInteraction).GetField("contentRoot", BindingFlags.NonPublic | BindingFlags.Instance).SetValue(input, _content);
            _session.SetActive(true);

            var load = new GltfContentLoader().LoadAsync(Path.Combine(dir, id + ".glb"), _content);
            while (!load.IsCompleted) yield return null;
            Assert.IsNull(load.Exception);
            var module = _module = new DataDrivenProcedureModule(ProcedureDefinition.Parse(File.ReadAllText(Path.Combine(dir, "procedure.json"))), load.Result.transform);
            _events.Clear();
            module.EventEmitted += (n, _) => _events.Add(n);
            composition.Use(module);
            composition.Begin();
            for (int i = 0; i < 5; i++) yield return new WaitForFixedUpdate(); // zones note what starts inside them
        }

        [TearDown]
        public void Cleanup()
        {
            if (_kb != null) InputSystem.RemoveDevice(_kb);
            if (_mouse != null) InputSystem.RemoveDevice(_mouse);
            InputSystem.settings.backgroundBehavior = _background;
#if UNITY_EDITOR
            InputSystem.settings.editorInputBehaviorInPlayMode = _editorInput;
#endif
            Object.Destroy(_session); Object.Destroy(_cam);
        }

        Transform Node(string name)
        {
            foreach (var t in _content.GetComponentsInChildren<Transform>(true)) if (t.name == name) return t;
            Assert.Fail("node missing: " + name);
            return null;
        }

        IEnumerator Hold(Key key, float seconds, System.Func<bool> until)
        {
            InputSystem.QueueStateEvent(_kb, new KeyboardState(key));
            yield return null;
            System.Threading.Thread.Sleep(500); // a stalled frame (loading, shader compile) must not skip a target
            for (float t = 0; t < seconds && !until(); t += Time.unscaledDeltaTime) yield return null;
            InputSystem.QueueStateEvent(_kb, new KeyboardState());
            yield return null;
            yield return new WaitForFixedUpdate();
        }

        [UnityTest]
        public IEnumerator CurvedNeedle_RollsFromEntryThroughWoundToExit()
        {
            yield return Load("skin.laceration-suturing");
            yield return Hold(Key.Digit1, 0f, () => true); // pick it up from the tray
            var needle = Node("instrument_suture_needle_3_8");
            var rest = needle.localRotation;
            for (int bite = 1; bite <= 4; bite++)
            {
                _events.Clear();
                needle.localRotation = rest;
                var entry = Node($"guide_bite_{bite}_entry").GetComponent<Renderer>().bounds;
                needle.position = new Vector3(entry.center.x, entry.max.y + 0.0007f, entry.center.z);
                string exit = $"bite_{bite}_exit";
                yield return Hold(Key.W, 20f, () => Count(exit) > 0);
                Assert.AreEqual(1, Count($"bite_{bite}_entry"), "entry");
                Assert.AreEqual(1, Count("wound_crossed"), "wound");
                Assert.AreEqual(1, Count(exit), "exit");
                Assert.AreEqual(1, Count("skin_entered"), "carried holder and thread must not count as skin entries");
                Assert.AreEqual(0, Count("fascia_entered"), "too deep");
            }
        }

        [UnityTest]
        public IEnumerator IvNeedle_ReachesLumenOnce_ThenCatheterSlidesOffAlongItsAxis()
        {
            yield return Load("vasc.iv-cannulation-forearm");
            var needle = Node("instrument_iv_needle_20g");
            Vector3 start = needle.position;
            yield return Hold(Key.Digit1, 0f, () => true); // pick it up from the tray
            needle.position = start;
            needle.position += Vector3.down * 0.0053f; // the model starts with the tip 6 mm above the vein's entry site
            yield return new WaitForFixedUpdate();
            yield return Hold(Key.W, 20f, () => Count("vein_entered") > 0);
            Assert.AreEqual(1, Count("skin_punctured"), "carried catheter must not count as a second puncture");
            Assert.AreEqual(1, Count("vein_entered"));
            Assert.AreEqual(0, Count("muscle_entered"));

            var catheter = Node("instrument_iv_catheter_20g");
            Vector3 needleAt = needle.position, from = catheter.position;
            yield return Hold(Key.Digit2, 0.1f, () => false);
            yield return Hold(Key.W, 1.5f, () => false);
            Vector3 moved = catheter.position - from;
            Assert.Less(Vector3.Distance(needleAt, needle.position), 1e-5f, "needle stays while the catheter advances");
            Assert.Greater(moved.magnitude, 0.002f);
            Vector3 shaft = -(Node("instrument_iv_catheter_20g_axis").position - catheter.position).normalized;
            Assert.Greater(Vector3.Dot(moved.normalized, shaft), 0.9999f, "advances along the shaft, toward the tip");

            yield return Hold(Key.Digit1, 0f, () => true); // the needle goes back to the tray, the catheter stays in the vein
            Assert.IsFalse(needle.GetComponent<Renderer>().enabled, "needle is away");
            Assert.IsTrue(catheter.GetComponent<Renderer>().enabled, "catheter stays");
        }

        static readonly string[] Packages =
        {
            "vasc.iv-cannulation-forearm", "skin.laceration-suturing", "neuro.lumbar-puncture",
            "gi.lap-cholecystectomy", "endo.mandibular-molar-rct", "endo.root-canal-access",
        };

        /// <summary>A trainee who follows the panel (pick the named tool, set it down on the target, hold W) finishes every
        /// package without a recorded mistake.</summary>
        [UnityTest]
        public IEnumerator FollowingTheSteps_CompletesWithoutMistakes([ValueSource(nameof(Packages))] string id)
        {
            yield return Load(id);
            var driver = _session.GetComponent<DesktopRigidInteraction>();
            var def = _module.Definition;
            foreach (var r in def.Instruments) // nothing lies on the organ at the start
                if (_module.IsMainTool(r.Id)) Assert.IsFalse(Node(r.TipNode ?? r.Node).GetComponent<Renderer>().enabled, r.Id + " starts in the tray");
            string held = null;
            while (!_module.IsComplete)
            {
                var step = def.Steps[_module.StepIndex];
                if (step.CompleteEvent == null) { _module.ConfirmStep(); continue; }
                if (held != step.Instruments[0]) { driver.TogglePick(held = step.Instruments[0]); yield return null; }
                int at = _module.StepIndex;
                if (!_module.ToolIsInPlace) { driver.SetDownOnTarget(); for (int i = 0; i < 3; i++) yield return new WaitForFixedUpdate(); Assert.AreEqual(at, _module.StepIndex, step.Id + ": setting the tool down must not complete the step"); }
                yield return Hold(Key.W, 25f, () => _module.StepIndex != at);
                Assert.AreNotEqual(at, _module.StepIndex, $"step '{step.Id}' not completed; events: {string.Join(", ", _events)}");
            }
            Assert.AreEqual(0, Count("error_event"), string.Join(", ", _events));
        }
    }
}
