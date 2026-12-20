// Subsystems.cs
// Seams between the runtime shell and simulation code. Interfaces and no-op defaults only: no simulation
// algorithms live here. Procedure modules and solver backends plug in through SimulationComposition.
using System;
using UnityEngine;
using UnityEngine.UIElements;

namespace SurgiFlow.Runtime.Subsystems
{
    /// <summary>The panels the session shell can show: Steps always on the left, one of the others at a time on the right.
    /// Help says how to use the simulation.</summary>
    public enum ContextPanel { View, Anatomy, Help, Settings, Steps }

    /// <summary>Procedure-specific logic (e.g. endodontic access). Main thread only.</summary>
    public interface IProcedureModule
    {
        string Id { get; }
        /// <summary>Display name of the instrument in hand, shown in the session bar. Null when none.</summary>
        string CurrentInstrument { get; }
        bool IsComplete { get; }

        /// <summary>Raised with (name, data as a JSON object string) for the session record.</summary>
        event Action<string, string> EventEmitted;

        void Begin(SimulationComposition composition);
        /// <summary>Simulation step with scaled delta time; not called while paused.</summary>
        void Tick(float deltaTime);
        /// <summary>Opaque JSON object for crash recovery, or null when nothing changed since the last one.</summary>
        string CaptureCheckpoint();
        void Restore(string checkpointJson);
        /// <summary>JSON object sent with "ended".</summary>
        string BuildSummary();

        /// <summary>False hides that context-bar button, so only controls relevant to this procedure show.</summary>
        bool HasPanel(ContextPanel panel);
        /// <summary>Fills <paramref name="container"/> with the panel's controls. Called each time the panel opens.</summary>
        void BuildPanel(ContextPanel panel, VisualElement container);
    }

    public struct ContactInfo
    {
        public Vector3 Point;
        public Vector3 Normal;
        public float Depth;
        public string OtherId;
    }

    /// <summary>Instrument rigid bodies and collision queries (PhysX or another rigid backend).</summary>
    public interface IRigidInteraction
    {
        void RegisterInstrument(string instrumentId, Rigidbody body);
        void UnregisterInstrument(string instrumentId);
        /// <summary>Nearest current contact of the instrument, if any.</summary>
        bool TryGetContact(string instrumentId, out ContactInfo contact);
    }

    /// <summary>
    /// Soft-tissue deformation and cutting. Candidate backends: SOFA via SofaUnity (evaluated separately).
    /// Unity PhysX is NOT a tissue model and must not be used to stand in for one.
    /// </summary>
    public interface IBiomechanicsSolver
    {
        bool IsAvailable { get; }
        void Step(float deltaTime);
        /// <summary>Reaction force (newtons) at a tool contact, for haptics. Zero when unavailable.</summary>
        Vector3 ContactForce(string instrumentId);
    }

    /// <summary>
    /// Force-feedback device. The haptic servo loop runs on its own ~1 kHz thread, decoupled from rendering;
    /// implementations must make these members safe to call from both that thread and the main thread.
    /// </summary>
    public interface IHapticDevice
    {
        bool IsAvailable { get; }
        void Start();
        void Stop();
        bool TryGetPose(out Vector3 position, out Quaternion rotation);
        void SetForce(Vector3 newtons);
    }

    /// <summary>Records procedure events for the session record.</summary>
    public interface ISessionRecorder
    {
        void Record(long tMs, string name, string dataJson);
    }

    public sealed class NullProcedureModule : IProcedureModule
    {
        public string Id => "none";
        public string CurrentInstrument => null;
        public bool IsComplete => false;
        public event Action<string, string> EventEmitted { add { } remove { } }
        public void Begin(SimulationComposition composition) { }
        public void Tick(float deltaTime) { }
        public string CaptureCheckpoint() => null;
        public void Restore(string checkpointJson) { }
        public string BuildSummary() => "{}";
        public bool HasPanel(ContextPanel panel) => panel == ContextPanel.Settings;
        public void BuildPanel(ContextPanel panel, VisualElement container) =>
            container.Add(new Label("No procedure loaded."));
    }

    public sealed class NullRigidInteraction : IRigidInteraction
    {
        public void RegisterInstrument(string instrumentId, Rigidbody body) { }
        public void UnregisterInstrument(string instrumentId) { }
        public bool TryGetContact(string instrumentId, out ContactInfo contact) { contact = default; return false; }
    }

    public sealed class NullBiomechanicsSolver : IBiomechanicsSolver
    {
        public bool IsAvailable => false;
        public void Step(float deltaTime) { }
        public Vector3 ContactForce(string instrumentId) => Vector3.zero;
    }

    public sealed class NullHapticDevice : IHapticDevice
    {
        public bool IsAvailable => false;
        public void Start() { }
        public void Stop() { }
        public bool TryGetPose(out Vector3 position, out Quaternion rotation) { position = default; rotation = Quaternion.identity; return false; }
        public void SetForce(Vector3 newtons) { }
    }

    public sealed class NullSessionRecorder : ISessionRecorder
    {
        public void Record(long tMs, string name, string dataJson) { }
    }

    /// <summary>Forwards procedure events to the shell as "event" frames.</summary>
    public sealed class IpcSessionRecorder : ISessionRecorder
    {
        readonly Ipc.IpcClient _client;
        public IpcSessionRecorder(Ipc.IpcClient client) => _client = client;
        public void Record(long tMs, string name, string dataJson) =>
            _client.Send(seq => Ipc.OutFrames.Event(seq, tMs, name, dataJson));
    }
}
