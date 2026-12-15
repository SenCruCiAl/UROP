// EndoBriefing.cs
// Explains the root-canal case before it starts (briefing), tracks progress toward the end goal, and translates the
// twin's final state into consequences for the virtual patient (debrief). Pure C#, unit-tested.
//
// CLINICIAN-REVIEW: every sentence below is a qualitative teaching summary of standard endodontic rationale written
// for this prototype. No outcome statistics are given on purpose. All of it must be checked against a primary
// source (e.g. AAE Guide to Clinical Endodontics, ESE quality guidelines) before academic use. See Project Info/review-queue.md.
using System.Text;
using SurgiFlow.Core;
using UnityEngine;

namespace SurgiFlow.Endo
{
    public static class EndoBriefing
    {
        public static ProcedureBriefing Create(PatientTooth p)
        {
            var b = new ProcedureBriefing
            {
                Title = "Root canal treatment - " + p.Spec.Tooth,
                Subtitle = $"Non-surgical endodontic treatment of a single canal  |  virtual patient #{p.Seed}  |  digital surgical twin",
                Situation =
                    "The pulp (the soft tissue with nerves and blood vessels inside the tooth) of this tooth is irreversibly " +
                    "inflamed or infected. It cannot heal by itself. If the diseased tissue and bacteria stay in the canal, " +
                    "infection can spread through the root tip into the surrounding bone, causing pain, swelling and an abscess. " +
                    "The usual alternative to root canal treatment is to extract the tooth.",
                Mission =
                    "Save the tooth. Remove the diseased pulp, clean and shape the canal along its full working length, and " +
                    "seal it completely so bacteria cannot re-infect it - without damaging the tooth or the tissues around it. " +
                    "The case is finished when the canal is obturated (filled) to the working length.",
                Scoring =
                    "You start at 100. Points are deducted for working-length error, skipped irrigation, pushing instruments " +
                    "past the apex, filling a dirty canal and low canal cleanliness. Perforating the chamber floor or " +
                    "separating (breaking) a file stops the case. Every action is logged with a time stamp for later review.",
                Disclaimer =
                    "Research prototype for education. Geometry from published population data; thresholds, scoring and " +
                    "outcome text are unvalidated teaching values - not clinical guidance.",
            };

            b.Steps.Add(new BriefingStep("Access opening",
                "Drill with the bur through enamel and dentin until the pulp chamber is open (the roof removed). Stop before the chamber floor.",
                "Straight access lets instruments reach the canal without bending. Drilling through the floor makes an artificial " +
                "hole (perforation) into the tissues supporting the tooth, which can compromise the tooth's future."));
            b.Steps.Add(new BriefingStep("Working length",
                "Advance a small #10 K-file into the canal while watching the electronic apex locator and the radiograph. Record the length (W) just short of the apex.",
                "Every later instrument and the final filling are measured from this length. Too short leaves infected tissue " +
                "behind; too long pushes instruments and material into the tissue around the root tip, causing pain and inflammation."));
            b.Steps.Add(new BriefingStep("Cleaning & shaping",
                "Take files of increasing ISO size to the working length, irrigating between every file. Use short, controlled strokes, especially where the canal curves.",
                "Shaping creates room for the irrigant and the filling; the irrigant dissolves tissue and kills bacteria. Files " +
                "fatigue and can break inside the canal, and debris packed apically blocks cleaning."));
            b.Steps.Add(new BriefingStep("Obturation",
                "Fill the cleaned canal with gutta-percha, condensing it along the whole length up to the working length.",
                "A dense, complete filling seals the canal so that remaining bacteria are entombed and new ones cannot enter. " +
                "The tooth then still needs a sealed permanent restoration on top."));

            b.SuccessCriteria.Add("Pulp chamber opened without perforating the floor");
            b.SuccessCriteria.Add("Working length within 0.5 mm of the apical target (simulation tolerance)");
            b.SuccessCriteria.Add("Every file taken to working length, with irrigation between files and no file separation");
            b.SuccessCriteria.Add("Canal at least 85% clean, then completely obturated to working length");

            b.Sources.Add("Canal lengths/curvature: " + p.Spec.Source);
            b.Sources.Add("Working length 0.5-1.0 mm short of the radiographic apex (AAE range, see review queue)");
            return b;
        }
    }

    public static class EndoOutcome
    {
        /// <summary>Overall progress toward the end goal (0..1). Stage weights are presentation choices.</summary>
        public static float Progress(EndoTwin t)
        {
            var p = t.P;
            switch (t.Stage)
            {
                case Stage.Access: return 0.20f * Mathf.Clamp01(t.AccessDepth / Mathf.Max(0.01f, p.ChamberRoof));
                case Stage.WorkingLength: return 0.20f + 0.15f * (t.RecordedWl.HasValue ? 1f : Mathf.Clamp01(t.Depth / Mathf.Max(0.01f, t.Wl)));
                case Stage.Shaping:
                {
                    int total = t.FilesDone.Count + t.FileQueue.Count + 1;
                    float current = Mathf.Clamp01(t.MaxDepthThisFile / Mathf.Max(0.01f, t.Wl));
                    return 0.35f + 0.40f * (t.FilesDone.Count + current) / total;
                }
                case Stage.Obturation: return 0.75f + 0.25f * t.FillLevel;
                case Stage.Complete: return 1f;
                default: return -1f;          // failed: caller keeps its last value
            }
        }

        public static OutcomeReport Evaluate(EndoTwin t)
        {
            var o = new OutcomeReport
            {
                Disclaimer = "Simulated prognosis from game rules - not a clinical prediction. Wording pending clinician review."
            };
            int score = t.Score();
            float clean = t.Cleanliness();

            o.Metrics.Add(t.Stage == Stage.Failed
                ? new OutcomeMetric("Score", "case stopped", 2)
                : new OutcomeMetric("Score", $"{score} / 100", score >= 85 ? 0 : score >= 60 ? 1 : 2));
            o.Metrics.Add(new OutcomeMetric("Canal cleanliness", $"{clean * 100f:F0} %", clean >= 0.85f ? 0 : clean >= 0.6f ? 1 : 2));
            if (t.RecordedWl.HasValue)
            {
                float e = Mathf.Abs(t.WlError);
                o.Metrics.Add(new OutcomeMetric("Working-length error", $"{t.WlError:+0.00;-0.00} mm", e <= 0.5f ? 0 : e <= 1f ? 1 : 2));
            }
            else o.Metrics.Add(new OutcomeMetric("Working-length error", "not recorded", 2));
            o.Metrics.Add(new OutcomeMetric("Peak file load", $"{t.PeakStress:F0} %", t.PeakStress < 70f ? 0 : t.PeakStress < 100f ? 1 : 2));
            o.Metrics.Add(new OutcomeMetric("Files used", t.FilesDone.Count > 0 ? "#" + string.Join(" #", t.FilesDone) : "none", 0));
            o.Metrics.Add(new OutcomeMetric("Time / errors", $"{t.Time:F0} s / {t.Errors}", t.Errors == 0 ? 0 : t.Errors < 3 ? 1 : 2));

            if (t.Stage == Stage.Failed)
            {
                o.Tier = OutcomeTier.Failed;
                string r = t.FailReason ?? "";
                if (r.Contains("perforated"))
                {
                    o.Headline = "Pulp-chamber floor perforated";
                    o.PatientImpact =
                        "The bur cut through the floor of the pulp chamber, creating an artificial opening between the inside of the " +
                        "tooth and the tissues that hold it in the jaw. This allows bacteria to reach the supporting tissues and can lead " +
                        "to inflammation and bone loss there. The defect would need to be repaired, and the long-term outlook for the tooth is worse; " +
                        "in some cases it ends in extraction.";
                }
                else if (r.Contains("separated"))
                {
                    o.Headline = "Instrument separated in the canal";
                    o.PatientImpact =
                        "The file fractured inside the canal. The fragment blocks later instruments and irrigant from reaching the canal beyond it, " +
                        "so that part may stay uncleaned. The clinician would try to bypass or remove it, or seal up to it and monitor; how much " +
                        "this matters depends mainly on whether the canal beyond the fragment is infected. The patient must be informed.";
                }
                else
                {
                    o.Headline = "Case stopped";
                    o.PatientImpact = "The procedure could not be completed safely. The canal remains open and unsealed, so the infection is not resolved.";
                }
            }
            else if (t.Stage == Stage.Complete)
            {
                bool clean85 = clean >= 0.85f;
                if (score >= 85 && clean85)
                {
                    o.Tier = OutcomeTier.Favourable;
                    o.Headline = "Canal cleaned, shaped and sealed to length";
                    o.PatientImpact =
                        "The diseased pulp was removed, the canal was disinfected along its full length and sealed at the correct length. " +
                        "This is the result that gives the tooth the best chance to heal and stay in function instead of being extracted. " +
                        "To protect it, the patient still needs a well-sealed permanent restoration over the access cavity.";
                }
                else if (score >= 60)
                {
                    o.Tier = OutcomeTier.Guarded;
                    o.Headline = "Canal sealed, with weaknesses";
                    o.PatientImpact =
                        "The canal was filled, but the findings below leave a risk that bacteria survive in the canal or along voids in the filling. " +
                        "The patient may have persistent symptoms or a lesion at the root tip and may need follow-up radiographs or retreatment.";
                }
                else
                {
                    o.Tier = OutcomeTier.Poor;
                    o.Headline = "Canal sealed, but quality is poor";
                    o.PatientImpact =
                        "Several errors reduce the quality of cleaning and sealing. The risk that infection persists is high, so the tooth is " +
                        "likely to need retreatment, and the patient may continue to have pain.";
                }
            }
            else
            {
                o.Tier = OutcomeTier.Poor;
                o.Headline = "Case not finished";
                o.PatientImpact = "The canal has not been sealed yet.";
            }

            foreach (var pen in t.Penalties) o.Findings.Add(Finding(pen.reason, t));
            if (t.Stage == Stage.Complete && clean < 0.85f)
                o.Findings.Add($"Only {clean * 100f:F0}% of the canal wall was cleaned (simulation target 85%). Uncleaned areas can still contain bacteria.");

            AddLearning(o, t);
            return o;
        }

        static string Finding(string reason, EndoTwin t)
        {
            if (reason.StartsWith("WL error"))
                return $"Working length was {Mathf.Abs(t.WlError):F2} mm {(t.WlError < 0 ? "short" : "long")}. " +
                       (t.WlError < 0 ? "The apical part of the canal was left uncleaned and unfilled." : "Instruments and filling reached the tissue around the root tip.");
            if (reason.StartsWith("No irrigation"))
                return "Irrigation was skipped between files: debris and bacteria stay in the canal and can be packed toward the apex.";
            if (reason.Contains("beyond the apex"))
                return "An instrument went past the apex: this damages the tissue at the root tip and is a common cause of pain after treatment.";
            if (reason.Contains("residual debris"))
                return "The canal was filled while debris remained, which leaves voids where bacteria can survive.";
            return reason;
        }

        static void AddLearning(OutcomeReport o, EndoTwin t)
        {
            string r = t.FailReason ?? "";
            if (t.Stage == Stage.Failed && r.Contains("perforated"))
                o.Learning.Add("Watch the depth ruler and the radiograph: once the chamber is open, stop cutting - the floor is close below.");
            if (t.Stage == Stage.Failed && r.Contains("separated"))
                o.Learning.Add("Use short strokes with SHIFT (fine control), pause to let the load fall, and irrigate often - load rises faster in curves and with debris.");
            if (t.RecordedWl.HasValue && Mathf.Abs(t.WlError) > 0.5f)
                o.Learning.Add("Record working length when the apex locator reads about 0.5, at the apical constriction - not at 0.0 (the apex).");
            foreach (var pen in t.Penalties)
                if (pen.reason.StartsWith("No irrigation")) { o.Learning.Add("Irrigate (hold I) after every file before pressing N."); break; }
            if (t.Cleanliness() < 0.85f && t.Stage != Stage.Failed)
                o.Learning.Add("Take every file to the full working length and irrigate to raise cleanliness.");
            if (o.Learning.Count == 0)
                o.Learning.Add("Clean run. Next: expert prompts (TAB), simulated AR tracking error (R) or patient motion (M), or another tooth (F6).");
        }

        /// <summary>Plain-text version of the report for logs / export.</summary>
        public static string ToText(OutcomeReport o)
        {
            var sb = new StringBuilder();
            sb.AppendLine($"{o.Tier}: {o.Headline}");
            foreach (var m in o.Metrics) sb.AppendLine($"  {m.Label}: {m.Value}");
            sb.AppendLine(o.PatientImpact);
            foreach (var f in o.Findings) sb.AppendLine("  - " + f);
            return sb.ToString();
        }
    }
}
