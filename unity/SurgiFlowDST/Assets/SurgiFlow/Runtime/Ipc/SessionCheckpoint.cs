// SessionCheckpoint.cs
// The checkpoint `state` SessionHost sends: {"elapsedMs": n, "module": <procedure module state or null>}.
// Still opaque to the shell; it lets crash recovery continue the session clock instead of restarting it at 0.
using System.Globalization;

namespace SurgiFlow.Runtime.Ipc
{
    public static class SessionCheckpoint
    {
        const string ElapsedKey = "elapsedMs", ModuleKey = "module";

        /// <summary>Wraps the module state (null or malformed becomes JSON null) with the session elapsed time.</summary>
        public static string Wrap(long elapsedMs, string moduleJson)
        {
            string module = moduleJson != null && JsonRaw.ParseObject(moduleJson) != null ? moduleJson : "null";
            return new JsonWriter().Int(ElapsedKey, elapsedMs < 0 ? 0 : elapsedMs).Raw(ModuleKey, module).ToString();
        }

        /// <summary>Returns the module state to Restore (null if none) and the elapsed time to resume from.
        /// A resumeFrom without the wrapper (older checkpoints) is treated as module state with elapsed 0.</summary>
        public static string Unwrap(string resumeFrom, out long elapsedMs)
        {
            elapsedMs = 0;
            var o = JsonRaw.ParseObject(resumeFrom);
            // Exactly these two keys, so a legacy module state that happens to have an "elapsedMs" field is not mistaken for the wrapper.
            if (o == null || o.Count != 2 || !o.TryGetValue(ElapsedKey, out string e) || !o.TryGetValue(ModuleKey, out string module)
                || !long.TryParse(e, NumberStyles.Integer, CultureInfo.InvariantCulture, out long ms))
                return resumeFrom;
            elapsedMs = ms < 0 ? 0 : ms;
            return module == "null" ? null : module;
        }
    }
}
