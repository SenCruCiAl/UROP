// EndoSession.cs
// The playable root-canal module. Owns the twin, the simulated AR tracker, the prompt engine, the 3D tooth,
// the instruments, the simulated radiograph, the AR overlays, the camera and the HUD. Input uses the NEW Input
// System only.
//
// Flow: BRIEFING (case, end goal, steps and why they matter for the patient) -> RUNNING -> DEBRIEF (simulated
// patient outcome). The briefing is shown on start and with B.
//
// Controls (shown in the key bar; full list with F1):
//   Up/Down arrows or mouse wheel   move the instrument   (hold SHIFT = fine control)
//   W record working length   ENTER confirm / next step   N next file   I irrigate (hold)   O condense gutta-percha (hold)
//   R toggle AR tracking error   M toggle patient motion   TAB guided/expert prompts   L anatomy labels
//   C camera preset   Right-mouse drag orbit   B briefing   F5 new patient   F6 next tooth type   F9 save   F1 help
//
// RESEARCH PROTOTYPE - NOT FOR CLINICAL USE. All clinical numbers are game tuning (see CLINICIAN-REVIEW tags).
using SurgiFlow.Core;
using UnityEngine;
using UnityEngine.InputSystem;

namespace SurgiFlow.Endo
{
    public enum SessionPhase { Briefing, Running }

    public sealed class EndoSession : MonoBehaviour
    {
        [SerializeField] Material toothMaterial;        // optional override; default is SurgiFlow/TissueRealistic
        [SerializeField] int fixedSeed = -1;            // >= 0 => reproducible patient
        [SerializeField] bool startExpert;
        [SerializeField] bool showBriefingOnStart = true;

        public EndoTwin Twin { get; private set; }
        public PatientTooth Patient { get; private set; }
        public Tracker Tracker { get; } = new Tracker();
        public PromptEngine Prompts { get; } = new PromptEngine();
        public RadiographView Radiograph { get; private set; }
        public ProcedureBriefing Briefing { get; private set; }
        public SessionPhase Phase { get; private set; }
        public bool ShowHelp { get; private set; }
        public bool ShowLabels { get; private set; } = true;
        public bool ShowReport { get; private set; } = true;     // debrief panel; V hides it to inspect the 3D result
        public string SavedPath { get; private set; }
        public int CameraPreset => _camPreset;

        OutcomeReport _outcome;
        public OutcomeReport Outcome => Twin != null && Twin.IsOver ? (_outcome ??= EndoOutcome.Evaluate(Twin)) : null;

        Transform _toothRoot, _overlayRoot, _backdrop;
        ToothModel _model;
        InstrumentRig _rig;
        EndoHud _hud;
        Camera _cam;
        int _toothType;
        float _refreshTimer, _xrayTimer;
        bool _saved;

        // camera rig
        float _yaw, _pitch = 6f, _dist = 6.4f, _tDist = 6.4f;
        Vector3 _pivot = new Vector3(0, -1.3f, 0), _tPivot = new Vector3(0, -1.3f, 0);
        int _camPreset;

        // AR overlays
        LineRenderer _anchorLine, _wlLine, _floorLine;
        Transform _anchorMarker;
        Material _lineMat;

        // ------------------------------------------------------------------ lifecycle
        void Awake()
        {
            _cam = Camera.main;
            if (_cam == null) { var go = new GameObject("Main Camera") { tag = "MainCamera" }; _cam = go.AddComponent<Camera>(); go.AddComponent<AudioListener>(); }
            _cam.clearFlags = CameraClearFlags.SolidColor;
            _cam.backgroundColor = new Color(0.03f, 0.045f, 0.06f);
            _cam.fieldOfView = 32f;
            _cam.nearClipPlane = 0.05f; _cam.farClipPlane = 80f;
            if (FindAnyObjectByType<Light>() == null)
            {
                var l = new GameObject("Key Light").AddComponent<Light>();
                l.type = LightType.Directional; l.intensity = 1.15f; l.shadows = LightShadows.None;
                l.transform.rotation = Quaternion.Euler(35f, 160f, 0f);
            }

            _toothRoot = new GameObject("ToothRoot").transform; _toothRoot.SetParent(transform, false);
            _overlayRoot = new GameObject("AROverlayRoot").transform; _overlayRoot.SetParent(transform, false);

            var shader = Shader.Find("SurgiFlow/VertexColorUnlit"); if (shader == null) shader = Shader.Find("Sprites/Default");
            _lineMat = new Material(shader);

            // The realistic tissue shader replaces the old flat vertex-colour material unless a custom one is assigned.
            var tissue = Shader.Find("SurgiFlow/TissueRealistic");
            if (tissue != null && (toothMaterial == null || toothMaterial.shader.name == "SurgiFlow/VertexColorLit"))
                toothMaterial = new Material(tissue) { name = "Tissue (runtime)" };
            else if (toothMaterial == null) toothMaterial = new Material(Shader.Find("SurgiFlow/VertexColorLit"));

            _model = _toothRoot.gameObject.AddComponent<ToothModel>();
            _model.Material = toothMaterial;
            _rig = _toothRoot.gameObject.AddComponent<InstrumentRig>();
            _rig.Build(_toothRoot);
            Radiograph = new RadiographView();
            _hud = new EndoHud();
            BuildBackdrop();

            _anchorLine = MakeLine("AnchorLine", _overlayRoot); _wlLine = MakeLine("WlLine", _overlayRoot); _floorLine = MakeLine("FloorLine", _overlayRoot);
            var s = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            s.name = "AnchorMarker"; Destroy(s.GetComponent<Collider>());
            s.transform.SetParent(_overlayRoot, false); s.transform.localScale = Vector3.one * 0.12f;
            s.GetComponent<Renderer>().sharedMaterial = new Material(_lineMat);
            _anchorMarker = s.transform;

            Prompts.Expert = startExpert;
            StartCase(fixedSeed >= 0 ? fixedSeed : (int?)null);
            Phase = showBriefingOnStart ? SessionPhase.Briefing : SessionPhase.Running;
        }

        void BuildBackdrop()
        {
            var sh = Shader.Find("SurgiFlow/Backdrop");
            if (sh == null) return;
            var q = GameObject.CreatePrimitive(PrimitiveType.Quad);
            q.name = "Backdrop"; Destroy(q.GetComponent<Collider>());
            var mr = q.GetComponent<MeshRenderer>();
            mr.sharedMaterial = new Material(sh);
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; mr.receiveShadows = false;
            _backdrop = q.transform;
            _backdrop.SetParent(_cam.transform, false);
        }

        LineRenderer MakeLine(string name, Transform parent)
        {
            var go = new GameObject(name); go.transform.SetParent(parent, false);
            var lr = go.AddComponent<LineRenderer>();
            lr.sharedMaterial = new Material(_lineMat); lr.useWorldSpace = false; lr.alignment = LineAlignment.View;
            lr.numCapVertices = 6; lr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            lr.enabled = false;
            return lr;
        }

        static void SetColor(Renderer r, Color c)
        {
            var m = r.sharedMaterial;
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", c);
            if (m.HasProperty("_Color")) m.SetColor("_Color", c);
        }

        /// <summary>Close the briefing and start (or resume) the procedure. Used by ENTER and by non-keyboard UIs / tests.</summary>
        public void BeginProcedure() => Phase = SessionPhase.Running;

        /// <summary>Show or hide the end-of-case report (V), e.g. to inspect or capture the 3D result.</summary>
        public void SetReportVisible(bool visible) => ShowReport = visible;

        public void StartCase(int? seed = null)
        {
            var spec = ToothSpec.Library[_toothType % ToothSpec.Library.Length];
            Patient = new PatientTooth(spec, seed);
            Twin = new EndoTwin(Patient);
            Briefing = EndoBriefing.Create(Patient);
            _outcome = null;
            ShowReport = true;
            _model.Build(Patient);
            _model.Refresh(Twin);
            _rig.Refresh(Twin);
            Radiograph.Render(Twin);
            _saved = false; SavedPath = null;
            Tracker.Degraded = false; Tracker.PatientMotion = false;
            SetCameraPreset(0);
        }

        // ------------------------------------------------------------------ main loop
        void Update()
        {
            float dt = Mathf.Min(Time.unscaledDeltaTime, 0.05f);        // clamp: alt-tab / breakpoints must not jump the sim
            bool moving = false, irrigating = false, filling = false;
            bool consumed = ReadGlobalInput();
            if (Phase == SessionPhase.Running)
            {
                if (!consumed) ReadProcedureInput(dt, ref moving, ref irrigating, ref filling);
                Tracker.Update(dt);
                Twin.Tick(dt, irrigating, filling, moving);
                Prompts.Update(dt, Twin, Tracker.RegistrationErrorMm);
                if (Twin.IsOver && !_saved) { _saved = true; Save(); }
            }

            _refreshTimer -= dt;
            if (_refreshTimer <= 0f) { _refreshTimer = 1f / 30f; _model.Refresh(Twin); }
            _xrayTimer -= dt;
            if (_xrayTimer <= 0f) { _xrayTimer = 0.2f; Radiograph.Render(Twin); }      // a film is a snapshot: 5 Hz is plenty

            _toothRoot.localPosition = new Vector3(Tracker.TruePoseMm.x, Tracker.TruePoseMm.y, 0) * Units.MmToUnity;
            _overlayRoot.localPosition = new Vector3(Tracker.EstPoseMm.x, Tracker.EstPoseMm.y, 0) * Units.MmToUnity;
            _rig.Refresh(Twin);
            UpdateOverlays();
        }

        void LateUpdate()
        {
            UpdateCamera();
            if (_backdrop != null)
            {
                const float z = 60f;
                float h = 2f * z * Mathf.Tan(_cam.fieldOfView * 0.5f * Mathf.Deg2Rad) * 1.05f;
                _backdrop.localPosition = new Vector3(0f, 0f, z);
                _backdrop.localRotation = Quaternion.identity;
                _backdrop.localScale = new Vector3(h * Mathf.Max(_cam.aspect, 2.4f), h, 1f);   // wide enough for any window / render-texture aspect
            }
        }

        void Save()
        {
            try
            {
                SavedPath = Twin.Save();
                if (Twin.IsOver)
                    System.IO.File.WriteAllText(SavedPath.Replace("_summary.json", "_outcome.txt"), EndoOutcome.ToText(Outcome));
            }
            catch (System.Exception e) { Debug.LogWarning("Session save failed: " + e.Message); }
        }

        // ------------------------------------------------------------------ input (new Input System only)
        /// <summary>Session-level keys. Returns true when the key press was used to change phase / case, so the same
        /// press (e.g. the ENTER that closes the briefing) is not also applied to the procedure.</summary>
        bool ReadGlobalInput()
        {
            var kb = Keyboard.current; var ms = Mouse.current;
            if (kb == null) return false;

            if (Phase == SessionPhase.Briefing)
            {
                if (kb.enterKey.wasPressedThisFrame || kb.numpadEnterKey.wasPressedThisFrame || kb.spaceKey.wasPressedThisFrame || kb.bKey.wasPressedThisFrame)
                    Phase = SessionPhase.Running;
                return true;
            }
            if (kb.bKey.wasPressedThisFrame) { Phase = SessionPhase.Briefing; return true; }
            if (kb.f5Key.wasPressedThisFrame) { StartCase(fixedSeed >= 0 ? fixedSeed : (int?)null); return true; }
            if (kb.f6Key.wasPressedThisFrame) { _toothType++; StartCase(); Phase = SessionPhase.Briefing; return true; }
            if (kb.f1Key.wasPressedThisFrame) ShowHelp = !ShowHelp;
            if (kb.lKey.wasPressedThisFrame) ShowLabels = !ShowLabels;
            if (kb.vKey.wasPressedThisFrame && Twin.IsOver) ShowReport = !ShowReport;
            if (kb.f9Key.wasPressedThisFrame) Save();
            if (kb.cKey.wasPressedThisFrame) SetCameraPreset((_camPreset + 1) % 4);
            if (kb.tabKey.wasPressedThisFrame) Prompts.Expert = !Prompts.Expert;
            if (kb.rKey.wasPressedThisFrame) Tracker.Degraded = !Tracker.Degraded;
            if (kb.mKey.wasPressedThisFrame) Tracker.PatientMotion = !Tracker.PatientMotion;

            if (ms != null && ms.rightButton.isPressed)
            {
                Vector2 d = ms.delta.ReadValue();
                _yaw = Mathf.Clamp(_yaw + d.x * 0.25f, -70f, 70f);
                _pitch = Mathf.Clamp(_pitch - d.y * 0.25f, -25f, 50f);
            }
            return false;
        }

        void ReadProcedureInput(float dt, ref bool moving, ref bool irrigating, ref bool filling)
        {
            var kb = Keyboard.current; var ms = Mouse.current;
            if (kb == null || Twin.IsOver) return;

            bool fine = kb.shiftKey.isPressed;
            float delta = 0f;
            if (kb.downArrowKey.isPressed) delta += (fine ? 1.0f : 3.5f) * dt;
            if (kb.upArrowKey.isPressed) delta -= (fine ? 1.0f : 3.5f) * dt;
            if (ms != null)
            {
                float wheel = ms.scroll.ReadValue().y;
                if (wheel != 0f) delta -= Mathf.Sign(wheel) * (fine ? 0.15f : 0.5f);
            }
            if (delta != 0f) { moving = true; Twin.Move(delta, fine); }

            if (kb.wKey.wasPressedThisFrame) Twin.RecordWl();
            if (kb.enterKey.wasPressedThisFrame || kb.numpadEnterKey.wasPressedThisFrame) Twin.NextStage();
            if (kb.nKey.wasPressedThisFrame) Twin.NextFile();
            irrigating = kb.iKey.isPressed;
            filling = kb.oKey.isPressed;
        }

        // ------------------------------------------------------------------ camera
        void SetCameraPreset(int i)
        {
            _camPreset = i;
            _yaw = 0f; _pitch = 6f;
            switch (i)
            {
                case 0: _tPivot = new Vector3(0, -1.3f, 0); _tDist = 6.4f; break;
                case 1: _tPivot = Units.ToothToLocal(0, Patient.CrownLength * 0.7f); _tDist = 3.4f; break;
                case 2: _tPivot = Units.ToothToLocal(0, Patient.Apex - 2f); _tDist = 3.0f; break;
                default: _tDist = 2.8f; break;                         // 3 = follow tip (pivot updated every frame)
            }
        }

        void UpdateCamera()
        {
            if (_camPreset == 3 && Twin != null) _tPivot = Units.ToothToLocal(0, Mathf.Max(Twin.Depth, 2f));
            float k = 1f - Mathf.Exp(-6f * Time.unscaledDeltaTime);
            _pivot = Vector3.Lerp(_pivot, _tPivot, k); _dist = Mathf.Lerp(_dist, _tDist, k);
            Quaternion rot = Quaternion.Euler(_pitch, _yaw, 0f);
            Vector3 pos = _pivot + rot * new Vector3(0, 0, _dist);
            _cam.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(_pivot - pos, Vector3.up));
        }

        /// <summary>Tooth-frame point (mm) -> HUD coordinates (virtual pixels, origin top-left) for screen annotations.</summary>
        public Vector2 ToothToGui(float xMm, float depthMm, float guiScale)
        {
            Vector3 sp = _cam.WorldToScreenPoint(_toothRoot.TransformPoint(Units.ToothToLocal(xMm, depthMm)));
            return new Vector2(sp.x / guiScale, (Screen.height - sp.y) / guiScale);
        }

        // ------------------------------------------------------------------ AR overlays (registered through the ESTIMATED pose)
        static Color LevelColor(int level) => level >= 2 ? new Color(1f, 0.25f, 0.2f) : level == 1 ? new Color(1f, 0.75f, 0.15f) : new Color(0.3f, 0.9f, 1f);

        static void SetWidth(LineRenderer lr, float mm) { lr.startWidth = lr.endWidth = mm * Units.MmToUnity; }

        void UpdateOverlays()
        {
            float conf = Tracker.RegistrationErrorMm > Tracker.ConfidenceGateMm ? 0.3f : 1f;     // dim when mis-registered
            var cur = Prompts.Current;
            bool showAnchor = Phase == SessionPhase.Running && cur != null && cur.Anchor.HasValue && !Twin.IsOver;
            _anchorMarker.gameObject.SetActive(showAnchor); _anchorLine.enabled = showAnchor;
            if (showAnchor)
            {
                Vector2 a = cur.Anchor.Value; Color c = LevelColor(cur.Level) * conf; c.a = 1f;
                _anchorMarker.localPosition = Units.ToothToLocal(a.x, a.y, 0.3f);
                SetColor(_anchorMarker.GetComponent<Renderer>(), c);
                HorizontalLine(_anchorLine, a.y, 4.5f, c, 0.25f);
            }

            bool floor = Twin.Stage == Stage.Access && !Prompts.Expert;
            _floorLine.enabled = floor;
            if (floor) HorizontalLine(_floorLine, Patient.ChamberFloor, 3.2f, new Color(1f, 0.2f, 0.2f) * conf, 0.2f);

            bool wl = Twin.RecordedWl.HasValue && (Twin.Stage == Stage.WorkingLength || Twin.Stage == Stage.Shaping);
            _wlLine.enabled = wl;
            if (wl) HorizontalLine(_wlLine, Twin.RecordedWl.Value, 3.2f, new Color(0.2f, 1f, 0.45f) * conf, 0.2f);
        }

        void HorizontalLine(LineRenderer lr, float depth, float halfWidthMm, Color c, float widthMm)
        {
            c.a = 1f;
            lr.positionCount = 2;
            lr.SetPosition(0, Units.ToothToLocal(-halfWidthMm, depth, 0.28f)); lr.SetPosition(1, Units.ToothToLocal(halfWidthMm, depth, 0.28f));
            SetWidth(lr, widthMm); lr.startColor = lr.endColor = c;
        }

        // ------------------------------------------------------------------ HUD
        void OnGUI() => _hud?.Draw(this);
    }
}
