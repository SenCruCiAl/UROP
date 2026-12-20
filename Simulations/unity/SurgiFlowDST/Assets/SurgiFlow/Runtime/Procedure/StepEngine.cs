// StepEngine.cs
// Generic, data-driven step engine behind DataDrivenProcedureModule. Plain C# (no UnityEngine) so it is testable
// outside Unity. It knows only steps, named events and the generic metrics in ProcedureDefinition: no procedure-specific
// or clinical logic, and no score. Time is simulation time from Tick (pauses excluded by the caller).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using SurgiFlow.Runtime.Ipc;

namespace SurgiFlow.Runtime.Procedure
{
    public sealed class StepEngine
    {
        const int CheckpointVersion = 1;

        readonly ProcedureDefinition _def;
        readonly double?[] _durationsMs;                       // per step, null until completed
        readonly Dictionary<string, long> _counts = new Dictionary<string, long>(StringComparer.Ordinal);     // events named by count metrics
        readonly Dictionary<string, long> _errorCounts = new Dictionary<string, long>(StringComparer.Ordinal);
        readonly Dictionary<string, double> _max = new Dictionary<string, double>(StringComparer.Ordinal);   // metric id -> max
        double _clockMs, _stepStartMs;
        int _step;
        bool _started;

        /// <summary>(name, data JSON object): step_started, step_completed, error_event and every reported event as-is.</summary>
        public event Action<string, string> EventEmitted;

        public StepEngine(ProcedureDefinition definition)
        {
            _def = definition ?? throw new ArgumentNullException(nameof(definition));
            _durationsMs = new double?[_def.Steps.Count];
        }

        public ProcedureDefinition Definition => _def;
        public int StepIndex => _step;
        public bool IsComplete => _step >= _def.Steps.Count;
        /// <summary>Null once every step is complete.</summary>
        public StepDef CurrentStep => IsComplete ? null : _def.Steps[_step];

        public void Tick(double deltaSeconds)
        {
            EnsureStarted();
            if (deltaSeconds > 0) _clockMs += deltaSeconds * 1000.0;
        }

        /// <summary>Manual confirmation. Refused (false) unless the current step completes on "manual".</summary>
        public bool Confirm()
        {
            EnsureStarted();
            var s = CurrentStep;
            if (s == null || s.CompleteEvent != null) return false;
            CompleteStep("manual");
            return true;
        }

        /// <summary>An interaction event (from InteractionZone or other interaction code). Passed through to the record,
        /// then matched against errors, metrics and the current step's completeOn. False (and ignored) when the name is
        /// not an id, is reserved, or data is not a JSON object.</summary>
        public bool Report(string name, string dataJson)
        {
            if (!ProcedureDefinition.IsId(name) || Array.IndexOf(ProcedureDefinition.ReservedEvents, name) >= 0) return false;
            if (string.IsNullOrWhiteSpace(dataJson)) dataJson = "{}";
            var data = JsonRaw.ParseObject(dataJson);
            if (data == null) return false;
            EnsureStarted();

            Emit(name, dataJson);

            foreach (var e in _def.Errors)
            {
                if (e.Event != name) continue;
                _errorCounts.TryGetValue(e.Id, out long n);
                _errorCounts[e.Id] = n + 1;
                Emit("error_event", new JsonWriter().Str("error", e.Id).Str("event", name).Str("step", CurrentStep?.Id).ToString());
            }

            foreach (var m in _def.Metrics)
            {
                var c = m.Compute;
                if (c == null || c.Event != name) continue;
                if (c.Kind == MetricKind.Count)
                {
                    _counts.TryGetValue(name, out long n);
                    _counts[name] = n + 1;
                }
                else if (c.Kind == MetricKind.Max && data.TryGetValue(c.Field, out string raw) && TryNumber(raw, out double v))
                {
                    if (!_max.TryGetValue(m.Id, out double cur) || v > cur) _max[m.Id] = v;
                }
            }

            var s = CurrentStep;
            if (s != null && s.CompleteEvent == name && UsesInstrument(s, data)) CompleteStep("event");
            return true;
        }

        /// <summary>False when the event names an instrument the step does not list: the wrong tool does not complete a step.</summary>
        static bool UsesInstrument(StepDef s, Dictionary<string, string> data) =>
            s.Instruments.Length == 0 || !data.TryGetValue("instrument", out string raw) || Array.IndexOf(s.Instruments, JsonRaw.Unquote(raw)) >= 0;

        void EnsureStarted()
        {
            if (_started) return;
            _started = true;
            if (!IsComplete) EmitStepStarted();
        }

        void CompleteStep(string by)
        {
            var s = CurrentStep;
            double dur = _clockMs - _stepStartMs;
            _durationsMs[_step] = dur;
            Emit("step_completed", new JsonWriter().Str("step", s.Id).Int("index", _step).Int("durationMs", (long)Math.Round(dur)).Str("by", by).ToString());
            _step++;
            _stepStartMs = _clockMs;
            if (!IsComplete) EmitStepStarted();
        }

        void EmitStepStarted() =>
            Emit("step_started", new JsonWriter().Str("step", CurrentStep.Id).Int("index", _step).ToString());

        void Emit(string name, string data) => EventEmitted?.Invoke(name, data);

        // ---- summary (metrics + units, never a score) ----

        public string BuildSummary()
        {
            int done = 0;
            var steps = new List<string>();
            for (int i = 0; i < _def.Steps.Count; i++)
            {
                bool completed = _durationsMs[i].HasValue;
                if (completed) done++;
                double? dur = completed ? _durationsMs[i] : (i == _step && _started ? _clockMs - _stepStartMs : (double?)null);
                steps.Add(new JsonWriter().Str("id", _def.Steps[i].Id).Raw("durationMs", dur.HasValue ? Num(Math.Round(dur.Value)) : "null").Bool("completed", completed).ToString());
            }
            var errors = _def.Errors.ConvertAll(e =>
            {
                _errorCounts.TryGetValue(e.Id, out long n);
                return new JsonWriter().Str("id", e.Id).Str("name", e.Name).Int("count", n).ToString();
            });
            var metrics = _def.Metrics.ConvertAll(m => new JsonWriter().Str("id", m.Id).Str("name", m.Name).Str("unit", m.Unit)
                .Raw("value", MetricValue(m)).Bool("computed", m.Compute != null).ToString());

            return new JsonWriter()
                .Str("procedure", _def.Id)
                .Str("validationStatus", _def.ValidationStatus)
                .Bool("completed", IsComplete)
                .Int("stepsCompleted", done)
                .Int("stepsTotal", _def.Steps.Count)
                .Raw("steps", JsonArray(steps), "[]")
                .Raw("errors", JsonArray(errors), "[]")
                .Raw("metrics", JsonArray(metrics), "[]")
                .ToString();
        }

        string MetricValue(MetricDef m)
        {
            var c = m.Compute;
            if (c == null) return "null";
            switch (c.Kind)
            {
                case MetricKind.Count:
                    _counts.TryGetValue(c.Event, out long n);
                    return n.ToString(CultureInfo.InvariantCulture);
                case MetricKind.Max:
                    return _max.TryGetValue(m.Id, out double v) ? Num(v) : "null";
                default:
                    double? ms = _durationsMs[_def.Steps.FindIndex(s => s.Id == c.Step)];
                    return ms.HasValue ? Num(m.Unit == "s" ? ms.Value / 1000.0 : ms.Value) : "null";
            }
        }

        // ---- checkpoint ----

        public string Capture()
        {
            var durs = new List<string>();
            foreach (var d in _durationsMs) durs.Add(d.HasValue ? Num(d.Value) : "null");
            return new JsonWriter()
                .Int("v", CheckpointVersion)
                .Raw("clockMs", Num(_clockMs))
                .Int("step", _step)
                .Raw("stepStartMs", Num(_stepStartMs))
                .Raw("durationsMs", JsonArray(durs), "[]")
                .Raw("counts", Map(_counts))
                .Raw("errors", Map(_errorCounts))
                .Raw("max", Map(_max))
                .ToString();
        }

        /// <summary>Restores a Capture() result. False (state untouched) when it is malformed or does not fit this definition.</summary>
        public bool Restore(string json)
        {
            var o = JsonRaw.ParseObject(json);
            if (o == null || !o.TryGetValue("v", out string v) || v != "1") return false;
            if (!Get(o, "clockMs", out double clock) || !Get(o, "stepStartMs", out double start) || !Get(o, "step", out double stepD)) return false;
            int step = (int)stepD;
            if (step != stepD || step < 0 || step > _def.Steps.Count || start > clock || clock < 0) return false;
            if (!o.TryGetValue("durationsMs", out string dRaw)) return false;
            var durs = JsonRaw.ParseArray(dRaw);
            if (durs == null || durs.Count != _def.Steps.Count) return false;
            var parsedDurs = new double?[durs.Count];
            for (int i = 0; i < durs.Count; i++)
            {
                if (durs[i] == "null") continue;
                if (!TryNumber(durs[i], out double d)) return false;
                parsedDurs[i] = d;
            }
            if (!ReadMap(o, "counts", out var counts) || !ReadMap(o, "errors", out var errs) || !ReadMap(o, "max", out var max)) return false;

            _clockMs = clock; _stepStartMs = start; _step = step;
            Array.Copy(parsedDurs, _durationsMs, parsedDurs.Length);
            _counts.Clear(); foreach (var kv in counts) _counts[kv.Key] = (long)kv.Value;
            _errorCounts.Clear(); foreach (var kv in errs) _errorCounts[kv.Key] = (long)kv.Value;
            _max.Clear(); foreach (var kv in max) _max[kv.Key] = kv.Value;
            _started = true; // the step in progress was already announced in the crashed session
            return true;
        }

        static bool Get(Dictionary<string, string> o, string key, out double v)
        {
            v = 0;
            return o.TryGetValue(key, out string raw) && TryNumber(raw, out v);
        }

        static bool ReadMap(Dictionary<string, string> o, string key, out Dictionary<string, double> map)
        {
            map = null;
            if (!o.TryGetValue(key, out string raw)) return false;
            var m = JsonRaw.ParseObject(raw);
            if (m == null) return false;
            map = new Dictionary<string, double>(StringComparer.Ordinal);
            foreach (var kv in m)
            {
                if (!TryNumber(kv.Value, out double d)) return false;
                map[kv.Key] = d;
            }
            return true;
        }

        // ---- JSON helpers ----

        /// <summary>Raw JSON number only (a quoted "9" is not a number); finite values only.</summary>
        static bool TryNumber(string raw, out double v)
        {
            v = 0;
            return raw != null && raw.Length > 0 && (raw[0] == '-' || char.IsDigit(raw[0]))
                && double.TryParse(raw, NumberStyles.Float, CultureInfo.InvariantCulture, out v) && !double.IsNaN(v) && !double.IsInfinity(v);
        }

        static string Num(double v) => v.ToString("R", CultureInfo.InvariantCulture);

        static string JsonArray(List<string> items) => "[" + string.Join(",", items) + "]";

        static string Map<T>(Dictionary<string, T> m)
        {
            var sb = new StringBuilder("{");
            foreach (var kv in m)
            {
                if (sb.Length > 1) sb.Append(',');
                JsonWriter.WriteString(sb, kv.Key);
                sb.Append(':').Append(Convert.ToDouble(kv.Value, CultureInfo.InvariantCulture).ToString("R", CultureInfo.InvariantCulture));
            }
            return sb.Append('}').ToString();
        }
    }
}
