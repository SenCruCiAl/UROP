// SessionHost.cs
// Owns one simulation session: talks to the desktop shell over IPC (or runs standalone when launched without it),
// drives pause/resume/end, heartbeats every 1 s of unscaled time (also while paused), checkpoints the procedure
// at most every 5 s, and quits the player when the shell terminates the session.
using System;
using System.IO;
using SurgiFlow.Runtime.Content;
using SurgiFlow.Runtime.Ipc;
using SurgiFlow.Runtime.Procedure;
using SurgiFlow.Runtime.Subsystems;
using SurgiFlow.Runtime.UI;
using UnityEngine;

namespace SurgiFlow.Runtime
{
    [DefaultExecutionOrder(-100)]
    public sealed class SessionHost : MonoBehaviour
    {
        const float HeartbeatInterval = 1f;
        const float CheckpointInterval = 5f;

        [SerializeField] SimulationComposition composition;
        [SerializeField] SimulationShellController shell;
        [Tooltip("Parent for content loaded from the simulation package.")]
        [SerializeField] Transform contentRoot;

        IpcClient _client;
        string _packageRoot;
        string _phase = Phase.Loading;
        double _elapsedMs;
        string _moduleState; // last non-null procedure checkpoint; null from the module means "unchanged"
        float _nextHeartbeat, _nextCheckpoint;
        bool _ended, _connectionLost, _welcomed;
        float _timeScaleBeforePause = 1f;

        public bool IsStandalone => _client == null;

        void Start()
        {
            if (composition == null) composition = GetComponent<SimulationComposition>();
            if (composition == null) composition = gameObject.AddComponent<SimulationComposition>();
            if (shell != null)
            {
                shell.PauseRequested += () => SetPaused(true);
                shell.ResumeRequested += () => SetPaused(false);
                shell.EndConfirmed += () => EndSession(composition.Procedure.IsComplete);
            }

            var args = RuntimeArgs.FromEnvironment();
            if (args.IsStandalone)
            {
#if !UNITY_EDITOR && !DEVELOPMENT_BUILD
                // Release players only run under the shell (it holds auth, signature checks and the session record).
                Debug.LogError("[SurgiFlow] started without the SurgiFlow app; exiting");
                Application.Quit(1);
#else
                Debug.Log("[SurgiFlow] no shell connection (standalone/dev mode)");
                BeginRunning(null);
#endif
                return;
            }

            _packageRoot = args.PackageRoot;
            _client = new IpcClient(args.Port, args.Token);
            _client.MessageReceived += OnMessage;
            _client.Disconnected += OnDisconnected;
            try
            {
                _client.Connect();
                composition.Use(new IpcSessionRecorder(_client));
                SendState();
            }
            catch (Exception e)
            {
                Debug.LogError("[SurgiFlow] could not reach the shell: " + e.Message);
                OnDisconnected();
            }
        }

        void Update()
        {
            _client?.Pump();

            if (_phase == Phase.Running) _elapsedMs += Time.unscaledDeltaTime * 1000.0;
            long elapsed = (long)_elapsedMs;
            composition.ElapsedMs = elapsed;
            if (shell != null) shell.SetElapsed(elapsed);

            if (_client == null || !_client.IsConnected) return;
            float now = Time.unscaledTime;
            if (now >= _nextHeartbeat)
            {
                _nextHeartbeat = now + HeartbeatInterval;
                _client.Send(OutFrames.Heartbeat);
            }
            if (_phase == Phase.Running && now >= _nextCheckpoint)
            {
                _nextCheckpoint = now + CheckpointInterval;
                _moduleState = composition.Procedure.CaptureCheckpoint() ?? _moduleState;
                string state = SessionCheckpoint.Wrap(elapsed, _moduleState);
                _client.Send(seq => OutFrames.Checkpoint(seq, state));
            }
        }

        void OnMessage(InMessage m)
        {
            switch (m.Type)
            {
                case "welcome": OnWelcome(m); break;
                case "pause": SetPaused(true); break;
                case "resume": SetPaused(false); break;
                case "ping": _client.Send(OutFrames.Heartbeat); break; // protocol 1 has no pong; a heartbeat proves liveness
                case "terminate":
                    Debug.Log("[SurgiFlow] terminate: " + m.String("reason"));
                    EndSession(false);
                    break;
                default: Debug.LogWarning("[SurgiFlow] unknown IPC frame type: " + m.Type); break;
            }
        }

        async void OnWelcome(InMessage m)
        {
            if (_phase != Phase.Loading || _welcomed) return;
            _welcomed = true;
            WelcomeMessage w;
            try { w = WelcomeMessage.From(m); }
            catch (ArgumentException e) { Fail("bad-welcome", e.Message); return; }

            if (shell != null) shell.SetReducedMotion(w.Settings != null && w.Settings.reducedMotion);
            if (w.Simulation == null || string.IsNullOrEmpty(w.Simulation.packageDir)) { Fail("bad-welcome", "welcome has no simulation package"); return; }

#if !UNITY_EDITOR && !DEVELOPMENT_BUILD
            const bool requireRoot = true;
#else
            const bool requireRoot = false;
#endif
            string outside = PackageVerifier.CheckInsideRoot(w.Simulation.packageDir, _packageRoot, requireRoot, out string packageDir);
            if (outside != null) { Fail("package_outside_root", outside); return; }

            try
            {
                var (manifest, root, procedure) = await PackageLoader.LoadAsync(packageDir, RuntimeInfo.Version, contentRoot != null ? contentRoot : transform);
                if (this == null || _ended) return; // destroyed or terminated while loading
                if (procedure != null)
                {
                    var module = new DataDrivenProcedureModule(procedure, root != null ? root.transform : null);
                    if (shell != null) module.Feedback += shell.ShowToast;
                    composition.Use(module);
                }
                _client.Send(seq => OutFrames.Ready(seq, manifest.id, manifest.version));
            }
            catch (Exception e) when (e is InvalidDataException || e is NotSupportedException || e is IOException || e is UnauthorizedAccessException)
            {
                Fail("package-rejected", e.Message);
                return;
            }
            BeginRunning(w.ResumeFrom);
        }

        void BeginRunning(string resumeFrom)
        {
            composition.Begin();
            if (resumeFrom != null)
            {
                _moduleState = SessionCheckpoint.Unwrap(resumeFrom, out long elapsedMs);
                _elapsedMs = elapsedMs;
                if (_moduleState != null) composition.Procedure.Restore(_moduleState);
                if (shell != null) shell.ShowCrashRecovered();
            }
            if (shell != null) shell.SetProcedure(composition.Procedure);
            _nextCheckpoint = Time.unscaledTime + CheckpointInterval;
            _phase = Phase.Running;
            SendState();
        }

        void SetPaused(bool paused)
        {
            if (_ended || _phase == Phase.Loading) return;
            if (!paused && _connectionLost) return; // stays paused until the shell is back (it relaunches us)
            bool isPaused = _phase == Phase.Paused;
            if (paused == isPaused) return;

            composition.Paused = paused;
            if (paused)
            {
                _timeScaleBeforePause = Time.timeScale;
                Time.timeScale = 0f;
                composition.Haptics.SetForce(Vector3.zero); // never hold force on the user while stopped
            }
            else Time.timeScale = _timeScaleBeforePause;

            _phase = paused ? Phase.Paused : Phase.Running;
            if (shell != null) shell.SetPaused(paused);
            SendState();
        }

        void OnDisconnected()
        {
            _connectionLost = true;
            if (_phase == Phase.Running) SetPaused(true);
            composition.Paused = true;
            if (shell != null) shell.ShowConnectionLost(true);
        }

        void EndSession(bool completed)
        {
            if (_ended) return;
            _ended = true;
            _phase = Phase.Ending;
            composition.Paused = true;
            SendState();
            string summary = composition.Procedure.BuildSummary();
            _client?.Send(seq => OutFrames.Ended(seq, completed, summary));
            Quit();
        }

        void Fail(string code, string message)
        {
            Debug.LogError($"[SurgiFlow] {code}: {message}");
            _client?.Send(seq => OutFrames.Error(seq, code, message, true));
            EndSession(false);
        }

        void SendState()
        {
            if (_client == null) return;
            string phase = _phase;
            long elapsed = (long)_elapsedMs;
            _client.Send(seq => OutFrames.State(seq, phase, elapsed));
        }

        void Quit()
        {
            _client?.Dispose(); // flushes ended before exit
#if UNITY_EDITOR
            UnityEditor.EditorApplication.isPlaying = false;
#else
            Application.Quit();
#endif
        }

        void OnDestroy()
        {
            Time.timeScale = 1f;
            _client?.Dispose();
        }
    }
}
