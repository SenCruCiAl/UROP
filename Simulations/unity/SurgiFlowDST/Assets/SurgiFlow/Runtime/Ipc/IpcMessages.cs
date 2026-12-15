// IpcMessages.cs
// Frame builders and DTOs for protocol 1 (Code/contracts/README.md section 1). Field names match the contract exactly.
using System;
using System.Collections.Generic;
using UnityEngine;

namespace SurgiFlow.Runtime.Ipc
{
    public static class RuntimeInfo
    {
        public const int Protocol = 1;
        /// <summary>Runtime version reported in hello and checked against a package's minRuntime.</summary>
        public const string Version = "0.1.0";
    }

    public static class Phase
    {
        public const string Loading = "loading", Running = "running", Paused = "paused", Ending = "ending";
    }

    /// <summary>Unity -> shell frames. Each builder takes the sender sequence number assigned by IpcClient.</summary>
    public static class OutFrames
    {
        static JsonWriter Frame(string type, long seq) => new JsonWriter().Str("type", type).Int("seq", seq);

        public static string Hello(long seq, string token) =>
            Frame("hello", seq).Str("token", token).Int("protocol", RuntimeInfo.Protocol).Str("runtimeVersion", RuntimeInfo.Version).ToString();

        public static string Ready(long seq, string simulationId, string version) =>
            Frame("ready", seq).Str("simulationId", simulationId).Str("version", version).ToString();

        public static string Heartbeat(long seq) => Frame("heartbeat", seq).ToString();

        public static string State(long seq, string phase, long elapsedMs) =>
            Frame("state", seq).Str("phase", phase).Int("elapsedMs", elapsedMs).ToString();

        public static string Event(long seq, long tMs, string name, string dataJson) =>
            Frame("event", seq).Int("t", tMs).Str("name", name).Raw("data", SafeObject(dataJson)).ToString();

        public static string Checkpoint(long seq, string stateJson) =>
            Frame("checkpoint", seq).Raw("state", SafeObject(stateJson)).ToString();

        public static string Ended(long seq, bool completed, string summaryJson) =>
            Frame("ended", seq).Str("status", completed ? "completed" : "aborted").Raw("summary", SafeObject(summaryJson)).ToString();

        public static string Error(long seq, string code, string message, bool fatal) =>
            Frame("error", seq).Str("code", code).Str("message", message).Bool("fatal", fatal).ToString();

        // A malformed object from a procedure module must not corrupt the frame and get the session killed.
        static string SafeObject(string json)
        {
            if (string.IsNullOrWhiteSpace(json)) return "{}";
            if (JsonRaw.ParseObject(json) != null) return json;
            Debug.LogWarning("[SurgiFlow] dropped malformed JSON object from procedure module");
            return "{}";
        }
    }

    /// <summary>A shell -> Unity frame with its members kept as raw JSON.</summary>
    public sealed class InMessage
    {
        public string Type;
        public long Seq;
        public Dictionary<string, string> Members;

        public static InMessage Parse(string line)
        {
            var m = JsonRaw.ParseObject(line);
            if (m == null || !m.TryGetValue("type", out var t)) return null;
            var msg = new InMessage { Type = JsonRaw.Unquote(t), Members = m };
            if (m.TryGetValue("seq", out var s)) long.TryParse(s, out msg.Seq);
            return msg.Type == null ? null : msg;
        }

        public string Raw(string key) => Members.TryGetValue(key, out var v) ? v : null;
        public string String(string key) => JsonRaw.Unquote(Raw(key));
    }

    [Serializable] public sealed class SimulationRef { public string id; public string version; public string packageDir; }
    [Serializable] public sealed class SessionSettings { public string quality; public string locale; public bool reducedMotion; }

    public sealed class WelcomeMessage
    {
        public string SessionId;
        public SimulationRef Simulation;
        /// <summary>Checkpoint state JSON to resume from, or null for a fresh start.</summary>
        public string ResumeFrom;
        public SessionSettings Settings;

        public static WelcomeMessage From(InMessage m)
        {
            string resume = m.Raw("resumeFrom");
            string sim = m.Raw("simulation"), settings = m.Raw("settings");
            return new WelcomeMessage
            {
                SessionId = m.String("sessionId"),
                Simulation = sim != null && sim != "null" ? JsonUtility.FromJson<SimulationRef>(sim) : null,
                ResumeFrom = resume == null || resume == "null" ? null : resume,
                Settings = settings != null && settings != "null" ? JsonUtility.FromJson<SessionSettings>(settings) : new SessionSettings(),
            };
        }
    }
}
