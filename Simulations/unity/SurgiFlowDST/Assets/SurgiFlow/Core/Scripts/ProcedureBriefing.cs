// ProcedureBriefing.cs
// Plain data that any procedure module (root canal, knee arthroscopy, ...) fills in so the shared screens can
// explain the case before it starts and report its consequences for the patient afterwards.
//
// CLINICIAN-REVIEW: all text written into these classes by a module is a teaching summary, not clinical guidance.
using System.Collections.Generic;

namespace SurgiFlow.Core
{
    public sealed class BriefingStep
    {
        public string Name, What, WhyItMatters;
        public BriefingStep(string name, string what, string why) { Name = name; What = what; WhyItMatters = why; }
    }

    public sealed class ProcedureBriefing
    {
        public string Title, Subtitle;
        public string Situation;     // the virtual patient and why the procedure is needed
        public string Mission;       // the end goal, in one short paragraph
        public string Scoring;       // how performance is judged
        public string Disclaimer;
        public readonly List<BriefingStep> Steps = new List<BriefingStep>();
        public readonly List<string> SuccessCriteria = new List<string>();
        public readonly List<string> Sources = new List<string>();
    }

    public enum OutcomeTier { Favourable, Guarded, Poor, Failed }

    public sealed class OutcomeMetric
    {
        public string Label, Value; public int Level;       // 0 good, 1 warning, 2 bad
        public OutcomeMetric(string label, string value, int level = 0) { Label = label; Value = value; Level = level; }
    }

    /// <summary>What the simulated procedure means for the virtual patient.</summary>
    public sealed class OutcomeReport
    {
        public OutcomeTier Tier;
        public string Headline;          // one line
        public string PatientImpact;     // paragraph: consequence for the patient
        public string Disclaimer;
        public readonly List<OutcomeMetric> Metrics = new List<OutcomeMetric>();
        public readonly List<string> Findings = new List<string>();      // what went wrong / right, with the patient consequence
        public readonly List<string> Learning = new List<string>();      // what to do differently
    }
}
