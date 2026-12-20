// DesktopRigidInteraction.cs
// Mouse + keyboard driver for instruments registered by the procedure module (IRigidInteraction seam), an orbit
// camera that frames the loaded package, and the "where to go" guidance. Tools wait in the tray beside the view and
// are invisible in the scene until the trainee picks one up; one tool is out at a time. No procedure or clinical
// logic: it only moves the kinematic tip bodies; InteractionZones turn contact into procedure events.
//   click a tool in the tray / 1-9   pick it up (again: put it back)     then it follows the mouse, click to set it down
//   drag the tool  lift it and move it     Shift + drag  fine movement without lifting
//   W / S  push in / pull out along the shaft, or along the curve for a tool with a <node>_pivot child
//   drag empty space or right-drag  orbit     middle-drag  pan     wheel  zoom     F  reframe
using System.Collections.Generic;
using SurgiFlow.Runtime.Procedure;
using SurgiFlow.Runtime.Subsystems;
using SurgiFlow.Runtime.UI;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace SurgiFlow.Runtime.Interaction
{
    public sealed class DesktopRigidInteraction : MonoBehaviour, IRigidInteraction
    {
        const int PickLayer = 31; // surface colliders used only for cursor raycasts
        const int ToolLayer = 30; // tool colliders used only to grab a tool with the cursor
        static readonly Color Target = new Color(0.1f, 0.85f, 1f, 1f); // cyan: not used by any anatomy material

        [SerializeField] Camera cam;
        [SerializeField] Transform contentRoot;
        [SerializeField] SimulationShellController shell;
        [SerializeField] SimulationComposition composition;

        sealed class Tool
        {
            public string Id; public Rigidbody Body; public Vector3 Shaft; public Renderer[] Renderers; public Collider Tip;
            // Curved needles: arc centre and roll axis in the body's local space.
            public Transform Pivot; public Vector3 RollAxis;
            public Transform Parent; public Vector3 RestPos; public Quaternion Rest; // local pose in the package
            public Tool Carrier; // the tool this one sits on (catheter on its needle), else null
        }
        readonly List<Tool> _tools = new List<Tool>();
        int _held = -1;
        bool _carrying;      // the held tool follows the mouse and touches nothing
        bool _dropOnRelease; // it was grabbed with a press, so letting go sets it down
        bool _grabbed;       // mouse is down on a tool that is set down
        Vector3 _pivot;
        float _distance = 1f, _yaw = 205f, _pitch = 38f, _size = 0.1f;
        bool _framed, _ready, _dragView;
        Transform _beacon;
        int _hintStep = -1;
        int _onTargetStep = -1; // the step whose target the held tool was set down on

        void Awake()
        {
            if (composition == null) composition = GetComponent<SimulationComposition>();
            composition.Use(this); // before SessionHost begins the procedure, which registers instruments here
            if (cam == null) cam = Camera.main;
            Physics.IgnoreLayerCollision(PickLayer, 0, true); // pick surfaces never touch tips or zones
            Physics.IgnoreLayerCollision(ToolLayer, 0, true);
            if (shell != null) shell.ToolPressed += id => TogglePick(_tools.FindIndex(t => t.Id == id), true);
        }

        public void RegisterInstrument(string instrumentId, Rigidbody body)
        {
            var module = composition.Procedure as DataDrivenProcedureModule;
            var carrier = _tools.Find(t => body.transform.IsChildOf(t.Body.transform));
            // A part that is only ever used together with its carrier (thread, needle holder) is not a tool of its own.
            if (carrier != null && module != null && !module.IsMainTool(instrumentId)) return;

            // Insertion axis: from the mesh's centre toward the node origin, which the export puts at the tip.
            var mf = body.GetComponent<MeshFilter>();
            Vector3 c = mf != null && mf.sharedMesh != null ? mf.sharedMesh.bounds.center : Vector3.up;
            // Optional helper nodes from Blender: the exact shaft direction, and the arc centre of a curved needle.
            var axis = body.transform.Find(body.name + "_axis");
            var pivot = body.transform.Find(body.name + "_pivot");
            if (axis != null) c = axis.localPosition;
            var tool = new Tool
            {
                Id = instrumentId, Body = body, Shaft = c.sqrMagnitude > 1e-12f ? -c.normalized : Vector3.down,
                Renderers = body.GetComponentsInChildren<Renderer>(true), Tip = body.GetComponent<SphereCollider>(), Pivot = pivot,
                Parent = body.transform.parent, RestPos = body.transform.localPosition, Rest = body.transform.localRotation, Carrier = carrier,
            };
            // Positive roll about this axis moves the tip (the origin) away from the rest of the needle.
            if (pivot != null) tool.RollAxis = Vector3.Cross(pivot.localPosition, c).normalized;
            _tools.Add(tool);
            if (carrier == null) Show(tool, false);
        }

        public void UnregisterInstrument(string instrumentId)
        {
            int i = _tools.FindIndex(x => x.Id == instrumentId);
            if (i < 0) return;
            if (_held == i) PutBack();
            else if (_held > i) _held--;
            Show(_tools[i], true);
            _tools.RemoveAt(i);
        }

        // shortcut: no contact query yet (zones report contact as events); implement with Physics.ClosestPoint when haptics need it.
        public bool TryGetContact(string instrumentId, out ContactInfo contact) { contact = default; return false; }

        /// <summary>Visible and touching, or away in the tray.</summary>
        static void Show(Tool t, bool on)
        {
            foreach (var r in t.Renderers) if (r != null && r.transform.IsChildOf(t.Body.transform)) r.enabled = on;
            if (t.Tip != null) t.Tip.enabled = on;
        }

        static bool IsOut(Tool t) => t.Renderers.Length > 0 && t.Renderers[0].enabled;

        static bool IsSlidOff(Tool t) => t.Carrier != null && t.Body.transform.parent != t.Parent;

        /// <summary>Same as pressing the tool in the tray.</summary>
        public void TogglePick(string instrumentId) => TogglePick(_tools.FindIndex(t => t.Id == instrumentId), false);

        /// <summary>Sets the held tool down as if the trainee had clicked exactly on the target.</summary>
        public void SetDownOnTarget()
        {
            var target = (composition.Procedure as DataDrivenProcedureModule)?.CurrentTarget;
            if (_held < 0 || target == null) return;
            Lift(_tools[_held]);
            _tools[_held].Body.transform.position = StartPoint(_tools[_held], target);
            SetDown(_tools[_held]);
        }

        void TogglePick(int i, bool pressed)
        {
            if (i < 0 || i >= _tools.Count || Time.timeScale <= 0f) return;
            // Its carried part was slid off and is staying: the carrier has done its job, so it goes back.
            if (_tools.Exists(t => t.Carrier == _tools[i] && IsSlidOff(t)) && IsOut(_tools[i])) _held = i;
            if (i == _held) PutBack(); else PickUp(i, pressed);
        }

        void PickUp(int i, bool pressed)
        {
            var t = _tools[i];
            if (!IsOut(t) && t.Carrier != null && !IsOut(t.Carrier))
            {
                if (shell != null) shell.ShowToast($"The {Name(t)} sits on the {Name(t.Carrier)}. Pick that up first.", false);
                return;
            }
            // One tool out at a time, so the organ stays visible. A tool and the part it carries are out together.
            while (_held >= 0 && _tools[_held].Carrier != t && t.Carrier != _tools[_held]) PutBack();
            _held = i;
            _grabbed = false;
            if (!IsOut(t)) { Rest(t); Lift(t); Show(t, false); _dropOnRelease = pressed; }
            else _carrying = false;
            var module = composition.Procedure as DataDrivenProcedureModule;
            if (shell != null && module != null && module.CurrentStepInstruments.Length > 0 && System.Array.IndexOf(module.CurrentStepInstruments, t.Id) < 0)
                shell.ShowToast($"Step {module.StepIndex + 1} uses the {module.InstrumentName(module.CurrentStepInstruments[0])}, not the {Name(t)}.", false);
            Refresh();
        }

        void PutBack()
        {
            if (_held < 0) return;
            var t = _tools[_held];
            _held = -1;
            _carrying = _grabbed = false;
            if (t.Carrier != null)
            {
                Rest(t);
                if (!IsOut(t.Carrier)) Show(t, false);
                else _held = _tools.IndexOf(t.Carrier); // back on its carrier, which is still out
            }
            else Show(t, false); // a part that was slid off (catheter) is no longer a child and stays where it is
            Refresh();
        }

        static void Rest(Tool t)
        {
            t.Body.transform.SetParent(t.Parent, false);
            t.Body.transform.localPosition = t.RestPos;
            t.Body.transform.localRotation = t.Rest;
        }

        /// <summary>Takes the tool off the organ: it follows the mouse and cannot touch anything until it is set down.</summary>
        void Lift(Tool t)
        {
            _carrying = true;
            _onTargetStep = -1;
            if (t.Tip != null) t.Tip.enabled = false;
            if (t.Pivot != null) t.Body.transform.localRotation = t.Rest; // re-grip the needle for the next bite
        }

        void SetDown(Tool t)
        {
            _carrying = _dropOnRelease = false;
            Show(t, true);
            TrySnap(t);
            Refresh();
        }

        const float SnapPixels = 70f; // at 1080p
        Vector3? _targetAt;

        /// <summary>Set down on the target marker: line the tool up so that pushing it along its shaft leads to the target.</summary>
        void TrySnap(Tool t)
        {
            var module = composition.Procedure as DataDrivenProcedureModule;
            var target = module?.CurrentTarget;
            if (target == null || System.Array.IndexOf(module.CurrentStepInstruments, t.Id) < 0) return;
            Vector3 start = StartPoint(t, target);
            Vector2 d = cam.WorldToScreenPoint(start) - cam.WorldToScreenPoint(t.Body.transform.position);
            if (d.magnitude > SnapPixels * Screen.height / 1080f) return;
            t.Body.transform.position = start;
            _onTargetStep = module.StepIndex;
        }

        /// <summary>Where the tip has to be set down so that pushing the tool in leads to the target.</summary>
        Vector3 StartPoint(Tool t, GameObject target)
        {
            float gap = _size * 0.004f;
            Vector3 at = TargetPoint(target);
            if (t.Pivot != null) return new Vector3(at.x, RendererBounds(target).max.y + _size * 0.006f, at.z); // clear of the mark: only W may push it in
            Vector3 dir = (t.Parent.rotation * t.Rest * t.Shaft).normalized;
            float reach = _size * 0.2f;
            // On the first surface in front of the target; with nothing in front, a little way off it.
            return Physics.Raycast(at - dir * reach, dir, out var hit, reach, 1 << PickLayer, QueryTriggerInteraction.Ignore)
                ? hit.point - dir * gap : at - dir * _size * 0.06f;
        }

        string Name(Tool t) => (composition.Procedure as DataDrivenProcedureModule)?.InstrumentName(t.Id) ?? t.Id.Replace('-', ' ');

        static Bounds RendererBounds(GameObject go)
        {
            var rs = go.GetComponentsInChildren<Renderer>(true);
            Bounds b = rs.Length > 0 ? rs[0].bounds : new Bounds(go.transform.position, Vector3.zero);
            foreach (var r in rs) b.Encapsulate(r.bounds);
            return b;
        }

        static Vector3 TargetPoint(GameObject target) => LabelPoint(target, RendererBounds(target).center);

        /// <summary>Where a part's name or target arrow points: its <c>&lt;node&gt;_label</c> child from Blender, else <paramref name="fallback"/>.</summary>
        static Vector3 LabelPoint(GameObject part, Vector3 fallback)
        {
            var t = part.transform.Find(part.name + "_label");
            return t != null ? t.position : fallback;
        }

        /// <summary>Where a name's line can end on a part, in the part's own space, nearest to its label point first.</summary>
        sealed class PartSpots { public Vector3[] Spots; public int Visible = -1; }
        readonly Dictionary<GameObject, PartSpots> _parts = new Dictionary<GameObject, PartSpots>();
        int _partTurn;

        // Names of the anatomy parts, after the camera has moved this frame.
        void LateUpdate()
        {
            var module = composition.Procedure as DataDrivenProcedureModule;
            if (module == null || shell == null || cam == null || !_ready) return;
            int i = 0, count = 0;
            foreach (var part in module.LabelledParts)
            {
                var go = part.Value;
                count++;
                if (!_parts.TryGetValue(go, out var spots)) { _parts[go] = spots = FindSpots(go); spots.Visible = VisibleSpot(go, spots); }
                else if (i == _partTurn) spots.Visible = VisibleSpot(go, spots); // one part per frame is quick enough and costs little
                i++;
                // Only what can be seen gets a name: a line to a part under the skin would end on the skin. A part the step talks about is always named.
                int spot = spots.Visible >= 0 ? spots.Visible : module.StepMentions(part.Key) ? 0 : -1;
                bool show = module.ShowLabels && go.activeInHierarchy && spot >= 0 && spots.Spots.Length > 0 && go != module.CurrentTarget;
                shell.SetLabel("part:" + part.Key, show ? cam.WorldToScreenPoint(go.transform.TransformPoint(spots.Spots[spot])) : (Vector3?)null, part.Key, false);
            }
            _partTurn = count == 0 ? 0 : (_partTurn + 1) % count;
            shell.SetLabel("target", _targetAt.HasValue ? cam.WorldToScreenPoint(_targetAt.Value) : (Vector3?)null, "TARGET\n" + module.TargetName, true);
            shell.LayOutLabels();
        }

        static PartSpots FindSpots(GameObject go)
        {
            Vector3 label = go.transform.InverseTransformPoint(TargetPoint(go));
            var all = new List<Vector3>();
            foreach (var mf in go.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.sharedMesh == null) continue;
                var v = mf.sharedMesh.vertices;
                for (int i = 0; i < v.Length; i += Mathf.Max(1, v.Length / 40)) all.Add(go.transform.InverseTransformPoint(mf.transform.TransformPoint(v[i])));
            }
            all.Sort((a, b) => (a - label).sqrMagnitude.CompareTo((b - label).sqrMagnitude));
            all.Insert(0, label);
            return new PartSpots { Spots = all.ToArray() };
        }

        int VisibleSpot(GameObject go, PartSpots p)
        {
            if (!go.activeInHierarchy) return -1;
            if (p.Visible >= 0 && CanSee(go, p.Spots[p.Visible])) return p.Visible; // the line does not jump around while turning
            for (int i = 0; i < p.Spots.Length; i++) if (CanSee(go, p.Spots[i])) return i;
            return -1;
        }

        bool CanSee(GameObject go, Vector3 local)
        {
            Vector3 eye = cam.transform.position, to = go.transform.TransformPoint(local) - eye;
            float left = to.magnitude;
            Vector3 dir = to / left;
            for (int layers = 0; layers < 4; layers++)
            {
                if (!Physics.Raycast(eye, dir, out var hit, left, 1 << PickLayer, QueryTriggerInteraction.Ignore)) return true;
                if (hit.transform.IsChildOf(go.transform) || hit.distance > left - _size * 0.002f) return true;
                var r = hit.collider.GetComponentInParent<Renderer>();
                if (r == null || r.sharedMaterial == null || r.sharedMaterial.renderQueue < (int)RenderQueue.Transparent) return false;
                float step = hit.distance + _size * 0.001f; // see-through (fluid, fat, plastic): look behind it
                eye += dir * step; left -= step;
            }
            return false;
        }

        /// <summary>Tray cards and the one-line hint at the bottom.</summary>
        void Refresh()
        {
            if (shell == null) return;
            var module = composition.Procedure as DataDrivenProcedureModule;
            var wanted = module?.CurrentStepInstruments ?? System.Array.Empty<string>();
            string first = wanted.Length > 0 ? wanted[0] : null;
            for (int i = 0; i < _tools.Count; i++) 
            {
                bool away = i == _held || (_tools[i].Carrier == null ? IsOut(_tools[i]) : IsSlidOff(_tools[i]));
                shell.SetToolState(_tools[i].Id, away, _tools[i].Id == first && i != _held);
            }

            string hint;
            if (_held < 0 && _tools.Exists(t => t.Id == first && IsSlidOff(t))) hint = "The " + module.InstrumentName(first) + " is in place";
            else if (_held < 0) hint = first != null && _tools.Exists(t => t.Id == first) ? "Pick up the " + module.InstrumentName(first) + " from the tools at the side" : "No tool needed for this step";
            else if (_carrying) hint = "In your hand: " + Name(_tools[_held]) + ".  " + (module?.CurrentTarget != null ? "Click on the blue TARGET to set it down" : "Click where you want to set it down");
            else if (module?.CurrentTarget != null && _tools[_held].Id == first && _onTargetStep != module.StepIndex)
                hint = Name(_tools[_held]) + " is not on the target.  Drag it onto the blue TARGET";
            else hint = Name(_tools[_held]) + ":  hold W to push in,  S to pull out,  drag to move it";
            shell.SetInstrument(hint);
        }

        void Update()
        {
            if (!_framed) TryFrame();
            if (!_ready && _framed && _tools.Count > 0) { _ready = true; BuildPickSurfaces(); BuildTray(); Refresh(); }
            var module = composition.Procedure as DataDrivenProcedureModule;
            if (module != null) FollowStep(module);

            var mouse = Mouse.current; var kb = Keyboard.current;
            if (mouse == null || kb == null || cam == null) { UpdateCamera(); return; }

            bool fine = kb.shiftKey.isPressed;
            if (kb.fKey.wasPressedThisFrame) _framed = false;
            for (int k = 0; k < 9 && k < _tools.Count; k++)
                if (kb[Key.Digit1 + k].wasPressedThisFrame) TogglePick(k, false);

            Vector2 pos = mouse.position.ReadValue(), delta = mouse.delta.ReadValue();
            bool inView = shell == null || shell.IsOverViewport(pos);
            if (mouse.leftButton.wasPressedThisFrame && inView)
            {
                if (_carrying) { Follow(_tools[_held], pos); SetDown(_tools[_held]); }
                else if (HeldToolAt(cam.ScreenPointToRay(pos))) _grabbed = true;
                else _dragView = true;
            }
            if (!mouse.leftButton.isPressed)
            {
                _dragView = _grabbed = false;
                if (_carrying && _dropOnRelease) { if (inView) SetDown(_tools[_held]); else _dropOnRelease = false; } // a plain click on the tray: keep carrying
            }

            if (_dragView || (mouse.rightButton.isPressed && inView)) { _yaw += delta.x * 0.3f; _pitch = Mathf.Clamp(_pitch - delta.y * 0.3f, -85f, 85f); }
            if (mouse.middleButton.isPressed && inView) _pivot -= (cam.transform.right * delta.x + cam.transform.up * delta.y) * _distance * 0.0015f;
            float wheel = mouse.scroll.ReadValue().y;
            if (inView && Mathf.Abs(wheel) > 0.01f) _distance = Mathf.Clamp(_distance * (wheel > 0 ? 0.9f : 1.1f), _size * 0.05f, _size * 20f);

            if (Time.timeScale > 0f && _held >= 0)
            {
                var tool = _tools[_held];
                var t = tool.Body.transform;
                if (_grabbed && delta.sqrMagnitude > 0f)
                {
                    Detach(tool);
                    if (fine)
                    {
                        // Pixels to metres at the tool's depth, at 1/5 speed; the tip keeps touching.
                        float depth = Vector3.Dot(t.position - cam.transform.position, cam.transform.forward);
                        float perPixel = 2f * depth * Mathf.Tan(cam.fieldOfView * 0.5f * Mathf.Deg2Rad) / cam.pixelHeight;
                        t.position += (cam.transform.right * delta.x + cam.transform.up * delta.y) * perPixel * 0.2f;
                    }
                    else { Lift(tool); _grabbed = false; _dropOnRelease = true; Refresh(); }
                }
                if (_carrying && inView && !mouse.rightButton.isPressed && (delta.sqrMagnitude > 0f || !IsOut(tool))) Follow(tool, pos);

                float dt = Mathf.Min(Time.unscaledDeltaTime, 0.05f); // a stalled frame must not jump the tip over a thin target
                float adv = (kb.wKey.isPressed ? 1f : 0f) - (kb.sKey.isPressed ? 1f : 0f);
                if (adv != 0f && _carrying) { if (IsOut(tool)) SetDown(tool); else adv = 0f; }
                if (adv != 0f) Detach(tool);
                if (adv != 0f && tool.Pivot != null)
                {
                    float degPerS = _size * (fine ? 0.008f : 0.04f) / tool.Pivot.localPosition.magnitude * Mathf.Rad2Deg; // same tip speed as a straight tool
                    t.RotateAround(tool.Pivot.position, t.TransformDirection(tool.RollAxis), adv * degPerS * dt);
                }
                else if (adv != 0f) t.position += t.TransformDirection(tool.Shaft).normalized * adv * _size * (fine ? 0.008f : 0.04f) * dt;
            }
            UpdateCamera();
        }

        void UpdateCamera()
        {
            if (cam == null) return;
            if (shell != null) cam.rect = shell.ViewportRect; // the organ is centred between the panels
            cam.transform.rotation = Quaternion.Euler(_pitch, _yaw, 0f);
            cam.transform.position = _pivot - cam.transform.forward * _distance;
        }

        /// <summary>A part slid off its carrier stays behind when the carrier is withdrawn.</summary>
        void Detach(Tool t)
        {
            if (t.Carrier != null && !IsSlidOff(t)) t.Body.transform.SetParent(contentRoot, true);
        }

        /// <summary>The carried tool's tip rests just above the surface under the cursor, or beside the organ when there is none.</summary>
        void Follow(Tool t, Vector2 pos)
        {
            var ray = cam.ScreenPointToRay(pos);
            if (Physics.Raycast(ray, out var surf, _size * 50f, 1 << PickLayer, QueryTriggerInteraction.Ignore))
                t.Body.transform.position = surf.point + surf.normal * (_size * 0.004f);
            else if (new Plane(-cam.transform.forward, _pivot).Raycast(ray, out float d)) t.Body.transform.position = ray.GetPoint(d);
            foreach (var r in t.Renderers) r.enabled = true; // hidden until the cursor has left the tray
        }

        bool HeldToolAt(Ray ray)
        {
            if (_held < 0) return false;
            // The cast starts outside the model; its radius makes thin needles easy to grab.
            foreach (var hit in Physics.SphereCastAll(ray, _distance * 0.012f, _size * 50f, 1 << ToolLayer, QueryTriggerInteraction.Ignore))
                if (hit.collider.transform.IsChildOf(_tools[_held].Body.transform)) return true; // tools in the tray are skipped
            return false;
        }

        /// <summary>Exact (non-convex) copies of every visible mesh, for cursor raycasts only: anatomy on PickLayer, tools on ToolLayer.</summary>
        void BuildPickSurfaces()
        {
            foreach (var mf in contentRoot.GetComponentsInChildren<MeshFilter>())
            {
                if (mf.sharedMesh == null) continue;
                bool tool = _tools.Exists(x => mf.transform.IsChildOf(x.Body.transform));
                var r = mf.GetComponent<Renderer>();
                if (r == null || (!tool && !r.enabled)) continue;
                var go = new GameObject("pick_surface") { layer = tool ? ToolLayer : PickLayer };
                go.transform.SetParent(mf.transform, false);
                go.AddComponent<MeshCollider>().sharedMesh = mf.sharedMesh;
            }
        }

        // ---- tool tray pictures ----

        const int PhotoLayer = 29;
        readonly List<RenderTexture> _photos = new List<RenderTexture>();

        void BuildTray()
        {
            if (shell == null) return;
            var module = composition.Procedure as DataDrivenProcedureModule;
            var camGo = new GameObject("tool_photo_camera");
            var photo = camGo.AddComponent<Camera>();
            photo.enabled = false; photo.orthographic = true; photo.cullingMask = 1 << PhotoLayer;
            photo.clearFlags = CameraClearFlags.SolidColor; photo.backgroundColor = SimulationShellController.ToolPhotoBackground;
            shell.ClearTray();
            for (int i = 0; i < _tools.Count; i++)
                shell.AddTool(_tools[i].Id, i + 1, Name(_tools[i]), module?.CarriedParts(_tools[i].Id), Photograph(photo, _tools[i]));
            Destroy(camGo);
        }

        /// <summary>One picture of the real model, so the tray shows exactly the tool that will be in the hand.</summary>
        Texture Photograph(Camera photo, Tool t)
        {
            var rt = new RenderTexture(280, 170, 24) { antiAliasing = 4 };
            _photos.Add(rt);
            var own = t.Body.GetComponent<Renderer>();
            Bounds all = RendererBounds(t.Body.gameObject), focus = own != null ? own.bounds : all;
            // Long shafts all look alike: show the working end.
            bool whole = all.size.magnitude < focus.size.magnitude * 3.5f;
            Vector3 centre = whole ? all.center : focus.center;
            float half = (whole ? all.size.magnitude : focus.size.magnitude * 1.8f) * 0.5f;

            Vector3 shaft = t.Body.transform.TransformDirection(t.Shaft).normalized;
            Vector3 side = Vector3.Cross(shaft, Mathf.Abs(shaft.y) > 0.9f ? Vector3.forward : Vector3.up).normalized;
            photo.transform.rotation = Quaternion.LookRotation(side, Vector3.Cross(side, shaft)) * Quaternion.Euler(0f, 0f, 25f);
            photo.transform.position = centre - photo.transform.forward * half * 4f;
            photo.orthographicSize = half * 0.62f;
            photo.nearClipPlane = half * 0.5f; photo.farClipPlane = half * 8f;
            photo.targetTexture = rt;

            var layers = System.Array.ConvertAll(t.Renderers, r => r.gameObject.layer);
            var shown = System.Array.ConvertAll(t.Renderers, r => r.enabled);
            foreach (var r in t.Renderers) { r.gameObject.layer = PhotoLayer; r.enabled = true; }
            photo.Render();
            for (int i = 0; i < t.Renderers.Length; i++) { t.Renderers[i].gameObject.layer = layers[i]; t.Renderers[i].enabled = shown[i]; }
            photo.targetTexture = null;
            return rt;
        }

        /// <summary>Keeps a small blue marker on the step's target; its name is in a box beside the organ (LateUpdate).</summary>
        void FollowStep(DataDrivenProcedureModule module)
        {
            if (module.StepIndex != _hintStep)
            {
                if (_onTargetStep == _hintStep && module.ToolIsInPlace) _onTargetStep = module.StepIndex; // pushed on from the last target
                _hintStep = module.StepIndex;
                Refresh();
            }
            var target = module.CurrentTarget;
            // Until the step's tool is set down the marker shows where to set it down; after that, where its tip must get to.
            var tool = target == null ? null : _tools.Find(t => t.Id == (module.CurrentStepInstruments.Length > 0 ? module.CurrentStepInstruments[0] : null));
            bool inPlace = tool == null || (_held >= 0 && _tools[_held] == tool && !_carrying && _onTargetStep == module.StepIndex);
            _targetAt = target == null || !_ready ? (Vector3?)null : inPlace ? TargetPoint(target) : StartPoint(tool, target);
            if (_targetAt == null) { if (_beacon != null) _beacon.gameObject.SetActive(false); return; }
            if (_beacon == null) CreateBeacon();
            float s = Mathf.Clamp(RendererBounds(target).size.magnitude * 0.25f, _size * 0.012f, _size * 0.025f) * (1f + 0.25f * Mathf.Sin(Time.unscaledTime * 5f));
            _beacon.gameObject.SetActive(true);
            _beacon.position = _targetAt.Value; _beacon.localScale = Vector3.one * s;
        }

        void CreateBeacon()
        {
            var shader = Shader.Find("Shader Graphs/glTF-unlit") ?? Shader.Find("Universal Render Pipeline/Unlit");
            var mat = new Material(shader);
            mat.SetColor("baseColorFactor", Target); mat.SetColor("_BaseColor", Target);
            _beacon = Primitive(PrimitiveType.Sphere, "target_beacon", mat);
        }

        static Transform Primitive(PrimitiveType type, string name, Material mat)
        {
            var go = GameObject.CreatePrimitive(type);
            go.name = name;
            Destroy(go.GetComponent<Collider>()); // visual only: must never trigger zones
            go.GetComponent<Renderer>().sharedMaterial = mat;
            return go.transform;
        }

        UniversalRenderPipelineAsset _urp;
        float _urpShadowDistance;

        /// <summary>Packages range from a tooth to an abdomen, so the one shadow map is fitted to the loaded model.</summary>
        void FitShadows(float distance)
        {
            if (_urp == null)
            {
                _urp = GraphicsSettings.currentRenderPipeline as UniversalRenderPipelineAsset;
                if (_urp == null) return;
                _urpShadowDistance = _urp.shadowDistance;
            }
            _urp.shadowDistance = distance;
        }

        void OnDestroy()
        {
            if (_urp != null) _urp.shadowDistance = _urpShadowDistance; // the asset is shared; in the Editor the change would stick
            foreach (var rt in _photos) if (rt != null) rt.Release();
        }

        void TryFrame()
        {
            if (contentRoot == null || cam == null) return;
            var rs = contentRoot.GetComponentsInChildren<Renderer>();
            if (rs.Length == 0) return;
            // Frame the anatomy, not the tools or the drapes and table around it.
            var main = System.Array.FindAll(rs, r => !r.name.StartsWith("environment_") && !_tools.Exists(t => r.transform.IsChildOf(t.Body.transform)));
            if (main.Length > 0) rs = main;
            var b = rs[0].bounds;
            foreach (var r in rs) b.Encapsulate(r.bounds);
            _pivot = b.center;
            _size = Mathf.Max(b.size.magnitude, 0.01f);
            _distance = _size * 0.85f / Mathf.Tan(cam.fieldOfView * 0.5f * Mathf.Deg2Rad);
            cam.nearClipPlane = _size * 0.002f; cam.farClipPlane = _size * 50f;
            FitShadows(_size * 6f);
            _framed = true;
            Refresh();
        }
    }
}
