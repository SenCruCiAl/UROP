// EditMode tests for the briefing, progress, patient-outcome report and the simulated radiograph.
using NUnit.Framework;
using SurgiFlow.Core;
using UnityEngine;

namespace SurgiFlow.Endo.Tests
{
    public class EndoOutcomeTests
    {
        static EndoTwin PerfectRun()
        {
            var t = EndoTwinTests.NewTwin();
            EndoTwinTests.DriveTo(t, t.P.ChamberRoof + 0.3f); t.NextStage();
            EndoTwinTests.DriveTo(t, t.P.TargetWl); t.RecordWl(); t.NextStage();
            int guard = 0;
            while (t.Stage == Stage.Shaping && guard++ < 20)
            {
                EndoTwinTests.FilingStrokes(t);
                t.Tick(2f, true, false, false);
                t.NextFile();
                if (t.Stage == Stage.Shaping) EndoTwinTests.DriveTo(t, 0f, 2f);
            }
            for (int i = 0; i < 20; i++) t.Tick(0.5f, false, true, false);
            t.NextStage();
            return t;
        }

        [Test] public void BriefingExplainsGoalAndAllFourSteps()
        {
            var b = EndoBriefing.Create(new PatientTooth(ToothSpec.Library[0], 1));
            Assert.AreEqual(4, b.Steps.Count);
            Assert.IsNotEmpty(b.Mission); Assert.IsNotEmpty(b.Situation); Assert.IsNotEmpty(b.Disclaimer);
            foreach (var s in b.Steps) Assert.IsNotEmpty(s.WhyItMatters, s.Name);
            Assert.GreaterOrEqual(b.SuccessCriteria.Count, 3);
        }

        [Test] public void ProgressRisesThroughTheProcedure()
        {
            var t = EndoTwinTests.NewTwin();
            float p0 = EndoOutcome.Progress(t);
            EndoTwinTests.DriveTo(t, t.P.ChamberRoof + 0.3f);
            float p1 = EndoOutcome.Progress(t);
            t.NextStage();
            EndoTwinTests.DriveTo(t, t.P.TargetWl); t.RecordWl();
            float p2 = EndoOutcome.Progress(t);
            Assert.Less(p0, p1); Assert.Less(p1, p2);
            Assert.AreEqual(1f, EndoOutcome.Progress(PerfectRun()), 1e-4f);
        }

        [Test] public void PerfectRunIsFavourable()
        {
            var t = PerfectRun();
            Assert.AreEqual(Stage.Complete, t.Stage, t.FailReason);
            var o = EndoOutcome.Evaluate(t);
            Assert.AreEqual(OutcomeTier.Favourable, o.Tier,
                $"score {t.Score()}, cleanliness {t.Cleanliness():P1}, penalties: {string.Join("; ", t.Penalties.ConvertAll(p => p.reason))}");
            Assert.IsNotEmpty(o.PatientImpact);
            Assert.GreaterOrEqual(o.Metrics.Count, 5);
        }

        [Test] public void PerforationExplainsPatientConsequence()
        {
            var t = EndoTwinTests.NewTwin();
            EndoTwinTests.DriveTo(t, t.P.ChamberFloor + 1f);
            var o = EndoOutcome.Evaluate(t);
            Assert.AreEqual(OutcomeTier.Failed, o.Tier);
            StringAssert.Contains("perforated", o.Headline);
            StringAssert.Contains("supporting tissues", o.PatientImpact);
            Assert.IsNotEmpty(o.Learning);
            Assert.Less(EndoOutcome.Progress(t), 0f);          // failed: HUD keeps its last value
        }

        [Test] public void SkippedIrrigationAppearsAsFinding()
        {
            var t = EndoTwinTests.NewTwin(); EndoTwinTests.DriveTo(t, t.P.ChamberRoof + 0.3f); t.NextStage();
            EndoTwinTests.DriveTo(t, t.P.TargetWl); t.RecordWl(); t.NextStage();
            EndoTwinTests.DriveTo(t, t.Wl, 0.25f, true); t.Tick(2f, true, false, false); t.NextFile();
            EndoTwinTests.DriveTo(t, t.Wl, 0.25f, false); t.NextFile();
            var o = EndoOutcome.Evaluate(t);
            Assert.IsTrue(o.Findings.Exists(f => f.Contains("Irrigation was skipped")));
        }

        [Test] public void CavityNeverExceedsToothWidth()
        {
            var t = PerfectRun();
            for (int i = 0; i < t.P.Count; i++)
                Assert.LessOrEqual(t.CavityRadiusAt(i), Mathf.Max(0f, t.P.HalfWidth(t.P.Depths[i])));
        }

        [Test] public void RadiographShowsToothDenserThanSurroundings()
        {
            var t = EndoTwinTests.NewTwin();
            var x = new RadiographView();
            x.Render(t);
            var px = x.Texture.GetPixels32();
            int Row(float depthMm) => RadiographView.H - 1 - Mathf.RoundToInt((depthMm - RadiographView.TopMm) * RadiographView.PxPerMm);
            int crownRow = Row(t.P.CrownLength * 0.5f), rootRow = Row(t.P.CrownLength + 6f);
            int centre = RadiographView.W / 2, edge = 2;
            Assert.Greater(px[crownRow * RadiographView.W + centre].g, px[crownRow * RadiographView.W + edge].g + 60, "crown vs air");
            Assert.Greater(px[rootRow * RadiographView.W + centre + 10].g, px[rootRow * RadiographView.W + edge].g, "root dentin vs bone");

            // after obturation the canal turns radiopaque
            var done = PerfectRun();
            x.Render(done);
            var after = x.Texture.GetPixels32();
            int canalRow = Row(done.P.ChamberFloor + 0.5f * (done.P.TargetWl - done.P.ChamberFloor));
            int cx = Mathf.RoundToInt((done.P.CenterlineX(done.P.ChamberFloor + 0.5f * (done.P.TargetWl - done.P.ChamberFloor)) + RadiographView.HalfWidthMm) * RadiographView.PxPerMm);
            Assert.Greater(after[canalRow * RadiographView.W + cx].g, px[canalRow * RadiographView.W + cx].g, "gutta-percha is radiopaque");
        }
    }
}
