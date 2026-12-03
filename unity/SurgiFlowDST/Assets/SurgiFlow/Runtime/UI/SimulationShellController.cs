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
