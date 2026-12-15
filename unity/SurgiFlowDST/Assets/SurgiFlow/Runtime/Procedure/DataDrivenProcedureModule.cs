// DataDrivenProcedureModule.cs
// IProcedureModule for any package that ships procedure.json: wraps the plain-C# StepEngine, builds InteractionZones
// and instrument tips from glTF node names in the data, and supplies the Tools and Anatomy panels.
// No procedure-specific or clinical logic lives here.
using System;
using System.Collections.Generic;
using SurgiFlow.Runtime.Subsystems;
using UnityEngine;
using UnityEngine.UIElements;

namespace SurgiFlow.Runtime.Procedure
{
    public sealed class DataDrivenProcedureModule : IProcedureModule
    {
        // Engine contact tolerance for the tip trigger, in the tip node's local units (metres in glTF). Not a clinical value.
        const float TipRadius = 0.0005f;

        readonly ProcedureDefinition _def;
        readonly StepEngine _engine;
        readonly Transform _modelRoot;
        readonly Dictionary<string, GameObject> _anatomy = new Dictionary<string, GameObject>(StringComparer.Ordinal);

        public DataDrivenProcedureModule(ProcedureDefinition definition, Transform modelRoot)
        {
            _def = definition ?? throw new ArgumentNullException(nameof(definition));
            _modelRoot = modelRoot;
            _engine = new StepEngine(definition);
            _engine.EventEmitted += (n, d) =>
            {
                EventEmitted?.Invoke(n, d);
                if (n == "error_event")
                {
                    _lastError = _def.Errors.Find(e => d.Contains("\"" + e.Id + "\""))?.Name ?? d;
                    _mistakes++;
                    Feedback?.Invoke("✗  Mistake: " + _lastError, false);
                }
                else if (n == "step_completed")
                {
                    // Emitted before the engine advances: CurrentStep is still the step just finished.
                    bool last = _engine.StepIndex >= _def.Steps.Count - 1;
                    Feedback?.Invoke(last ? "✓  All steps complete. Press End session to save your result." : "✓  Step done: " + _engine.CurrentStep?.Title, true);
                }
                // Refresh the open Tools panel on the next Tick, after the engine has moved to the next step.
                if (n == "step_completed" || n == "error_event") _panelDirty = true;
            };
        }

        bool _panelDirty;

        VisualElement _tools; // Tools panel container while it is open
        string _lastError;
        int _mistakes;
        double _elapsedS;

        /// <summary>Short message for the trainee (text, good?): step completed or mistake recorded.</summary>
        public event Action<string, bool> Feedback;

        /// <summary>Instruments the current step uses (empty when none or all steps are done).</summary>
        public string[] CurrentStepInstruments => _engine.CurrentStep?.Instruments ?? Array.Empty<string>();
        public int StepIndex => _engine.StepIndex;

        /// <summary>The model node the current step's completing event is tied to (where the tip must go); null for manual steps.</summary>
        public GameObject CurrentTarget
        {
            get
            {
                var s = _engine.CurrentStep;
                if (s?.CompleteEvent == null || _modelRoot == null) return null;
                var z = _def.Zones.Find(x => x.EnterEvent == s.CompleteEvent || x.ExitEvent == s.CompleteEvent);
                return z == null ? null : FindNode(_modelRoot, z.Node);
            }
        }

        public string Id => _def.Id;
        public string CurrentInstrument => null; // nothing tracks which instrument is in hand yet
        public bool IsComplete => _engine.IsComplete;
        public event Action<string, string> EventEmitted;

        /// <summary>For interaction code: report a named event with a JSON object as data.</summary>
        public bool Report(string name, string dataJson) => _engine.Report(name, dataJson);

        public void Begin(SimulationComposition composition)
        {
            if (_modelRoot == null) { Debug.LogWarning("[SurgiFlow] procedure has no model root; zones and anatomy toggles disabled"); return; }

            foreach (var a in _def.Anatomy)
            {
                var go = FindNode(_modelRoot, a.Node);
                if (go != null) _anatomy[a.Id] = go;
                else Debug.LogWarning($"[SurgiFlow] anatomy '{a.Id}': node '{a.Node}' not in model");
            }

            foreach (var ins in _def.Instruments)
            {
                string nodeName = ins.TipNode ?? ins.Node;
                var tip = FindNode(_modelRoot, nodeName);
                if (tip == null) { Debug.LogWarning($"[SurgiFlow] instrument '{ins.Id}': node '{nodeName}' not in model"); continue; }
                var body = tip.GetComponent<Rigidbody>();
                if (body == null) body = tip.AddComponent<Rigidbody>(); // no ?? on UnityEngine.Object (fake null)
                body.isKinematic = true; // driven by input/haptics code, never by PhysX
                body.useGravity = false;
                // A part carried by another instrument (catheter on its needle) reports no contact: one puncture counts once.
                if (!_def.Instruments.Exists(o => o != ins && IsUnder(tip.transform, o.TipNode ?? o.Node)))
                {
                    var col = tip.AddComponent<SphereCollider>();
                    col.isTrigger = true;
                    col.radius = TipRadius;
                    InteractionZone.RegisterTip(col, ins.Id);
                }
                composition.Rigid.RegisterInstrument(ins.Id, body);
            }

            foreach (var z in _def.Zones)
            {
                var node = FindNode(_modelRoot, z.Node);
                if (node == null) { Debug.LogWarning($"[SurgiFlow] zone '{z.EnterEvent}': node '{z.Node}' not in model"); continue; }
                InteractionZone.Attach(node, z.Node, z.EnterEvent, z.ExitEvent, _modelRoot, (n, d) => _engine.Report(n, d));
            }
        }

        public void Tick(float deltaTime)
        {
            _engine.Tick(deltaTime);
            _elapsedS += deltaTime;
            if (_panelDirty && _tools != null && _tools.panel != null) BuildTools(_tools);
            _panelDirty = false;
        }

        // Always a fresh state: it is small, and the step clock moves every tick.
        public string CaptureCheckpoint() => _engine.Capture();

        public void Restore(string checkpointJson)
        {
            if (!_engine.Restore(checkpointJson)) Debug.LogWarning("[SurgiFlow] procedure checkpoint does not fit this procedure; starting from step 1");
        }

        public string BuildSummary() => _engine.BuildSummary();

        public bool HasPanel(ContextPanel panel) =>
            panel == ContextPanel.Tools || (panel == ContextPanel.Anatomy && _def.Anatomy.Count > 0);

        public void BuildPanel(ContextPanel panel, VisualElement container)
        {
            container.Clear();
            _tools = panel == ContextPanel.Tools ? container : null;
            if (panel == ContextPanel.Tools) BuildTools(container);
            else if (panel == ContextPanel.Anatomy) BuildAnatomy(container);
        }

        static Label Text(string s, bool bold = false)
        {
            var l = new Label(s) { style = { whiteSpace = WhiteSpace.Normal, marginBottom = 6 } };
            if (bold) { l.style.unityFontStyleAndWeight = FontStyle.Bold; l.style.marginTop = 10; }
            return l;
        }

        /// <summary>True when the step's first instrument has a <c>&lt;node&gt;_pivot</c> child (arc centre): W rolls it instead of pushing it.</summary>
        bool UsesCurvedNeedle(StepDef step)
        {
            var ins = step.Instruments.Length == 0 ? null : _def.Instruments.Find(i => i.Id == step.Instruments[0]);
            return ins != null && _modelRoot != null && FindNode(_modelRoot, (ins.TipNode ?? ins.Node) + "_pivot") != null;
        }

        static bool IsUnder(Transform t, string ancestor)
        {
            for (t = t.parent; t != null; t = t.parent) if (t.name == ancestor) return true;
            return false;
        }

        string InstrumentName(string id) => _def.Instruments.Find(i => i.Id == id)?.Name ?? id;

        /// <summary>Readable name of a zone node: the anatomy entry on that node if any, else the node name without prefix.</summary>
        string NodeName(string node)
        {
            var a = _def.Anatomy.Find(x => x.Node == node);
            if (a != null) return a.Name;
            foreach (var pre in new[] { "guide_", "zone_", "anatomy_" }) if (node.StartsWith(pre)) node = node.Substring(pre.Length);
            return node.Replace('_', ' ');
        }

        void BuildTools(VisualElement c)
        {
            c.Clear();
            if (_anatomy.Count > 0) c.Add(LabelsToggle());
            var step = _engine.CurrentStep;
            // Descriptive result only (steps done, mistakes, time): not a validated competence score.
            int doneSteps = _engine.StepIndex;
            c.Add(Text($"Progress: {doneSteps} of {_def.Steps.Count} steps   ·   Mistakes: {_mistakes}", true));
            if (step == null)
            {
                c.Add(Text("All steps complete.", true));
                c.Add(Text($"Result: {doneSteps}/{_def.Steps.Count} steps, {_mistakes} mistake{(_mistakes == 1 ? "" : "s")}, time {(int)_elapsedS / 60:00}:{(int)_elapsedS % 60:00}."));
                c.Add(Text("Press End session (bottom right) to save your result."));
            }
            else
            {
                c.Add(Text($"Step {_engine.StepIndex + 1} of {_def.Steps.Count}: {step.Title}", true));
                c.Add(Text(step.Goal));

                c.Add(Text("What to do", true));
                // Derived only from procedure.json (which zone event completes the step); no clinical logic here.
                var zone = step.CompleteEvent == null ? null : _def.Zones.Find(z => z.EnterEvent == step.CompleteEvent || z.ExitEvent == step.CompleteEvent);
                string tools = step.Instruments.Length == 0 ? "the instrument" : string.Join(" or ", Array.ConvertAll(step.Instruments, InstrumentName));
                if (step.CompleteEvent == null)
                {
                    c.Add(Text("This step has no target to touch (no arrow). Read the goal above, then click:"));
                    var b = new Button(() => { _engine.Confirm(); BuildTools(c); }) { text = "Mark step complete" };
                    b.AddToClassList("sf-btn");
                    c.Add(b);
                }
                else if (zone != null && zone.EnterEvent == step.CompleteEvent && UsesCurvedNeedle(step))
                    c.Add(Text($"1. The {InstrumentName(step.Instruments[0])} is picked for you: the needle glows yellow, and a yellow ▲ arrow marks its tip.\n2. If the tip is not in the skin yet, drag it onto the entry dot of this bite.\n3. Hold W: the needle rolls along its curve toward the blue ▼ TARGET arrow ({NodeName(zone.Node)}) until the step turns ✓. S rolls it back."));
                else if (zone != null && zone.EnterEvent == step.CompleteEvent)
                    c.Add(Text($"1. The {tools} is picked for you: it glows yellow, and a yellow ▲ arrow marks its tip.\n2. Drag the tool so its tip sits on the blue ▼ TARGET arrow ({NodeName(zone.Node)}).\n3. Hold W to push the tip in until the step turns ✓."));
                else if (zone != null)
                    c.Add(Text($"1. The {tools} is picked for you: it glows yellow, and a yellow ▲ arrow marks its tip.\n2. Drag the tool so its tip sits on the blue ▼ TARGET arrow ({NodeName(zone.Node)}).\n3. Hold W to push the tip in, then S to pull it back out. The step turns ✓ when the tip leaves."));
                else
                    c.Add(Text($"Completes on event '{step.CompleteEvent}'."));

                if (_def.Errors.Count > 0)
                {
                    c.Add(Text("Avoid (each touch counts as a mistake)", true));
                    foreach (var e in _def.Errors) c.Add(Text("• " + e.Name));
                }
                if (_lastError != null) c.Add(Text("Last error recorded: " + _lastError));
            }

            c.Add(Text("Controls", true));
            for (int i = 0; i < _def.Instruments.Count && i < 9; i++) c.Add(Text($"{i + 1}  {_def.Instruments[i].Name}"));
            c.Add(Text("Click a tool (or press its number) to pick it\nDrag the picked tool: its tip slides over the surface\nW / S: push in / pull out\nHold Shift: slower, finer movement\nDrag empty space: rotate view\nWheel: zoom   Middle-drag: pan   F: reset view\nAnatomy: hide layers to see inside\nEsc: pause"));

            // Validation status shown verbatim: only clinician review may be presented as validated.
            c.Add(Text("Content status: " + _def.ValidationStatus, true));
            if (!string.IsNullOrEmpty(_def.Disclaimer)) c.Add(Text(_def.Disclaimer));
        }

        /// <summary>Name tags on every anatomy part; on by default, switched from the right-side panels.</summary>
        public bool ShowLabels = true;

        /// <summary>Anatomy parts found in the model, with their display names.</summary>
        public IEnumerable<KeyValuePair<string, GameObject>> LabelledParts
        {
            get { foreach (var a in _def.Anatomy) if (_anatomy.TryGetValue(a.Id, out var go)) yield return new KeyValuePair<string, GameObject>(a.Name, go); }
        }

        Toggle LabelsToggle()
        {
            var t = new Toggle("Show part names on the model") { value = ShowLabels };
            t.style.marginBottom = 8;
            t.RegisterValueChangedCallback(e => ShowLabels = e.newValue);
            return t;
        }

        void BuildAnatomy(VisualElement c)
        {
            if (_anatomy.Count > 0) c.Add(LabelsToggle());
            c.Add(Text("Untick a part to hide it:"));
            foreach (var a in _def.Anatomy)
            {
                var t = new Toggle(a.Name);
                if (_anatomy.TryGetValue(a.Id, out var go))
                {
                    t.value = go.activeSelf;
                    t.RegisterValueChangedCallback(e => go.SetActive(e.newValue));
                }
                else
                {
                    t.label = a.Name + " (not in model)";
                    t.SetEnabled(false);
                }
                c.Add(t);
            }
        }

        /// <summary>Depth-first search by exact GameObject name (glTFast names objects after glTF nodes); includes inactive.</summary>
        static GameObject FindNode(Transform root, string name)
        {
            if (root.name == name) return root.gameObject;
            for (int i = 0; i < root.childCount; i++)
            {
                var found = FindNode(root.GetChild(i), name);
                if (found != null) return found;
            }
            return null;
        }
    }
}
