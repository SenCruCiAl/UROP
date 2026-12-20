// DataDrivenProcedureModule.cs
// IProcedureModule for any package that ships procedure.json: wraps the plain-C# StepEngine, builds InteractionZones
// and instrument tips from glTF node names in the data, and supplies the Steps, Help and Anatomy panels.
// No procedure-specific or clinical logic lives here.
using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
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
                    string error = _def.Errors.Find(e => d.Contains("\"" + e.Id + "\""))?.Name ?? d;
                    _mistakes++;
                    Feedback?.Invoke("✗  Mistake: " + error, false);
                }
                else if (n == "step_completed")
                {
                    // Emitted before the engine advances: CurrentStep is still the step just finished.
                    bool last = _engine.StepIndex >= _def.Steps.Count - 1;
                    Feedback?.Invoke(last ? "✓  All steps complete. Press End session to save your result." : $"✓  Step {_engine.StepIndex + 1} done: {_engine.CurrentStep?.Title}", true);
                }
                // Refresh the Steps panel on the next Tick, after the engine has moved to the next step.
                if (n == "step_completed" || n == "error_event") _panelDirty = true;
            };
        }

        bool _panelDirty;

        VisualElement _steps; // Steps panel container once it is built
        int _mistakes;
        double _elapsedS;

        /// <summary>Short message for the trainee (text, good?): step completed or mistake recorded.</summary>
        public event Action<string, bool> Feedback;

        /// <summary>Instruments the current step uses (empty when none or all steps are done).</summary>
        public string[] CurrentStepInstruments => _engine.CurrentStep?.Instruments ?? Array.Empty<string>();
        public ProcedureDefinition Definition => _def;
        /// <summary>The trainee says a manual step is done. False when the step needs a tool on its target.</summary>
        public bool ConfirmStep() => _engine.Confirm();
        public int StepIndex => _engine.StepIndex;

        /// <summary>The model node the current step's completing event is tied to (where the tip must go); null for manual steps.</summary>
        public GameObject CurrentTarget
        {
            get
            {
                var z = TargetZone(_engine.CurrentStep);
                return z == null || _modelRoot == null ? null : FindNode(_modelRoot, z.Node);
            }
        }

        /// <summary>Display name of <see cref="CurrentTarget"/>; null for manual steps.</summary>
        public string TargetName { get { var z = TargetZone(_engine.CurrentStep); return z == null ? null : NodeName(z.Node); } }

        ZoneDef TargetZone(StepDef s) =>
            s?.CompleteEvent == null ? null : _def.Zones.Find(x => x.EnterEvent == s.CompleteEvent || x.ExitEvent == s.CompleteEvent);

        /// <summary>True when a step is led by this instrument. The others (thread, needle holder) only come along with one that is.</summary>
        public bool IsMainTool(string id) => _def.Steps.Exists(s => s.Instruments.Length > 0 && s.Instruments[0] == id);

        /// <summary>Names of the instruments fixed to this one that are no tools of their own, e.g. "Suture thread, Needle holder"; null when none.</summary>
        public string CarriedParts(string id)
        {
            var carrier = _def.Instruments.Find(i => i.Id == id);
            if (carrier == null || _modelRoot == null) return null;
            var parts = _def.Instruments.FindAll(i => i != carrier && !IsMainTool(i.Id)
                && FindNode(_modelRoot, i.TipNode ?? i.Node) is GameObject go && IsUnder(go.transform, carrier.TipNode ?? carrier.Node));
            return parts.Count == 0 ? null : string.Join(", ", parts.ConvertAll(i => i.Name));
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
                InteractionZone.Attach(node, z.Node, z.EnterEvent, z.ExitEvent, _modelRoot, OnZone);
            }
        }

        void OnZone(string name, string data)
        {
            var step = _engine.CurrentStep;
            _engine.Report(name, data);
            if (step != null && step.CompleteEvent == name && step == _engine.CurrentStep)
                Feedback?.Invoke($"Wrong tool: this step uses the {InstrumentName(step.Instruments[0])}.", false);
        }

        public void Tick(float deltaTime)
        {
            _engine.Tick(deltaTime);
            _elapsedS += deltaTime;
            if (_panelDirty && _steps != null && _steps.panel != null) BuildSteps(_steps);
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
            panel == ContextPanel.Steps || panel == ContextPanel.Help || (panel == ContextPanel.Anatomy && _def.Anatomy.Count > 0);

        public void BuildPanel(ContextPanel panel, VisualElement container)
        {
            container.Clear();
            if (panel == ContextPanel.Steps) BuildSteps(_steps = container);
            else if (panel == ContextPanel.Help) BuildHelp(container);
            else if (panel == ContextPanel.Anatomy) BuildAnatomy(container);
        }

        static Label Text(string s, string cls = null)
        {
            var l = new Label(s);
            l.AddToClassList("sf-text");
            if (cls != null) l.AddToClassList(cls);
            return l;
        }

        GameObject InstrumentNode(string id, string suffix = "")
        {
            var ins = _def.Instruments.Find(i => i.Id == id);
            return ins == null || _modelRoot == null ? null : FindNode(_modelRoot, (ins.TipNode ?? ins.Node) + suffix);
        }

        /// <summary>The instrument this one sits on in the model (catheter on its needle), or null.</summary>
        InstrumentDef CarrierOf(string id)
        {
            var go = InstrumentNode(id);
            return go == null ? null : _def.Instruments.Find(i => i.Id != id && IsUnder(go.transform, i.TipNode ?? i.Node));
        }

        static bool IsUnder(Transform t, string ancestor)
        {
            for (t = t.parent; t != null; t = t.parent) if (t.name == ancestor) return true;
            return false;
        }

        public string InstrumentName(string id) => _def.Instruments.Find(i => i.Id == id)?.Name ?? id;

        /// <summary>Readable name of a zone node: the anatomy entry on that node if any, else the node name without prefix.</summary>
        string NodeName(string node)
        {
            var a = _def.Anatomy.Find(x => x.Node == node);
            if (a != null) return a.Name;
            foreach (var pre in new[] { "guide_", "zone_", "anatomy_" }) if (node.StartsWith(pre)) node = node.Substring(pre.Length);
            node = Regex.Replace(node.Replace('_', ' '), @"\b[a-z]\d+\b", m => m.Value.ToUpperInvariant()); // l3 -> L3
            return char.ToUpperInvariant(node[0]) + node.Substring(1);
        }

        /// <summary>Left panel: every step in order, each with its tool and where that tool goes; the current one is opened up.
        /// Derived only from procedure.json; no clinical logic here.</summary>
        void BuildSteps(VisualElement c)
        {
            c.Clear();
            // Descriptive result only (steps done, mistakes, time): not a validated competence score.
            c.Add(Text($"Done: {_engine.StepIndex} of {_def.Steps.Count}   ·   Mistakes: {_mistakes}", "sf-step__count"));
            VisualElement current = null;
            for (int i = 0; i < _def.Steps.Count; i++)
            {
                var step = _def.Steps[i];
                bool done = i < _engine.StepIndex, now = i == _engine.StepIndex;
                var card = new VisualElement();
                card.AddToClassList("sf-step");
                if (done) card.AddToClassList("sf-step--done");
                if (now) { card.AddToClassList("sf-step--now"); current = card; }
                card.Add(Text((done ? "✓ " : "") + "Step " + (i + 1) + (now ? "  (do this now)" : ""), "sf-step__number"));
                card.Add(Text(step.Title, "sf-step__title"));
                if (now) card.Add(Text(step.Goal));
                if (!done)
                {
                    var zone = TargetZone(step);
                    card.Add(Text("Tool: " + (step.Instruments.Length == 0 ? "none" : InstrumentName(step.Instruments[0])), "sf-step__tool"));
                    if (zone != null) card.Add(Text("Goes to: " + NodeName(zone.Node), "sf-step__tool"));
                }
                if (now)
                {
                    card.Add(Text(HowTo(step), "sf-step__how"));
                    if (step.CompleteEvent == null)
                    {
                        var b = new Button(() => { ConfirmStep(); BuildSteps(c); }) { text = "I have done this step" };
                        b.AddToClassList("sf-btn"); b.AddToClassList("sf-btn--primary");
                        card.Add(b);
                    }
                }
                c.Add(card);
            }
            if (_engine.IsComplete)
            {
                current = Text($"All steps complete: {_mistakes} mistake{(_mistakes == 1 ? "" : "s")}, time {(int)_elapsedS / 60:00}:{(int)_elapsedS % 60:00}.\nPress End session (bottom right) to save your result.", "sf-step__title");
                c.Add(current);
            }
            if (current != null) c.schedule.Execute(() => { if (current.panel != null) c.GetFirstAncestorOfType<ScrollView>()?.ScrollTo(current); }).StartingIn(50);
        }

        string HowTo(StepDef step)
        {
            string tool = step.Instruments.Length == 0 ? null : InstrumentName(step.Instruments[0]);
            var carrier = tool == null ? null : CarrierOf(step.Instruments[0]);
            if (tool == null) return "You only need to look and think here. Press the button when you are ready.";
            if (carrier != null && step.CompleteEvent == null)
                return $"1. It already sits on the {carrier.Name}. Click it in the tools at the side.\n2. Hold W to slide it forward.\n3. Click the {carrier.Name} at the side: it goes back and this part stays.\n4. Press the button.";
            if (step.CompleteEvent == null) return "1. Pick up the tool at the side.\n2. Use it on the model as described above.\n3. Press the button.";
            var zone = TargetZone(step);
            if (zone == null) return $"Completes on event '{step.CompleteEvent}'.";
            string hold = zone.ExitEvent == step.CompleteEvent ? "Hold W to push in, then S to pull back out."
                : InstrumentNode(step.Instruments[0], "_pivot") != null ? "Hold W. The needle rolls along its curve." // W rolls a curved needle instead of pushing it
                : "Hold W to push it in.";
            return ToolIsInPlace ? $"1. Leave the tool where it is. (If you lifted it, set it down on the TARGET.)\n2. {hold}\nStop when the step turns ✓."
                : $"1. Pick up the tool at the side.\n2. Click on the blue TARGET to set it down.\n3. {hold}\nStop when the step turns ✓.";
        }

        /// <summary>True when the current step's text names this part (the words before any bracket).</summary>
        public bool StepMentions(string partName)
        {
            var s = _engine.CurrentStep;
            int bracket = partName.IndexOf(" (", StringComparison.Ordinal);
            string name = bracket > 0 ? partName.Substring(0, bracket) : partName;
            return s != null && (s.Title + " " + s.Goal).IndexOf(name, StringComparison.OrdinalIgnoreCase) >= 0;
        }

        /// <summary>The step before left the tool where this one only has to push it on.</summary>
        public bool ToolIsInPlace
        {
            get
            {
                if (_engine.StepIndex == 0 || _engine.IsComplete) return false;
                var step = _engine.CurrentStep; var last = _def.Steps[_engine.StepIndex - 1];
                return step.CompleteEvent != null && last.CompleteEvent != null && step.Instruments.Length > 0 && last.Instruments.Length > 0
                    && last.Instruments[0] == step.Instruments[0] && InFrontOf(step, last);
            }
        }

        /// <summary>True when pushing the tool on from the last step's target leads to this step's target.</summary>
        bool InFrontOf(StepDef step, StepDef last)
        {
            var to = FindNode(_modelRoot, TargetZone(step).Node); var fromZone = TargetZone(last);
            var from = fromZone == null ? null : FindNode(_modelRoot, fromZone.Node);
            var tool = InstrumentNode(step.Instruments[0]);
            if (to == null || from == null || tool == null) return false;
            var pivot = InstrumentNode(step.Instruments[0], "_pivot");
            if (pivot != null)
            {
                // A curved needle turns about its roll axis, so it can only reach targets straight across that axis.
                var mesh = tool.GetComponent<MeshFilter>();
                if (mesh == null || mesh.sharedMesh == null) return false;
                Vector3 axle = tool.transform.TransformDirection(Vector3.Cross(pivot.transform.localPosition, mesh.sharedMesh.bounds.center));
                return Mathf.Abs(Vector3.Dot((Centre(to) - Centre(from)).normalized, axle.normalized)) < 0.3f;
            }
            var axis = InstrumentNode(step.Instruments[0], "_axis");
            if (axis == null) return false;
            var r = to.GetComponentInChildren<Renderer>(true);
            return r != null && r.bounds.IntersectRay(new Ray(Centre(from), tool.transform.position - axis.transform.position));
        }

        static Vector3 Centre(GameObject go)
        {
            var label = go.transform.Find(go.name + "_label");
            var r = go.GetComponentInChildren<Renderer>(true);
            return label != null ? label.position : r != null ? r.bounds.center : go.transform.position;
        }

        /// <summary>Right panel: how to use the simulation.</summary>
        void BuildHelp(VisualElement c)
        {
            void Item(string title, string text) { c.Add(Text(title, "sf-help__title")); c.Add(Text(text)); }
            Item("1. Pick up a tool", "Click it in the tools at the side, or press its number. Its name goes away while you hold it.");
            Item("2. Set it down", "The tool follows your mouse. Click on the blue TARGET.");
            Item("3. Use it", "Hold W to push in.\nHold S to pull out.\nAdd Shift to go slowly.");
            Item("4. Move it again", "Drag the tool to lift it and set it down somewhere else.");
            Item("5. Put it back", "Click its empty place at the side.");
            Item("Look around", "Turn: drag an empty area\nZoom: mouse wheel\nSlide: drag with the wheel pressed\nReset the view: F");
            if (_anatomy.Count > 0)
            {
                Item("See more", "Press Anatomy at the top to hide parts and look inside. Parts are named when you can see them.");
                c.Add(LabelsToggle());
            }
            if (_def.Errors.Count > 0) Item("Do not touch", "Each of these counts as a mistake:\n• " + string.Join("\n• ", _def.Errors.ConvertAll(e => e.Name)));
            // Validation status shown verbatim: only clinician review may be presented as validated.
            Item("About this content", "Status: " + _def.ValidationStatus + (string.IsNullOrEmpty(_def.Disclaimer) ? "" : "\n" + _def.Disclaimer));
        }

        /// <summary>Name boxes for the anatomy; on by default, switched from the right-side panels.</summary>
        public bool ShowLabels = true;

        /// <summary>Anatomy parts found in the model, with their display names. Guide marks are left out: the one in use is named as the target.</summary>
        public IEnumerable<KeyValuePair<string, GameObject>> LabelledParts
        {
            get { foreach (var a in _def.Anatomy) if (!a.Node.StartsWith("guide_") && _anatomy.TryGetValue(a.Id, out var go)) yield return new KeyValuePair<string, GameObject>(a.Name, go); }
        }

        Toggle LabelsToggle()
        {
            var t = new Toggle("Show part names") { value = ShowLabels };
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
