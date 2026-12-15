// ProcedureDefinition.cs
// Plain C# mirror of Code/contracts/procedure-definition.schema.json (procedure.json inside a package), parsed with the
// strict JsonRaw parser. Procedures are data, the engine is code: nothing here knows any particular procedure.
// Invalid files throw InvalidDataException whose message starts with "procedure.json" and names the offending path.
// Runtime extensions beyond the contract (all optional, reported to the lead): instruments[].tipNode,
// metrics[].compute, top-level zones.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text.RegularExpressions;
using SurgiFlow.Runtime.Ipc;

namespace SurgiFlow.Runtime.Procedure
{
    public enum MetricKind { Count, Max, StepDuration }

    public sealed class SourcedValue { public double Value; public string Unit, Source; }
    public sealed class AnatomyDef { public string Id, Name, Node, Provenance; }
    public sealed class InstrumentDef { public string Id, Name, Node, TipNode; public Dictionary<string, SourcedValue> Dimensions; }
    /// <summary>CompleteEvent null means the trainee confirms the step manually.</summary>
    public sealed class StepDef { public string Id, Title, Goal, CompleteEvent; public string[] Instruments; }
    public sealed class ErrorDef { public string Id, Name, Definition, Event; }
    /// <summary>Count: times Event was reported. Max: largest numeric data[Field] of Event. StepDuration: time of Step (unit s or ms).</summary>
    public sealed class MetricCompute { public MetricKind Kind; public string Event, Field, Step; }
    /// <summary>Compute null: described for the record but not computed by the runtime (value null in the summary).</summary>
    public sealed class MetricDef { public string Id, Name, Unit, Definition, Source; public MetricCompute Compute; }
    /// <summary>A trigger volume built from glTF node Node; emits EnterEvent / ExitEvent (optional) for registered instrument tips.</summary>
    public sealed class ZoneDef { public string Node, EnterEvent, ExitEvent; }

    public sealed class ProcedureDefinition
    {
        public const string FileName = "procedure.json";
        /// <summary>Event names the engine emits itself; data may not use them.</summary>
        public static readonly string[] ReservedEvents = { "step_started", "step_completed", "error_event" };

        public string Id, Title, ValidationStatus, Disclaimer;
        public List<AnatomyDef> Anatomy = new List<AnatomyDef>();
        public List<InstrumentDef> Instruments = new List<InstrumentDef>();
        public List<StepDef> Steps = new List<StepDef>();
        public List<ErrorDef> Errors = new List<ErrorDef>();
        public List<MetricDef> Metrics = new List<MetricDef>();
        public List<ZoneDef> Zones = new List<ZoneDef>();

        static readonly Regex IdPattern = new Regex(@"^[a-z0-9]+(?:[._-][a-z0-9]+)*$", RegexOptions.CultureInvariant);
        static readonly string[] Statuses = { "draft", "internal-review", "clinician-reviewed" };

        public static bool IsId(string s) => s != null && IdPattern.IsMatch(s);

        public static ProcedureDefinition Parse(string json)
        {
            var o = new Obj(json, "");
            o.Only("schema", "id", "title", "validationStatus", "disclaimer", "anatomy", "instruments", "steps", "errors", "metrics", "zones");
            if (o.Raw("schema", true) != "1") throw Err("schema", "must be 1");
            var d = new ProcedureDefinition
            {
                Id = o.Id("id", true),
                Title = o.Str("title", true, nonEmpty: true),
                ValidationStatus = o.Str("validationStatus", true),
                Disclaimer = o.Str("disclaimer", false),
            };
            if (Array.IndexOf(Statuses, d.ValidationStatus) < 0) throw Err("validationStatus", "must be one of " + string.Join(", ", Statuses));

            foreach (var a in o.Items("anatomy", false))
            {
                a.Only("id", "name", "node", "provenance");
                d.Anatomy.Add(new AnatomyDef { Id = a.Id("id", true), Name = a.Str("name", true), Node = a.Str("node", true), Provenance = a.Str("provenance", false) });
            }
            foreach (var a in o.Items("instruments", true))
            {
                a.Only("id", "name", "node", "tipNode", "dimensions");
                var ins = new InstrumentDef
                {
                    Id = a.Id("id", true), Name = a.Str("name", true), Node = a.Str("node", true), TipNode = a.Str("tipNode", false),
                    Dimensions = new Dictionary<string, SourcedValue>(StringComparer.Ordinal),
                };
                var dims = a.Child("dimensions", false);
                if (dims != null)
                    foreach (string key in dims.Keys)
                    {
                        var v = dims.Child(key, true);
                        v.Only("value", "unit", "source");
                        ins.Dimensions[key] = new SourcedValue { Value = v.Num("value"), Unit = v.Str("unit", true), Source = v.Str("source", true, nonEmpty: true) };
                    }
                d.Instruments.Add(ins);
            }
            var instrumentIds = Unique(d.Instruments.ConvertAll(x => x.Id), "instruments");

            var steps = o.Items("steps", true);
            if (steps.Count == 0) throw Err("steps", "needs at least one step");
            foreach (var s in steps)
            {
                s.Only("id", "title", "goal", "instruments", "completeOn");
                var step = new StepDef { Id = s.Id("id", true), Title = s.Str("title", true), Goal = s.Str("goal", true) };
                var ids = s.Strings("instruments");
                foreach (string i in ids)
                    if (!instrumentIds.Contains(i)) throw Err(s.Path + ".instruments", "unknown instrument '" + i + "'");
                step.Instruments = ids.ToArray();
                string raw = s.Raw("completeOn", true);
                if (raw.StartsWith("\"", StringComparison.Ordinal))
                {
                    if (JsonRaw.Unquote(raw) != "manual") throw Err(s.Path + ".completeOn", "must be \"manual\" or {\"event\": id}");
                }
                else
                {
                    var c = s.Child("completeOn", true);
                    c.Only("event");
                    step.CompleteEvent = c.Event("event", true);
                }
                d.Steps.Add(step);
            }
            var stepIds = Unique(d.Steps.ConvertAll(x => x.Id), "steps");

            foreach (var e in o.Items("errors", false))
            {
                e.Only("id", "name", "definition", "event");
                d.Errors.Add(new ErrorDef { Id = e.Id("id", true), Name = e.Str("name", true), Definition = e.Str("definition", true), Event = e.Event("event", true) });
            }
            Unique(d.Errors.ConvertAll(x => x.Id), "errors");

            foreach (var m in o.Items("metrics", true))
            {
                m.Only("id", "name", "unit", "definition", "source", "compute");
                var md = new MetricDef { Id = m.Id("id", true), Name = m.Str("name", true), Unit = m.Str("unit", true), Definition = m.Str("definition", true), Source = m.Str("source", false) };
                var c = m.Child("compute", false);
                if (c != null)
                {
                    string kind = c.Str("kind", true);
                    if (kind == "count") { c.Only("kind", "event"); md.Compute = new MetricCompute { Kind = MetricKind.Count, Event = c.Event("event", true) }; }
                    else if (kind == "max") { c.Only("kind", "event", "field"); md.Compute = new MetricCompute { Kind = MetricKind.Max, Event = c.Event("event", true), Field = c.Str("field", true, nonEmpty: true) }; }
                    else if (kind == "stepDuration")
                    {
                        c.Only("kind", "step");
                        md.Compute = new MetricCompute { Kind = MetricKind.StepDuration, Step = c.Id("step", true) };
                        if (!stepIds.Contains(md.Compute.Step)) throw Err(c.Path + ".step", "unknown step '" + md.Compute.Step + "'");
                        if (md.Unit != "s" && md.Unit != "ms") throw Err(m.Path + ".unit", "stepDuration metrics need unit \"s\" or \"ms\"");
                    }
                    else throw Err(c.Path + ".kind", "must be count, max or stepDuration");
                }
                d.Metrics.Add(md);
            }
            Unique(d.Metrics.ConvertAll(x => x.Id), "metrics");

            foreach (var z in o.Items("zones", false))
            {
                z.Only("node", "enterEvent", "exitEvent");
                d.Zones.Add(new ZoneDef { Node = z.Str("node", true, nonEmpty: true), EnterEvent = z.Event("enterEvent", true), ExitEvent = z.Event("exitEvent", false) });
            }
            return d;
        }

        static HashSet<string> Unique(List<string> ids, string path)
        {
            var set = new HashSet<string>(StringComparer.Ordinal);
            foreach (string id in ids) if (!set.Add(id)) throw Err(path, "duplicate id '" + id + "'");
            return set;
        }

        static InvalidDataException Err(string path, string what) =>
            new InvalidDataException(FileName + (path.Length == 0 ? "" : ": " + path.TrimStart('.')) + ": " + what);

        /// <summary>One JSON object being read, with its path for error messages.</summary>
        sealed class Obj
        {
            readonly Dictionary<string, string> _m;
            public readonly string Path;

            public Obj(string raw, string path)
            {
                Path = path;
                _m = JsonRaw.ParseObject(raw) ?? throw Err(path, "must be a JSON object");
            }

            public IEnumerable<string> Keys => _m.Keys;

            public void Only(params string[] allowed)
            {
                foreach (string k in _m.Keys) if (Array.IndexOf(allowed, k) < 0) throw Err(Path, "unknown key '" + k + "'");
            }

            public string Raw(string key, bool required)
            {
                if (_m.TryGetValue(key, out string v)) return v;
                if (required) throw Err(Path + "." + key, "is required");
                return null;
            }

            public string Str(string key, bool required, bool nonEmpty = false)
            {
                string raw = Raw(key, required);
                if (raw == null) return null;
                string s = raw.StartsWith("\"", StringComparison.Ordinal) ? JsonRaw.Unquote(raw) : null;
                if (s == null) throw Err(Path + "." + key, "must be a string");
                if (nonEmpty && s.Length == 0) throw Err(Path + "." + key, "must not be empty");
                return s;
            }

            public string Id(string key, bool required)
            {
                string s = Str(key, required);
                if (s != null && !IsId(s)) throw Err(Path + "." + key, "'" + s + "' is not a valid id (lowercase letters, digits, . _ -)");
                return s;
            }

            public string Event(string key, bool required)
            {
                string s = Id(key, required);
                if (s != null && Array.IndexOf(ReservedEvents, s) >= 0) throw Err(Path + "." + key, "'" + s + "' is reserved for engine events");
                return s;
            }

            public double Num(string key)
            {
                string raw = Raw(key, true);
                if (!(raw.Length > 0 && (raw[0] == '-' || char.IsDigit(raw[0])))
                    || !double.TryParse(raw, NumberStyles.Float, CultureInfo.InvariantCulture, out double v) || double.IsInfinity(v))
                    throw Err(Path + "." + key, "must be a finite number");
                return v;
            }

            public Obj Child(string key, bool required)
            {
                string raw = Raw(key, required);
                return raw == null ? null : new Obj(raw, Path + "." + key);
            }

            public List<Obj> Items(string key, bool required)
            {
                var list = new List<Obj>();
                string raw = Raw(key, required);
                if (raw == null) return list;
                var items = JsonRaw.ParseArray(raw) ?? throw Err(Path + "." + key, "must be an array");
                for (int i = 0; i < items.Count; i++) list.Add(new Obj(items[i], Path + "." + key + "[" + i + "]"));
                return list;
            }

            public List<string> Strings(string key)
            {
                var list = new List<string>();
                string raw = Raw(key, false);
                if (raw == null) return list;
                var items = JsonRaw.ParseArray(raw) ?? throw Err(Path + "." + key, "must be an array");
                foreach (string item in items)
                {
                    string s = JsonRaw.Unquote(item);
                    if (!IsId(s)) throw Err(Path + "." + key, "items must be ids");
                    list.Add(s);
                }
                return list;
            }
        }
    }
}
