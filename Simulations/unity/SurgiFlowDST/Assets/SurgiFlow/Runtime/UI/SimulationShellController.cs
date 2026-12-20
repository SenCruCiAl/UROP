// SimulationShellController.cs
// Binds SimulationShell.uxml. View only: it raises intents (pause, resume, end) and SessionHost decides.
// Escape toggles pause. End always goes through a confirm dialog whose default focus is "Keep working".
using System;
using System.Collections.Generic;
using SurgiFlow.Runtime.Subsystems;
using UnityEngine;
using UnityEngine.TextCore.Text;
using UnityEngine.UIElements;

namespace SurgiFlow.Runtime.UI
{
    [RequireComponent(typeof(UIDocument))]
    public sealed class SimulationShellController : MonoBehaviour
    {
        public event Action PauseRequested;
        public event Action ResumeRequested;
        public event Action EndConfirmed;
        /// <summary>A tool in the tray was pressed (instrument id).</summary>
        public event Action<string> ToolPressed;

        VisualElement _root, _panel, _pauseOverlay, _confirm, _bannerConnection, _bannerRecovered;
        ScrollView _panelBody, _stepsBody;
        VisualElement _viewport, _tray, _stepsPanel;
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
            _stepsPanel = _root.Q("steps-panel");
            _stepsBody = _root.Q<ScrollView>("steps-panel-body");
            _viewport = _root.Q("viewport");
            _tray = _root.Q("tool-tray");
            UseComicSans();
            _instrument = _root.Q<Label>("instrument");
            _elapsed = _root.Q<Label>("elapsed");
            _pauseOverlay = _root.Q("pause-overlay");
            _confirm = _root.Q("confirm-end");
            _bannerConnection = _root.Q("banner-connection");
            _bannerRecovered = _root.Q("banner-recovered");
            _pauseButton = _root.Q<Button>("btn-pause");

            string[] names = { "ctx-view", "ctx-anatomy", "ctx-help", "ctx-settings" };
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
            // On the panel itself: with nothing focused, navigation events never reach this document.
            if (_root.panel != null) _root.panel.visualTree.RegisterCallback<NavigationMoveEvent>(OnNavigate, TrickleDown.TrickleDown);
            else _root.RegisterCallback<AttachToPanelEvent>(e => e.destinationPanel.visualTree.RegisterCallback<NavigationMoveEvent>(OnNavigate, TrickleDown.TrickleDown));

            SetProcedure(_procedure);
        }

        void OnKeyDown(KeyDownEvent e)
        {
            if (e.keyCode != KeyCode.Escape) return;
            if (IsShown(_confirm)) CancelEnd();
            else (_paused ? ResumeRequested : PauseRequested)?.Invoke();
            e.StopPropagation();
        }

        /// <summary>W and S drive the tool; without this they would also walk the keyboard focus over the buttons. Tab still does.</summary>
        void OnNavigate(NavigationMoveEvent e)
        {
            if (IsShown(_confirm) || IsShown(_pauseOverlay)) return;
            if (e.direction == NavigationMoveEvent.Direction.Next || e.direction == NavigationMoveEvent.Direction.Previous) return;
            e.StopPropagation();
            _root.focusController?.IgnoreEvent(e);
        }

        /// <summary>Shows only the context buttons the procedure supplies content for.</summary>
        public void SetProcedure(IProcedureModule procedure)
        {
            _procedure = procedure ?? new NullProcedureModule();
            if (_root == null) return;
            for (int i = 0; i < _ctxButtons.Length; i++)
                _ctxButtons[i].style.display = _procedure.HasPanel((ContextPanel)i) ? DisplayStyle.Flex : DisplayStyle.None;
            ClosePanel();
            if (_procedure.HasPanel(ContextPanel.Help)) TogglePanel(ContextPanel.Help); // visible from the start
            _stepsBody.Clear();
            if (_procedure.HasPanel(ContextPanel.Steps)) { _procedure.BuildPanel(ContextPanel.Steps, _stepsBody.contentContainer); Show(_stepsPanel); }
            else Hide(_stepsPanel);
            SetInstrument(_procedure.CurrentInstrument);
        }

        void TogglePanel(ContextPanel panel)
        {
            if (_openPanel == panel) { ClosePanel(); return; }
            ClosePanel();
            _openPanel = panel;
            _panelTitle.text = panel == ContextPanel.Help ? "How to use" : panel.ToString();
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

        /// <summary>The fonts come from Windows at run time: Comic Sans MS may not be shipped with the app.</summary>
        void UseComicSans()
        {
            var font = FontAsset.CreateFontAsset("Comic Sans MS", "Regular");
            if (font == null) { Debug.LogWarning("[SurgiFlow] Comic Sans MS is not installed; using the default font"); return; }
            var bold = FontAsset.CreateFontAsset("Comic Sans MS", "Bold");
            if (bold != null) font.fontWeightTable[7].regularTypeface = bold;
            var symbols = FontAsset.CreateFontAsset("Segoe UI Symbol", "Regular"); // ✓ ✗ ► are not in Comic Sans
            if (symbols != null)
            {
                font.fallbackFontAssetTable = new List<FontAsset> { symbols };
                if (bold != null) bold.fallbackFontAssetTable = font.fallbackFontAssetTable;
            }
            _root.style.unityFontDefinition = FontDefinition.FromSDFFont(font);
        }

        // ---- viewport ----

        /// <summary>Part of the window between the panels, as a camera rect (0..1, origin bottom left).</summary>
        public Rect ViewportRect
        {
            get
            {
                if (_viewport == null || _viewport.panel == null) return new Rect(0, 0, 1, 1);
                Rect all = _viewport.panel.visualTree.worldBound, v = _viewport.worldBound;
                if (!(all.width > 0f && v.width > 1f && v.height > 1f)) return new Rect(0, 0, 1, 1); // not laid out yet (also NaN)
                return new Rect(v.x / all.width, 1f - v.yMax / all.height, v.width / all.width, v.height / all.height);
            }
        }

        Vector2 ToPanel(Vector2 screen) => RuntimePanelUtils.ScreenToPanel(_viewport.panel, new Vector2(screen.x, Screen.height - screen.y));

        /// <summary>True when the mouse is over the model and not over a panel, tool or dialog.</summary>
        public bool IsOverViewport(Vector2 screen)
        {
            if (_viewport == null || _viewport.panel == null) return true;
            Vector2 p = ToPanel(screen);
            return _viewport.worldBound.Contains(p) && _viewport.panel.Pick(p) == null;
        }

        // ---- tool tray ----

        public static readonly Color ToolPhotoBackground = new Color(0.80f, 0.83f, 0.87f);

        sealed class ToolCard { public VisualElement Root, Picture, Names; public Label State; }
        readonly Dictionary<string, ToolCard> _cards = new Dictionary<string, ToolCard>();

        public void ClearTray()
        {
            foreach (var c in _cards.Values) c.Root.RemoveFromHierarchy();
            _cards.Clear();
            Hide(_tray);
        }

        public void AddTool(string id, int number, string name, string with, Texture picture)
        {
            if (_tray == null) return;
            var root = new VisualElement { focusable = false };
            root.AddToClassList("sf-tool");
            var pic = new Image { image = picture, scaleMode = ScaleMode.ScaleToFit, pickingMode = PickingMode.Ignore };
            pic.AddToClassList("sf-tool__picture");
            var names = new VisualElement { pickingMode = PickingMode.Ignore };
            names.Add(new Label($"{number}. {name}") { pickingMode = PickingMode.Ignore });
            names.ElementAt(0).AddToClassList("sf-tool__name");
            if (with != null)
            {
                names.Add(new Label("with " + with.ToLowerInvariant()) { pickingMode = PickingMode.Ignore });
                names.ElementAt(1).AddToClassList("sf-tool__with");
            }
            var state = new Label { pickingMode = PickingMode.Ignore };
            state.AddToClassList("sf-tool__state");
            root.Add(pic); root.Add(names); root.Add(state);
            root.RegisterCallback<PointerDownEvent>(e => { if (e.button == 0) ToolPressed?.Invoke(id); });
            _tray.Add(root);
            _cards[id] = new ToolCard { Root = root, Picture = pic, Names = names, State = state };
            Show(_tray);
        }

        /// <summary>inHand: the place in the tray is empty and the name is gone. needed: the current step uses this tool.</summary>
        public void SetToolState(string id, bool inHand, bool needed)
        {
            if (!_cards.TryGetValue(id, out var c)) return;
            c.Picture.visible = !inHand;
            c.Names.visible = !inHand;
            c.Root.EnableInClassList("sf-tool--needed", needed && !inHand);
            c.Root.EnableInClassList("sf-tool--empty", inHand);
            c.State.text = inHand ? "click to put it back" : needed ? "► use this now" : "";
        }

        // ---- names beside the organ ----

        sealed class NameBox { public Label Box; public VisualElement Line, Dot; public Vector2 At; public bool Shown; }
        readonly Dictionary<string, NameBox> _names = new Dictionary<string, NameBox>();

        /// <summary>A name in a box beside the organ, joined by a thin line to a screen point (Unity screen coords, z = depth;
        /// null or behind the camera hides it). Call <see cref="LayOutLabels"/> after all SetLabel calls of the frame.</summary>
        public void SetLabel(string key, Vector3? screen, string text, bool isTarget)
        {
            if (_viewport == null || _viewport.panel == null) return;
            if (!_names.TryGetValue(key, out var n))
            {
                if (screen == null) return;
                n = new NameBox { Line = new VisualElement { pickingMode = PickingMode.Ignore }, Dot = new VisualElement { pickingMode = PickingMode.Ignore }, Box = new Label { pickingMode = PickingMode.Ignore } };
                n.Line.AddToClassList("sf-name__line"); n.Dot.AddToClassList("sf-name__dot"); n.Box.AddToClassList("sf-name");
                foreach (var e in new[] { n.Line, n.Dot, n.Box }) if (isTarget) e.AddToClassList("sf-target");
                // Under the banners; lines under boxes.
                _viewport.Insert(0, n.Line); _viewport.Insert(1, n.Dot); _viewport.Insert(2, n.Box);
                _names[key] = n;
            }
            Vector2 at = screen.HasValue ? ToPanel(screen.Value) - _viewport.worldBound.position : default;
            n.Shown = screen.HasValue && screen.Value.z > 0f && new Rect(0, 0, _viewport.worldBound.width, _viewport.worldBound.height).Contains(at);
            n.At = at;
            n.Box.style.display = n.Line.style.display = n.Dot.style.display = n.Shown ? DisplayStyle.Flex : DisplayStyle.None;
            if (n.Shown && n.Box.text != text) n.Box.text = text;
        }

        /// <summary>Puts the boxes in a column on each side of the view, so they never cover the organ. Uses last frame's box heights.</summary>
        public void LayOutLabels()
        {
            if (_viewport == null) return;
            float w = _viewport.resolvedStyle.width, h = _viewport.resolvedStyle.height;
            if (!(w > 0f)) return;
            var shown = new List<NameBox>();
            foreach (var n in _names.Values) if (n.Shown) shown.Add(n);
            shown.Sort((a, b) => a.At.x.CompareTo(b.At.x));
            int half = shown.Count / 2;
            PlaceColumn(shown.GetRange(0, half), true, w, h);
            PlaceColumn(shown.GetRange(half, shown.Count - half), false, w, h);
        }

        static void PlaceColumn(List<NameBox> boxes, bool left, float width, float height)
        {
            const float Margin = 10f, Gap = 8f;
            if (boxes.Count == 0) return;
            boxes.Sort((a, b) => a.At.y.CompareTo(b.At.y)); // same order as the parts: lines do not cross
            float total = -Gap, middle = 0f;
            foreach (var n in boxes) { total += HeightOf(n) + Gap; middle += n.At.y / boxes.Count; }
            float y = Mathf.Clamp(middle - total / 2f, Margin, Mathf.Max(Margin, height - total - Margin));
            foreach (var n in boxes)
            {
                float bw = n.Box.resolvedStyle.width, bh = HeightOf(n);
                if (!(bw > 0f)) bw = 180f;
                float x = left ? Margin : width - Margin - bw;
                n.Box.style.left = x; n.Box.style.top = y;
                var from = new Vector2(left ? x + bw : x, y + bh / 2f);
                Vector2 d = n.At - from;
                n.Line.style.left = from.x; n.Line.style.top = from.y; n.Line.style.width = d.magnitude;
                n.Line.style.rotate = new Rotate(Mathf.Atan2(d.y, d.x) * Mathf.Rad2Deg);
                n.Dot.style.left = n.At.x; n.Dot.style.top = n.At.y;
                y += bh + Gap;
            }
        }

        static float HeightOf(NameBox n) => n.Box.resolvedStyle.height > 0f ? n.Box.resolvedStyle.height : 30f; // NaN before the first layout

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
