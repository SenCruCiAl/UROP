// SimulationComposition.cs
// Wires the subsystem seams together. Everything defaults to a null implementation; a procedure package or
// bootstrap script swaps in real ones with Use(...) before SessionHost begins the session.
using UnityEngine;

namespace SurgiFlow.Runtime.Subsystems
{
    public sealed class SimulationComposition : MonoBehaviour
    {
        public IProcedureModule Procedure { get; private set; } = new NullProcedureModule();
        public IRigidInteraction Rigid { get; private set; } = new NullRigidInteraction();
        public IBiomechanicsSolver Biomechanics { get; private set; } = new NullBiomechanicsSolver();
        public IHapticDevice Haptics { get; private set; } = new NullHapticDevice();
        public ISessionRecorder Recorder { get; private set; } = new NullSessionRecorder();

        public bool Paused { get; set; }

        public void Use(IProcedureModule m) => Procedure = m ?? new NullProcedureModule();
        public void Use(IRigidInteraction r) => Rigid = r ?? new NullRigidInteraction();
        public void Use(IBiomechanicsSolver b) => Biomechanics = b ?? new NullBiomechanicsSolver();
        public void Use(IHapticDevice h) => Haptics = h ?? new NullHapticDevice();
        public void Use(ISessionRecorder r) => Recorder = r ?? new NullSessionRecorder();

        public bool Running { get; private set; }

        public void Begin()
        {
            if (Running) return;
            Running = true;
            Procedure.EventEmitted += OnProcedureEvent;
            if (Haptics.IsAvailable) Haptics.Start();
            Procedure.Begin(this);
        }

        /// <summary>Simulation time in ms since Begin, excluding pauses. Set by SessionHost.</summary>
        public long ElapsedMs { get; set; }

        void OnProcedureEvent(string name, string dataJson) => Recorder.Record(ElapsedMs, name, dataJson);

        void Update()
        {
            if (!Running || Paused) return;
            float dt = Time.deltaTime;
            Biomechanics.Step(dt);
            Procedure.Tick(dt);
        }

        void OnDestroy()
        {
            if (!Running) return;
            Procedure.EventEmitted -= OnProcedureEvent;
            Haptics.SetForce(Vector3.zero);
            Haptics.Stop();
        }
    }
}
