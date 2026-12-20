using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using SurgiFlow.Runtime.Ipc;
using SurgiFlow.Runtime.Procedure;

namespace SurgiFlow.Runtime.Tests
{
    // Generic fixture: neutral names, no clinical content. The engine must work for any procedure.json.
    public class ProcedureTests
    {
        const string Valid = @"{
  ""schema"": 1, ""id"": ""test.proc"", ""title"": ""Test"", ""validationStatus"": ""draft"",
  ""disclaimer"": ""Training only."",
  ""anatomy"": [ { ""id"": ""part-a"", ""name"": ""Part A"", ""node"": ""NodeA"" } ],
  ""instruments"": [
    { ""id"": ""tool-1"", ""name"": ""Tool One"", ""node"": ""Tool1"", ""tipNode"": ""Tool1Tip"",
      ""dimensions"": { ""length"": { ""value"": 21, ""unit"": ""mm"", ""source"": ""unverified"" } } },
    { ""id"": ""tool-2"", ""name"": ""Tool Two"", ""node"": ""Tool2"" } ],
  ""steps"": [
    { ""id"": ""s1"", ""title"": ""One"", ""goal"": ""g1"", ""instruments"": [""tool-1""], ""completeOn"": { ""event"": ""zone_a_entered"" } },
    { ""id"": ""s2"", ""title"": ""Two"", ""goal"": ""g2"", ""completeOn"": ""manual"" } ],
  ""errors"": [ { ""id"": ""err-x"", ""name"": ""X"", ""definition"": ""d"", ""event"": ""zone_b_entered"" } ],
  ""zones"": [ { ""node"": ""NodeB"", ""enterEvent"": ""zone_b_entered"", ""exitEvent"": ""zone_b_exited"" } ],
  ""metrics"": [
    { ""id"": ""m-count"", ""name"": ""B entries"", ""unit"": ""count"", ""definition"": ""d"", ""compute"": { ""kind"": ""count"", ""event"": ""zone_b_entered"" } },
    { ""id"": ""m-max"", ""name"": ""Max depth"", ""unit"": ""mm"", ""definition"": ""d"", ""compute"": { ""kind"": ""max"", ""event"": ""zone_b_exited"", ""field"": ""maxDepthMm"" } },
    { ""id"": ""m-time"", ""name"": ""Step one time"", ""unit"": ""s"", ""definition"": ""d"", ""compute"": { ""kind"": ""stepDuration"", ""step"": ""s1"" } },
    { ""id"": ""m-free"", ""name"": ""Not computed"", ""unit"": ""mm"", ""definition"": ""d"" } ]
}";

        List<(string name, string data)> _events;
        StepEngine _engine;

        [SetUp]
        public void SetUp()
        {
            _events = new List<(string, string)>();
            _engine = new StepEngine(ProcedureDefinition.Parse(Valid));
            _engine.EventEmitted += (n, d) => _events.Add((n, d));
        }

        static Dictionary<string, string> Obj(string json) => JsonRaw.ParseObject(json);

        [Test]
        public void ParsesAllSections()
        {
            var d = ProcedureDefinition.Parse(Valid);
            Assert.AreEqual("test.proc", d.Id);
            Assert.AreEqual("draft", d.ValidationStatus);
            Assert.AreEqual("NodeA", d.Anatomy[0].Node);
            Assert.AreEqual("Tool1Tip", d.Instruments[0].TipNode);
            Assert.AreEqual(21, d.Instruments[0].Dimensions["length"].Value);
            Assert.AreEqual("unverified", d.Instruments[0].Dimensions["length"].Source);
            Assert.AreEqual("zone_a_entered", d.Steps[0].CompleteEvent);
            Assert.IsNull(d.Steps[1].CompleteEvent); // manual
            Assert.AreEqual(new[] { "tool-1" }, d.Steps[0].Instruments);
            Assert.AreEqual("zone_b_entered", d.Errors[0].Event);
            Assert.AreEqual("NodeB", d.Zones[0].Node);
            Assert.AreEqual(MetricKind.Max, d.Metrics[1].Compute.Kind);
            Assert.AreEqual("maxDepthMm", d.Metrics[1].Compute.Field);
            Assert.IsNull(d.Metrics[3].Compute);
        }

        [Test]
        public void MinimalSchemaFileWithoutExtensionsParses()
        {
            var d = ProcedureDefinition.Parse(@"{""schema"":1,""id"":""p"",""title"":""T"",""validationStatus"":""draft"",
                ""instruments"":[],""steps"":[{""id"":""s"",""title"":""t"",""goal"":""g"",""completeOn"":""manual""}],""metrics"":[]}");
            Assert.AreEqual(0, d.Anatomy.Count);
            Assert.AreEqual(0, d.Errors.Count);
            Assert.AreEqual(0, d.Zones.Count);
        }

        [TestCase("not json", "JSON object")]
        [TestCase(@"{""schema"":2}", "schema")]
        [TestCase(@"{""schema"":1,""id"":""p"",""title"":""T"",""validationStatus"":""draft"",""instruments"":[],""steps"":[],""metrics"":[]}", "steps")]
        [TestCase(@"{""schema"":1,""id"":""Bad Id"",""title"":""T"",""validationStatus"":""draft"",""instruments"":[],""steps"":[{""id"":""s"",""title"":""t"",""goal"":""g"",""completeOn"":""manual""}],""metrics"":[]}", "id")]
        [TestCase(@"{""schema"":1,""id"":""p"",""title"":""T"",""validationStatus"":""approved"",""instruments"":[],""steps"":[{""id"":""s"",""title"":""t"",""goal"":""g"",""completeOn"":""manual""}],""metrics"":[]}", "validationStatus")]
        [TestCase(@"{""schema"":1,""id"":""p"",""title"":""T"",""validationStatus"":""draft"",""instruments"":[],""steps"":[{""id"":""s"",""title"":""t"",""goal"":""g"",""completeOn"":""auto""}],""metrics"":[]}", "completeOn")]
        [TestCase(@"{""schema"":1,""id"":""p"",""title"":""T"",""validationStatus"":""draft"",""instruments"":[],""steps"":[{""id"":""s"",""title"":""t"",""goal"":""g"",""completeOn"":""manual"",""instruments"":[""nope""]}],""metrics"":[]}", "unknown instrument")]
        [TestCase(@"{""schema"":1,""id"":""p"",""title"":""T"",""validationStatus"":""draft"",""instruments"":[],""steps"":[{""id"":""s"",""title"":""t"",""goal"":""g"",""completeOn"":""manual""},{""id"":""s"",""title"":""t"",""goal"":""g"",""completeOn"":""manual""}],""metrics"":[]}", "duplicate")]
        [TestCase(@"{""schema"":1,""id"":""p"",""title"":""T"",""validationStatus"":""draft"",""instruments"":[],""steps"":[{""id"":""s"",""title"":""t"",""goal"":""g"",""completeOn"":""manual""}],""metrics"":[],""extra"":1}", "unknown key")]
        [TestCase(@"{""schema"":1,""id"":""p"",""title"":""T"",""validationStatus"":""draft"",""instruments"":[],""steps"":[{""id"":""s"",""title"":""t"",""goal"":""g"",""completeOn"":""manual""}],""metrics"":[{""id"":""m"",""name"":""n"",""unit"":""mm"",""definition"":""d"",""compute"":{""kind"":""stepDuration"",""step"":""s""}}]}", "unit")]
        [TestCase(@"{""schema"":1,""id"":""p"",""title"":""T"",""validationStatus"":""draft"",""instruments"":[],""steps"":[{""id"":""s"",""title"":""t"",""goal"":""g"",""completeOn"":{""event"":""step_completed""}}],""metrics"":[]}", "reserved")]
        public void RejectsInvalidFilesWithAClearMessage(string json, string mentions)
        {
            var e = Assert.Throws<InvalidDataException>(() => ProcedureDefinition.Parse(json));
            Assert.IsTrue(e.Message.Contains(mentions), e.Message);
            StringAssert.StartsWith("procedure.json", e.Message);
        }

        [Test]
        public void FirstTickStartsTheFirstStep()
        {
            _engine.Tick(0.1);
            Assert.AreEqual("step_started", _events[0].name);
            Assert.AreEqual("\"s1\"", Obj(_events[0].data)["step"]);
            Assert.AreEqual("s1", _engine.CurrentStep.Id);
        }

        [Test]
        public void CompletionEventAdvancesAndManualConfirmFinishes()
        {
            _engine.Tick(2.0);
            Assert.IsFalse(_engine.Confirm(), "s1 is event-driven, manual confirm must be refused");
            Assert.IsTrue(_engine.Report("zone_a_entered", "{\"instrument\":\"tool-1\"}"));
            Assert.AreEqual("s2", _engine.CurrentStep.Id);
            var names = _events.ConvertAll(e => e.name);
            Assert.AreEqual(new[] { "step_started", "zone_a_entered", "step_completed", "step_started" }, names);
            Assert.AreEqual("{\"instrument\":\"tool-1\"}", _events[1].data); // pass-through untouched
            Assert.AreEqual("2000", Obj(_events[2].data)["durationMs"]);
            Assert.IsTrue(_engine.Confirm());
            Assert.IsTrue(_engine.IsComplete);
            Assert.IsNull(_engine.CurrentStep);
        }

        [Test]
        public void WrongInstrumentIsRecordedButDoesNotCompleteTheStep()
        {
            _engine.Tick(0.5);
            Assert.IsTrue(_engine.Report("zone_a_entered", "{\"instrument\":\"tool-9\"}"));
            Assert.AreEqual("s1", _engine.CurrentStep.Id);
            Assert.AreEqual("zone_a_entered", _events[_events.Count - 1].name);
        }

        [Test]
        public void ErrorEventsAreRecordedWithoutAdvancing()
        {
            _engine.Tick(0.5);
            _engine.Report("zone_b_entered", null);
            _engine.Report("zone_b_entered", "{}");
            Assert.AreEqual("s1", _engine.CurrentStep.Id);
            var errs = _events.FindAll(e => e.name == "error_event");
            Assert.AreEqual(2, errs.Count);
            Assert.AreEqual("\"err-x\"", Obj(errs[0].data)["error"]);
            Assert.AreEqual("\"s1\"", Obj(errs[0].data)["step"]);
        }

        [TestCase("step_completed")]
        [TestCase("error_event")]
        [TestCase("Bad Name")]
        public void RejectsReservedOrMalformedReportedEvents(string name)
        {
            Assert.IsFalse(_engine.Report(name, "{}"));
            Assert.IsFalse(_events.Exists(e => e.name == name));
        }

        [Test]
        public void RejectsNonObjectData() => Assert.IsFalse(_engine.Report("zone_a_entered", "[1]"));

        [Test]
        public void SummaryHasMetricsWithUnitsAndNoScore()
        {
            _engine.Tick(1.5);
            _engine.Report("zone_b_entered", "{}");
            _engine.Report("zone_b_exited", "{\"maxDepthMm\":0.8}");
            _engine.Report("zone_b_exited", "{\"maxDepthMm\":1.25}");
            _engine.Report("zone_b_exited", "{\"maxDepthMm\":\"9\"}"); // strings are not numbers
            _engine.Report("zone_a_entered", "{}");
            string json = _engine.BuildSummary();
            Assert.IsFalse(json.ToLowerInvariant().Contains("score"));
            var s = Obj(json);
            Assert.AreEqual("false", s["completed"]);
            Assert.AreEqual("1", s["stepsCompleted"]);
            var metrics = JsonRaw.ParseArray(s["metrics"]);
            var count = Obj(metrics[0]); var max = Obj(metrics[1]); var time = Obj(metrics[2]); var free = Obj(metrics[3]);
            Assert.AreEqual("1", count["value"]);
            Assert.AreEqual("\"count\"", count["unit"]);
            Assert.AreEqual("1.25", max["value"]);
            Assert.AreEqual("\"mm\"", max["unit"]);
            Assert.AreEqual("1.5", time["value"]);
            Assert.AreEqual("null", free["value"]);
            var steps = JsonRaw.ParseArray(s["steps"]);
            Assert.AreEqual("1500", Obj(steps[0])["durationMs"]);
            Assert.AreEqual("true", Obj(steps[0])["completed"]);
            Assert.AreEqual("1", Obj(JsonRaw.ParseArray(s["errors"])[0])["count"]);
        }

        [Test]
        public void CheckpointRoundTripRestoresProgressAndMetrics()
        {
            _engine.Tick(1.0);
            _engine.Report("zone_b_entered", "{}");
            _engine.Report("zone_b_exited", "{\"maxDepthMm\":2}");
            _engine.Report("zone_a_entered", "{}");
            _engine.Tick(0.25);
            string cp = _engine.Capture();
            Assert.IsNotNull(JsonRaw.ParseObject(cp));

            var restored = new StepEngine(ProcedureDefinition.Parse(Valid));
            var after = new List<string>();
            restored.EventEmitted += (n, d) => after.Add(n);
            Assert.IsTrue(restored.Restore(cp));
            restored.Tick(0.25);
            Assert.AreEqual(0, after.Count, "restoring must not re-emit step_started");
            Assert.AreEqual("s2", restored.CurrentStep.Id);
            Assert.AreEqual(_engine.BuildSummary().Replace("250", "500"), restored.BuildSummary());
        }

        [TestCase("{broken")]
        [TestCase("{\"v\":1,\"clockMs\":0,\"step\":9,\"stepStartMs\":0,\"durationsMs\":[null,null],\"counts\":{},\"errors\":{},\"max\":{}}")]
        [TestCase("{\"v\":1,\"clockMs\":0,\"step\":0,\"stepStartMs\":0,\"durationsMs\":[null],\"counts\":{},\"errors\":{},\"max\":{}}")]
        public void RestoreRejectsBadCheckpoints(string cp)
        {
            Assert.IsFalse(_engine.Restore(cp));
            _engine.Tick(0.1);
            Assert.AreEqual("s1", _engine.CurrentStep.Id);
        }
    }
}
