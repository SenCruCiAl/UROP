// SimulationShellController.cs
// Binds SimulationShell.uxml. View only: it raises intents (pause, resume, end) and SessionHost decides.
// Escape toggles pause. End always goes through a confirm dialog whose default focus is "Keep working".
using System;
using SurgiFlow.Runtime.Subsystems;
using UnityEngine;
using UnityEngine.UIElements;

namespace SurgiFlow.Runtime.UI
{
    [RequireComponent(typeof(UIDocument))]
    public sealed class SimulationShellController : MonoBehaviour
    {
        public event Action PauseRequested;
        public event Action ResumeRequested;
        public event Action EndConfirmed;

        VisualElement _root, _panel, _pauseOverlay, _confirm, _bannerConnection, _bannerRecovered;
        ScrollView _panelBody;
        Label _panelTitle, _instrument, _elapsed;
        Button _pauseButton;
        readonly Button[] _ctxButtons = new Button[4];
        ContextPanel? _openPanel;
        IProcedureModule _procedure = new NullProcedureModule();
        long _shownSeconds = -1;
        bool _paused;

        void OnEnable()
        {
            _root = GetComponent<UIDocument>().rootVisualElement;
            if (_root == null) { Debug.LogError("[SurgiFlow] SimulationShell: UIDocument has no visual tree"); return; }

            _panel = _root.Q("context-panel");
            _panelTitle = _root.Q<Label>("context-panel-title");
            _panelBody = _root.Q<ScrollView>("context-panel-body");
            _instrument = _root.Q<Label>("instrument");
            _elapsed = _root.Q<Label>("elapsed");
            _pauseOverlay = _root.Q("pause-overlay");
            _confirm = _root.Q("confirm-end");
            _bannerConnection = _root.Q("banner-connection");
            _bannerRecovered = _root.Q("banner-recovered");
            _pauseButton = _root.Q<Button>("btn-pause");

            string[] names = { "ctx-view", "ctx-anatomy", "ctx-tools", "ctx-settings" };
            for (int i = 0; i < names.Length; i++)
            {
                var panel = (ContextPanel)i;
                _ctxButtons[i] = _root.Q<Button>(names[i]);
                _ctxButtons[i].clicked += () => TogglePanel(panel);
            }

            _pauseButton.clicked += () => (_paused ? ResumeRequested : PauseRequested)?.Invoke();
            _root.Q<Button>("btn-resume").clicked += () => ResumeRequested?.Invoke();
            _root.Q<Button>("btn-end").clicked += AskEnd;
            _root.Q<Button>("btn-pause-end").clicked += AskEnd;
            _root.Q<Button>("btn-confirm-cancel").clicked += CancelEnd;
            _root.Q<Button>("btn-confirm-end").clicked += () => { Hide(_confirm); EndConfirmed?.Invoke(); };
            _root.Q<Button>("banner-recovered-dismiss").clicked += () => Hide(_bannerRecovered);
            _root.RegisterCallback<KeyDownEvent>(OnKeyDown, TrickleDown.TrickleDown);

            SetProcedure(_procedure);
        }

        void OnKeyDown(KeyDownEvent e)
        {
            if (e.keyCode != KeyCode.Escape) return;
            if (IsShown(_confirm)) CancelEnd();
            else (_paused ? ResumeRequested : PauseRequested)?.Invoke();
            e.StopPropagation();
        }

        /// <summary>Shows only the context buttons the procedure supplies content for.</summary>
        public void SetProcedure(IProcedureModule procedure)
        {
            _procedure = procedure ?? new NullProcedureModule();
            if (_root == null) return;
            for (int i = 0; i < _ctxButtons.Length; i++)
                _ctxButtons[i].style.display = _procedure.HasPanel((ContextPanel)i) ? DisplayStyle.Flex : DisplayStyle.None;
            ClosePanel();
            if (_procedure.HasPanel(ContextPanel.Tools)) TogglePanel(ContextPanel.Tools); // step instructions visible from the start
            SetInstrument(_procedure.CurrentInstrument);
        }

        void TogglePanel(ContextPanel panel)
        {
            if (_openPanel == panel) { ClosePanel(); return; }
            ClosePanel();
            _openPanel = panel;
            _panelTitle.text = panel.ToString();
            _procedure.BuildPanel(panel, _panelBody.contentContainer);
            _ctxButtons[(int)panel].AddToClassList("sf-ctx-btn--active");
            Show(_panel);
        }

        void ClosePanel()
        {
            if (_openPanel.HasValue) _ctxButtons[(int)_openPanel.Value].RemoveFromClassList("sf-ctx-btn--active");
            _openPanel = null;
            _panelBody?.Clear();
            Hide(_panel);
        }

        public void SetInstrument(string name)
        {
            if (_instrument != null) _instrument.text = string.IsNullOrEmpty(name) ? "No instrument" : name;
        }

        /// <summary>Cheap to call every frame: the label only changes once per second.</summary>
        public void SetElapsed(long elapsedMs)
        {
            long s = elapsedMs / 1000;
            if (s == _shownSeconds || _elapsed == null) return;
            _shownSeconds = s;
            _elapsed.text = s >= 3600 ? $"{s / 3600}:{s / 60 % 60:00}:{s % 60:00}" : $"{s / 60:00}:{s % 60:00}";
        }

        public void SetPaused(bool paused)
        {
            _paused = paused;
            if (_root == null) return;
            _pauseButton.text = paused ? "►  Resume" : "II  Pause";
            if (paused) { Show(_pauseOverlay); _root.Q<Button>("btn-resume").Focus(); }
            else Hide(_pauseOverlay);
        }

        public void ShowConnectionLost(bool lost)
        {
            if (_bannerConnection == null) return;
            if (lost) Show(_bannerConnection); else Hide(_bannerConnection);
        }

        readonly System.Collections.Generic.Dictionary<string, Label> _pointers = new System.Collections.Generic.Dictionary<string, Label>();

        /// <summary>A labelled arrow pinned to a screen point (Unity screen coords, z = depth; null or behind the camera hides it).
        /// below = false: label sits above the point with its ▼ at the bottom; true: label sits below with ▲ on top.</summary>
        public void SetPointer(string key, Vector3? screen, string text, Color background, bool below, bool small = false)
        {
            var host = _root?.Q("viewport");
            if (host == null || host.panel == null) return;
            if (!_pointers.TryGetValue(key, out var l))
            {
                l = new Label { pickingMode = PickingMode.Ignore };
                l.style.position = Position.Absolute;
                l.style.color = new Color(0.08f, 0.09f, 0.11f);
                l.style.unityFontStyleAndWeight = FontStyle.Bold;
                l.style.unityTextAlign = TextAnchor.MiddleCenter;
                l.style.paddingLeft = l.style.paddingRight = 8; l.style.paddingTop = l.style.paddingBottom = 4;
                l.style.borderTopLeftRadius = l.style.borderTopRightRadius = l.style.borderBottomLeftRadius = l.style.borderBottomRightRadius = 6;
                if (small)
                {
                    l.style.fontSize = 11; l.style.unityFontStyleAndWeight = FontStyle.Normal;
                    l.style.paddingTop = l.style.paddingBottom = 1; l.style.paddingLeft = l.style.paddingRight = 5;
                    // Leader line is a sibling: a child would turn the Label into a non-leaf and Yoga would stop measuring its text.
                    var leader = new VisualElement { pickingMode = PickingMode.Ignore };
                    leader.style.position = Position.Absolute; leader.style.width = 1; leader.style.backgroundColor = background;
                    leader.style.display = DisplayStyle.None;
                    host.Insert(0, leader);
                    host.Insert(1, l); // part names sit under the tool/target arrows
                    _small.Add(l); _leaders[l] = leader;
                }
                else host.Add(l);
                _pointers[key] = l;
            }
            if (screen == null || screen.Value.z <= 0f)
            {
                l.style.display = DisplayStyle.None;
                if (_leaders.TryGetValue(l, out var ld)) ld.style.display = DisplayStyle.None;
                return;
            }
            Vector2 p = RuntimePanelUtils.ScreenToPanel(host.panel, new Vector2(screen.Value.x, Screen.height - screen.Value.y)) - host.worldBound.position;
            l.text = below ? "▲\n" + text : text + "\n▼";
            l.style.backgroundColor = background;
            l.style.display = DisplayStyle.Flex;
            l.style.left = p.x; l.style.top = p.y;
            l.style.translate = new Translate(Length.Percent(-50), Length.Percent(below ? 0 : -100));
            l.userData = p;
        }

        readonly System.Collections.Generic.List<Label> _small = new System.Collections.Generic.List<Label>();
        readonly System.Collections.Generic.List<Rect> _placed = new System.Collections.Generic.List<Rect>();
        readonly System.Collections.Generic.Dictionary<Label, VisualElement> _leaders = new System.Collections.Generic.Dictionary<Label, VisualElement>();

        /// <summary>Lifts overlapping small labels upward so each stays readable; a thin leader line runs down to its part.
        /// Uses last frame's label sizes. Call after all small SetPointer calls of the frame.</summary>
        public void DeclutterSmallPointers()
        {
            var visible = _small.FindAll(l => l.style.display == DisplayStyle.Flex && l.userData is Vector2);
            visible.Sort((a, b) => ((Vector2)b.userData).y.CompareTo(((Vector2)a.userData).y)); // lowest on screen first
            _placed.Clear();
            foreach (var l in visible)
            {
                var anchor = (Vector2)l.userData;
                float w = float.IsNaN(l.resolvedStyle.width) ? 0 : l.resolvedStyle.width;
                float h = float.IsNaN(l.resolvedStyle.height) ? 0 : l.resolvedStyle.height;
                float lift = 0;
                var r = new Rect(anchor.x - w / 2, anchor.y - h, w, h);
                for (int i = 0; i < 40 && _placed.Exists(q => q.Overlaps(r)); i++) { lift += h + 2; r.y = anchor.y - h - lift; }
                _placed.Add(r);
                l.style.top = anchor.y - lift;
                var ld = _leaders[l];
                ld.style.display = lift > 0 ? DisplayStyle.Flex : DisplayStyle.None;
                ld.style.left = anchor.x; ld.style.top = anchor.y - lift; ld.style.height = lift;
            }
        }

        /// <summary>Short-lived message over the viewport (step done / mistake). Text + icon, never colour alone.</summary>
        public void ShowToast(string text, bool good)
        {
            var host = _root?.Q("banners");
            if (host == null) return;
            var b = new VisualElement();
            b.AddToClassList("sf-banner");
            b.AddToClassList(good ? "sf-banner--info" : "sf-banner--critical");
            var l = new Label(text);
            l.AddToClassList("sf-banner__text");
            b.Add(l);
            host.Add(b);
            b.schedule.Execute(() => b.RemoveFromHierarchy()).StartingIn(good ? 3000 : 4000);
        }

        public void ShowCrashRecovered()
        {
            if (_bannerRecovered != null) Show(_bannerRecovered);
        }

        public void SetReducedMotion(bool reduced)
        {
            if (_root == null) return;
            if (reduced) _root.AddToClassList("sf-reduced-motion"); else _root.RemoveFromClassList("sf-reduced-motion");
        }

        void AskEnd()
        {
            Show(_confirm);
            _root.Q<Button>("btn-confirm-cancel").Focus(); // accidental-exit protection: Enter does not end
        }

        void CancelEnd() => Hide(_confirm);

        static void Show(VisualElement e) => e?.RemoveFromClassList("sf-hidden");
        static void Hide(VisualElement e) => e?.AddToClassList("sf-hidden");
        static bool IsShown(VisualElement e) => e != null && !e.ClassListContains("sf-hidden");
    }
}
