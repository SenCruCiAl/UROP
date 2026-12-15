// DesktopRigidInteraction.cs
// Mouse + keyboard driver for instruments registered by the procedure module (IRigidInteraction seam), an orbit
// camera that frames the loaded package, and the "where to go" guidance: the current step's instrument is picked
// automatically and its target node gets a pulsing green beacon. No procedure or clinical logic: it only moves the
// kinematic tip bodies; InteractionZones turn contact into procedure events.
//   click a tool / 1-9 / Tab  pick it (glows yellow)     drag it  tip slides over the surface under the cursor
//   W / S  push in / pull out along the shaft, or along the curve for a tool with a <node>_pivot child     Shift  fine (plane) movement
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
        static readonly Color Selected = new Color(1f, 0.82f, 0.2f, 1f);
        static readonly Color Target = new Color(0.1f, 0.85f, 1f, 1f); // cyan: not used by any anatomy material
        bool _hasTarget;

        [SerializeField] Camera cam;
        [SerializeField] Transform contentRoot;
        [SerializeField] SimulationShellController shell;
        [SerializeField] SimulationComposition composition;

        sealed class Tool
        {
            public string Id; public Rigidbody Body; public Vector3 Shaft; public Renderer[] Renderers;
            // Curved needles: arc centre and roll axis in the body's local space, and the unrolled pose.
            public Transform Pivot; public Vector3 RollAxis; public Quaternion Rest;
        }
        readonly List<Tool> _tools = new List<Tool>();
        int _selected = -1, _lastStep = -1;
        Vector3 _pivot;
        float _distance = 1f, _yaw = 205f, _pitch = 38f, _size = 0.1f;
        bool _framed, _surfacesReady, _dragTool, _dragView;
        Transform _beacon, _beam;
        MaterialPropertyBlock _mpb;

        void Awake()
        {
            if (composition == null) composition = GetComponent<SimulationComposition>();
            composition.Use(this); // before SessionHost begins the procedure, which registers instruments here
            if (cam == null) cam = Camera.main;
            _mpb = new MaterialPropertyBlock();
            Physics.IgnoreLayerCollision(PickLayer, 0, true); // pick surfaces never touch tips or zones
        }

        public void RegisterInstrument(string instrumentId, Rigidbody body)
        {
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
                Renderers = body.GetComponentsInChildren<Renderer>(true), Pivot = pivot, Rest = body.transform.localRotation,
            };
            // Positive roll about this axis moves the tip (the origin) away from the rest of the needle.
            if (pivot != null) tool.RollAxis = Vector3.Cross(pivot.localPosition, c).normalized;
            _tools.Add(tool);
            if (_selected < 0) Select(0);
        }

        public void UnregisterInstrument(string instrumentId)
        {
            int i = _tools.FindIndex(x => x.Id == instrumentId);
            if (i < 0) return;
            Tint(_tools[i], null);
            _tools.RemoveAt(i);
            _selected = -1;
            if (_tools.Count > 0) Select(0);
        }

        // shortcut: no contact query yet (zones report contact as events); implement with Physics.ClosestPoint when haptics need it.
        public bool TryGetContact(string instrumentId, out ContactInfo contact) { contact = default; return false; }

        void Select(int i)
        {
            if (_selected >= 0 && _selected < _tools.Count) Tint(_tools[_selected], null);
            _selected = i;
            if (i >= 0) Tint(_tools[i], Selected);
            UpdateHint();
        }

        /// <summary>Where a part's name or target arrow points: its <c>&lt;node&gt;_label</c> child from Blender, else <paramref name="fallback"/>.</summary>
        static Vector3 LabelPoint(GameObject part, Vector3 fallback)
        {
            var t = part.transform.Find(part.name + "_label");
            return t != null ? t.position : fallback;
        }

        static readonly Color PartTag = new Color(0.93f, 0.94f, 0.96f, 0.92f);
        readonly Dictionary<GameObject, Renderer[]> _partRenderers = new Dictionary<GameObject, Renderer[]>();

        // Name tags on anatomy parts, after the camera has moved this frame.
        void LateUpdate()
        {
            var module = composition.Procedure as DataDrivenProcedureModule;
            if (module == null || shell == null || cam == null) return;
            foreach (var part in module.LabelledParts)
            {
                var go = part.Value;
                Vector3? at = null;
                if (module.ShowLabels && _framed && go.activeInHierarchy)
                {
                    if (!_partRenderers.TryGetValue(go, out var rs)) _partRenderers[go] = rs = go.GetComponentsInChildren<Renderer>(true);
                    bool any = false; Bounds b = default;
                    foreach (var r in rs) { if (!r.enabled || !r.gameObject.activeInHierarchy) continue; if (any) b.Encapsulate(r.bounds); else { b = r.bounds; any = true; } }
                    if (any) at = cam.WorldToScreenPoint(LabelPoint(go, b.center));
                }
                shell.SetPointer("part:" + part.Key, at, part.Key, PartTag, false, true);
            }
            shell.DeclutterSmallPointers();
        }

        void UpdateHint()
        {
            if (shell == null) return;
            string holding = _selected < 0 ? "No tool picked" : "Holding: " + _tools[_selected].Id.Replace('-', ' ');
            shell.SetInstrument(_hasTarget
                ? holding + "   ·   drag its tip to the blue ▼ TARGET arrow, then W to push in, S to pull out"
                : holding + "   ·   this step has no target: do it, then click Mark step complete (right panel)");
        }

        void Tint(Tool t, Color? color)
        {
            // Only the picked part glows: what it carries (needle holder, thread, catheter) keeps its own material.
            var own = t.Body.GetComponent<Renderer>();
            foreach (var r in own != null ? new[] { own } : t.Renderers)
            {
                if (color == null) { r.SetPropertyBlock(null); continue; }
                r.GetPropertyBlock(_mpb);
                _mpb.SetColor("baseColorFactor", color.Value); // glTFast shader graphs
                _mpb.SetColor("_BaseColor", color.Value);      // URP Lit fallback
                r.SetPropertyBlock(_mpb);
            }
        }

        void Update()
        {
            if (!_framed) TryFrame();
            if (!_surfacesReady && _framed && _tools.Count > 0) BuildPickSurfaces();
            var module = composition.Procedure as DataDrivenProcedureModule;
            if (module != null) FollowStep(module);

            var mouse = Mouse.current; var kb = Keyboard.current;
            if (mouse == null || kb == null || cam == null) { UpdateCamera(); return; }

            bool fine = kb.shiftKey.isPressed;
            if (kb.fKey.wasPressedThisFrame) _framed = false;
            if (kb.tabKey.wasPressedThisFrame && _tools.Count > 0) Select((_selected + 1) % _tools.Count);
            for (int k = 0; k < 9 && k < _tools.Count; k++)
                if (kb[Key.Digit1 + k].wasPressedThisFrame) Select(k);

            Vector2 pos = mouse.position.ReadValue(), delta = mouse.delta.ReadValue();
            // shortcut: clicks on the UI Toolkit panels also reach the scene; add a panel pick test if that gets in the way.
            if (mouse.leftButton.wasPressedThisFrame)
            {
                int hit = PickTool(cam.ScreenPointToRay(pos));
                if (hit >= 0) { if (hit != _selected) Select(hit); _dragTool = true; }
                else _dragView = true;
            }
            if (!mouse.leftButton.isPressed) _dragTool = _dragView = false;

            if (_dragView || mouse.rightButton.isPressed) { _yaw += delta.x * 0.3f; _pitch = Mathf.Clamp(_pitch - delta.y * 0.3f, -85f, 85f); }
            if (mouse.middleButton.isPressed) _pivot -= (cam.transform.right * delta.x + cam.transform.up * delta.y) * _distance * 0.0015f;
            float wheel = mouse.scroll.ReadValue().y;
            if (Mathf.Abs(wheel) > 0.01f) _distance = Mathf.Clamp(_distance * (wheel > 0 ? 0.9f : 1.1f), _size * 0.05f, _size * 20f);

            if (Time.timeScale > 0f && _selected >= 0)
            {
                var tool = _tools[_selected];
                var t = tool.Body.transform;
                if (_dragTool && delta.sqrMagnitude > 0f)
                {
                    if (!fine && Physics.Raycast(cam.ScreenPointToRay(pos), out var surf, _size * 50f, 1 << PickLayer, QueryTriggerInteraction.Ignore))
                    {
                        t.position = surf.point + surf.normal * (_size * 0.004f); // rest the tip just above the surface; W pushes it in
                        if (tool.Pivot != null) t.localRotation = tool.Rest; // re-grip the needle for the next bite
                    }
                    else
                    {
                        // Pixels to metres at the tool's depth, so the tip follows the cursor; Shift = 1/5 speed.
                        float depth = Vector3.Dot(t.position - cam.transform.position, cam.transform.forward);
                        float perPixel = 2f * depth * Mathf.Tan(cam.fieldOfView * 0.5f * Mathf.Deg2Rad) / Screen.height;
                        t.position += (cam.transform.right * delta.x + cam.transform.up * delta.y) * perPixel * (fine ? 0.2f : 1f);
                    }
                }
                float dt = Mathf.Min(Time.unscaledDeltaTime, 0.05f); // a stalled frame must not jump the tip over a thin target
                float adv = (kb.wKey.isPressed ? 1f : 0f) - (kb.sKey.isPressed ? 1f : 0f);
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
            cam.transform.rotation = Quaternion.Euler(_pitch, _yaw, 0f);
            cam.transform.position = _pivot - cam.transform.forward * _distance;
        }

        /// <summary>The picked tool if the ray passes through it, so a carried part does not steal the click; otherwise the nearest
        /// tool whose (slightly enlarged) renderer bounds the ray passes through, so thin needles are clickable.</summary>
        int PickTool(Ray ray)
        {
            int best = -1; float bestD = float.MaxValue, pad = _size * 0.01f;
            for (int i = 0; i < _tools.Count; i++)
                foreach (var r in _tools[i].Renderers)
                {
                    var b = r.bounds; b.Expand(pad);
                    if (!b.IntersectRay(ray, out float d)) continue;
                    if (i == _selected) return i;
                    if (d < bestD) { bestD = d; best = i; }
                }
            return best;
        }

        /// <summary>Exact (non-convex) copies of every visible non-tool mesh on PickLayer, for cursor raycasts only.</summary>
        void BuildPickSurfaces()
        {
            _surfacesReady = true;
            foreach (var mf in contentRoot.GetComponentsInChildren<MeshFilter>())
            {
                if (mf.sharedMesh == null || _tools.Exists(x => mf.transform == x.Body.transform || mf.transform.IsChildOf(x.Body.transform))) continue;
                var r = mf.GetComponent<Renderer>();
                if (r == null || !r.enabled) continue;
                var go = new GameObject("pick_surface") { layer = PickLayer };
                go.transform.SetParent(mf.transform, false);
                go.AddComponent<MeshCollider>().sharedMesh = mf.sharedMesh;
            }
        }

        /// <summary>On each new step pick its instrument; keep the green beacon on the step's target node.</summary>
        void FollowStep(DataDrivenProcedureModule module)
        {
            if (module.StepIndex != _lastStep && _tools.Count > 0)
            {
                _lastStep = module.StepIndex;
                foreach (string id in module.CurrentStepInstruments)
                {
                    int i = _tools.FindIndex(x => x.Id == id);
                    if (i >= 0) { Select(i); break; }
                }
            }

            var target = module.CurrentTarget;
            if ((target != null) != _hasTarget) { _hasTarget = target != null; UpdateHint(); }

            // Yellow arrow under the picked tool's tip (the node origin is the tip).
            if (shell != null)
                shell.SetPointer("tool", _selected >= 0 && _framed ? cam.WorldToScreenPoint(_tools[_selected].Body.transform.position) : (Vector3?)null,
                    "your tool's tip", Selected, true);

            if (target == null || !_framed)
            {
                if (_beacon != null) { _beacon.gameObject.SetActive(false); _beam.gameObject.SetActive(false); }
                if (shell != null) shell.SetPointer("target", null, null, Target, false);
                return;
            }
            if (_beacon == null) CreateBeacon();

            var rs = target.GetComponentsInChildren<Renderer>(true);
            Bounds b = rs.Length > 0 ? rs[0].bounds : new Bounds(target.transform.position, Vector3.zero);
            foreach (var r in rs) b.Encapsulate(r.bounds);
            Vector3 at = LabelPoint(target, b.center);
            float s = Mathf.Clamp(b.size.magnitude * 0.25f, _size * 0.012f, _size * 0.035f) * (1f + 0.25f * Mathf.Sin(Time.unscaledTime * 5f));
            _beacon.gameObject.SetActive(true); _beam.gameObject.SetActive(true);
            _beacon.position = at; _beacon.localScale = Vector3.one * s;
            // A thin vertical beam so the target is findable even when it sits inside other anatomy.
            float len = _size * 0.25f;
            _beam.position = at + Vector3.up * len * 0.5f;
            _beam.localScale = new Vector3(s * 0.15f, len * 0.5f, s * 0.15f);
            if (shell != null) shell.SetPointer("target", cam.WorldToScreenPoint(at), "TARGET: put the tip here", Target, false);
        }

        void CreateBeacon()
        {
            var shader = Shader.Find("Shader Graphs/glTF-unlit") ?? Shader.Find("Universal Render Pipeline/Unlit");
            var mat = new Material(shader);
            mat.SetColor("baseColorFactor", Target); mat.SetColor("_BaseColor", Target);
            _beacon = Primitive(PrimitiveType.Sphere, "target_beacon", mat);
            _beam = Primitive(PrimitiveType.Cylinder, "target_beam", mat);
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
        }

        void TryFrame()
        {
            if (contentRoot == null || cam == null) return;
            var rs = contentRoot.GetComponentsInChildren<Renderer>();
            if (rs.Length == 0) return;
            // Frame the anatomy and tools, not the drapes and table around them or long handles carried by a tool.
            var main = System.Array.FindAll(rs, r => !r.name.StartsWith("environment_")
                && !_tools.Exists(t => r.transform != t.Body.transform && r.transform.IsChildOf(t.Body.transform)));
            if (main.Length > 0) rs = main;
            var b = rs[0].bounds;
            foreach (var r in rs) b.Encapsulate(r.bounds);
            _pivot = b.center;
            _size = Mathf.Max(b.size.magnitude, 0.01f);
            _distance = _size * 0.7f / Mathf.Tan(cam.fieldOfView * 0.5f * Mathf.Deg2Rad);
            cam.nearClipPlane = _size * 0.002f; cam.farClipPlane = _size * 50f;
            FitShadows(_size * 6f);
            _framed = true;
            if (_selected >= 0) Select(_selected); // the shell resets the instrument label when the procedure starts
        }
    }
}
