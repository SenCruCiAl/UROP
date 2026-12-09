// EndoHud.cs
// Operatory-style HUD for the root-canal module, drawn with the shared SurgiFlow HudKit.
// Layout (virtual 1920x1080):
//   top bar        : case, 5-step procedure stepper, time, score
//   left column    : END GOAL panel (progress + live checklist), AR guidance status, case data
//   right column   : simulated periapical radiograph + electronic apex locator, instrument panel, event log
//   on the model   : depth ruler (mm), instrument-tip and working-length markers, anatomy labels (L)
//   bottom         : guidance prompt + context-sensitive key-caps (only the keys that matter in this step)
// Reads keyboard state only to highlight key-caps; all actions are handled in EndoSession.
using System.Collections.Generic;
using SurgiFlow.Core;
using UnityEngine;
using UnityEngine.InputSystem;

namespace SurgiFlow.Endo
{
    public sealed class EndoHud
    {
        static readonly Stage[] Steps = { Stage.Access, Stage.WorkingLength, Stage.Shaping, Stage.Obturation, Stage.Complete };
        const float ColW = 400f, Margin = 16f, TopH = 64f, KeyBarH = 62f;

        readonly HudKit _k = new HudKit();
        readonly List<KeyValuePair<string, int>> _goals = new List<KeyValuePair<string, int>>();
        float _lastProgress;
        int _lastStage;

        public void Draw(EndoSession s)
        {
            if (s.Twin == null) return;
            _k.Begin();
            var t = s.Twin;
            if (t.Stage != Stage.Failed) _lastStage = StageIndex(t.Stage);

            if (s.ShowLabels) DrawAnatomyLabels(s);
            DrawRuler(s);
            DrawTopBar(s);
            DrawGoalPanel(s);
            DrawArPanel(s);
            DrawCasePanel(s);
            DrawImagingPanel(s);
            DrawInstrumentPanel(s);
            DrawEventLog(s);
            DrawPrompt(s);
            DrawKeyBar(s);
            if (s.ShowHelp) DrawHelp();

            if (s.Phase == SessionPhase.Briefing) ProcedureScreens.DrawBriefing(_k, s.Briefing, "Press  ENTER  to begin the procedure");
            else if (t.IsOver && s.ShowReport) ProcedureScreens.DrawDebrief(_k, s.Outcome, Footer(s));
            _k.End();
        }

        static int StageIndex(Stage st) => st == Stage.Failed ? -1 : (int)st;

        // ------------------------------------------------------------------ top bar
        void DrawTopBar(EndoSession s)
        {
            var k = _k; var t = s.Twin; float W = k.Width;
            k.Fill(new Rect(0f, 0f, W, TopH), new Color(0.02f, 0.035f, 0.05f, 0.95f));
            k.Fill(new Rect(0f, TopH, W, 1f), ClinicalTheme.Edge);
            k.Text(new Rect(20f, 6f, 360f, 30f), "SurgiFlow  <b>Endo DST</b>", k.Heading, ClinicalTheme.Accent);
            k.Text(new Rect(20f, 36f, 420f, 24f), $"{s.Patient.Spec.Tooth}  |  case #{s.Patient.Seed}", k.Small, ClinicalTheme.TextDim);

            float cw = 200f, gap = 10f, total = Steps.Length * cw + (Steps.Length - 1) * gap, x0 = W * 0.5f - total * 0.5f;
            int cur = StageIndex(t.Stage);
            for (int i = 0; i < Steps.Length; i++)
            {
                ChipState st;
                if (t.Stage == Stage.Failed) st = i < _lastStage ? ChipState.Done : i == _lastStage ? ChipState.Bad : ChipState.Idle;
                else st = i < cur ? ChipState.Done : i == cur ? (t.Stage == Stage.Complete ? ChipState.Done : ChipState.Active) : ChipState.Idle;
                k.Chip(new Rect(x0 + i * (cw + gap), 14f, cw, 36f), $"{i + 1}  {StageText.Name(Steps[i])}", st);
            }

            k.Text(new Rect(W - 400f, 8f, 180f, 26f), $"Time  {t.Time:F0} s", k.Small, ClinicalTheme.Text);
            k.Text(new Rect(W - 400f, 34f, 180f, 26f), t.Stage == Stage.Failed ? "Score  <b>stopped</b>" : $"Score  <b>{t.Score()}</b> / 100",
                   k.Small, t.Stage == Stage.Failed ? ClinicalTheme.Danger : ClinicalTheme.Text);
            k.Text(new Rect(W - 210f, 10f, 200f, 50f), "RESEARCH PROTOTYPE\nnot for clinical use", k.Tiny, ClinicalTheme.Disclaimer);
        }

        // ------------------------------------------------------------------ left column
        static string StepSummary(Stage st)
        {
            switch (st)
            {
                case Stage.Access: return "Open the pulp chamber with the bur, then stop.";
                case Stage.WorkingLength: return "Measure the canal with a #10 K-file and the apex locator.";
                case Stage.Shaping: return "Enlarge and disinfect the canal: sequential files + irrigation.";
                case Stage.Obturation: return "Seal the canal with gutta-percha to working length.";
                case Stage.Complete: return "Treatment finished - see the debrief.";
                default: return "Case stopped - see the debrief.";
            }
        }

        void BuildGoals(EndoTwin t)
        {
            _goals.Clear();
            var p = t.P;
            switch (t.Stage)
            {
                case Stage.Access:
                    _goals.Add(new KeyValuePair<string, int>("Drill through enamel and dentin to the chamber", t.AccessDepth >= p.ChamberRoof ? 1 : 0));
                    _goals.Add(new KeyValuePair<string, int>("Stay above the chamber floor", t.Depth > p.ChamberFloor - 0.6f ? 2 : 1));
                    _goals.Add(new KeyValuePair<string, int>("ENTER when the chamber is open", 0));
                    break;
                case Stage.WorkingLength:
                    _goals.Add(new KeyValuePair<string, int>("Insert the #10 K-file into the canal", t.InCanal ? 1 : 0));
                    _goals.Add(new KeyValuePair<string, int>("Advance until the apex locator reads ~0.5", t.RecordedWl.HasValue ? 1 : 0));
                    _goals.Add(new KeyValuePair<string, int>("Record working length (W)", t.RecordedWl.HasValue ? 1 : 0));
                    if (t.RecordedWl.HasValue)
                    {
                        float e = Mathf.Abs(t.WlError);
                        _goals.Add(new KeyValuePair<string, int>($"Length accuracy {t.WlError:+0.00;-0.00} mm", e <= 0.5f ? 1 : e <= 1f ? 0 : 2));
                    }
                    break;
                case Stage.Shaping:
                    _goals.Add(new KeyValuePair<string, int>($"Take ISO #{t.FileSize} to working length", t.MaxDepthThisFile >= t.Wl - 0.5f ? 1 : 0));
                    _goals.Add(new KeyValuePair<string, int>("Irrigate before the next file (hold I)", t.IrrigatedSinceFile ? 1 : 0));
                    _goals.Add(new KeyValuePair<string, int>("Keep file load out of the red", t.Stress > 70f ? 2 : 1));
                    _goals.Add(new KeyValuePair<string, int>("Stay at or short of working length", t.Depth > t.Wl + 0.3f ? 2 : 1));
                    _goals.Add(new KeyValuePair<string, int>($"Canal walls cleaned to 85% ({t.Cleanliness() * 100f:F0}%) - use in/out strokes", t.Cleanliness() >= 0.85f ? 1 : 0));
                    break;
                case Stage.Obturation:
                    _goals.Add(new KeyValuePair<string, int>($"Condense gutta-percha (hold O)  {t.FillLevel * 100f:F0}%", t.FillLevel >= 1f ? 1 : 0));
                    _goals.Add(new KeyValuePair<string, int>("ENTER to complete the treatment", 0));
                    break;
            }
        }

        void DrawGoalPanel(EndoSession s)
        {
            var k = _k; var t = s.Twin;
            var r = new Rect(Margin, TopH + Margin, ColW, 440f);
            k.Panel(r, "END GOAL  -  SAVE THE TOOTH");
            float x = r.x + 16f, w = r.width - 32f;
            float y = k.Para(x, r.y + 34f, w, "Clean, shape and seal the root canal to working length, without damaging the tooth.", k.WrapSmall, ClinicalTheme.Text, 10f);

            float prog = EndoOutcome.Progress(t);
            if (prog >= 0f) _lastProgress = prog;
            k.Fill(new Rect(x, y, w - 70f, 14f), new Color(0f, 0f, 0f, 0.55f));
            k.Fill(new Rect(x, y, (w - 70f) * _lastProgress, 14f), t.Stage == Stage.Failed ? ClinicalTheme.Danger : ClinicalTheme.Good);
            k.Outline(new Rect(x, y, w - 70f, 14f), ClinicalTheme.Edge);
            k.Text(new Rect(x + w - 62f, y - 6f, 62f, 24f), $"{_lastProgress * 100f:F0}%", k.Small, ClinicalTheme.Text);
            y += 30f;

            k.Text(new Rect(x, y, w, 22f), "CURRENT STEP  -  " + StageText.Name(t.Stage).ToUpperInvariant(), k.Tiny, ClinicalTheme.Accent, false);
            y = k.Para(x, y + 22f, w, StepSummary(t.Stage), k.WrapSmall, ClinicalTheme.Text, 12f);

            BuildGoals(t);
            foreach (var g in _goals)
            {
                k.CheckBox(x, y + 2f, g.Value);
                y = k.Para(x + 28f, y, w - 28f, g.Key, k.WrapSmall, g.Value == 2 ? ClinicalTheme.Danger : ClinicalTheme.Text, 6f);
            }

            if (t.Stage == Stage.Shaping || t.Stage == Stage.Obturation)
            {
                var sb = new System.Text.StringBuilder("File sequence:  ");
                foreach (int iso in EndoTwin.IsoSequence)
                {
                    if (iso > t.Maf) break;
                    bool done = t.FilesDone.Contains(iso), current = t.Stage == Stage.Shaping && iso == t.FileSize;
                    string c = done ? ClinicalTheme.Hex(ClinicalTheme.Good) : current ? ClinicalTheme.Hex(ClinicalTheme.Accent) : ClinicalTheme.Hex(ClinicalTheme.TextDim);
                    sb.Append(c).Append(current ? "[#" : "#").Append(iso).Append(current ? "]" : "").Append("</color>  ");
                }
                k.Para(x, y + 6f, w, sb.ToString(), k.WrapSmall, ClinicalTheme.Text);
            }
        }

        void DrawArPanel(EndoSession s)
        {
            var k = _k; var tr = s.Tracker;
            var r = new Rect(Margin, TopH + Margin + 450f, ColW, 150f);
            k.Panel(r, "AR GUIDANCE  (SIMULATED TRACKING)");
            float re = tr.RegistrationErrorMm; bool bad = re > Tracker.ConfidenceGateMm;
            float x = r.x + 16f, y = r.y + 36f;
            k.Text(new Rect(x, y, 368f, 24f), $"Registration error  <b>{re:F2} mm</b>", k.Small, bad ? ClinicalTheme.Danger : ClinicalTheme.Good);
            k.Text(new Rect(x, y + 26f, 368f, 24f), bad ? "Overlays UNRELIABLE - do not trust the guides" : "Overlays registered", k.Small, bad ? ClinicalTheme.Danger : ClinicalTheme.TextDim);
            k.Text(new Rect(x, y + 52f, 368f, 24f), $"Tracking {(tr.Degraded ? "degraded" : "nominal")}   |   patient motion {(tr.PatientMotion ? "on" : "off")}", k.Small, ClinicalTheme.TextDim);
            bool novice = s.Prompts.NoviceWording(s.Twin);
            k.Text(new Rect(x, y + 78f, 368f, 24f), $"Prompts: {(novice ? "guided" : "expert")}{(s.Prompts.Expert && novice ? " (auto-switched after errors)" : "")}", k.Small, ClinicalTheme.TextDim);
        }

        void DrawCasePanel(EndoSession s)
        {
            var k = _k; var p = s.Patient; var t = s.Twin;
            float y0 = TopH + Margin + 610f, h = HudKit.RefHeight - KeyBarH - Margin - y0;
            if (h < 90f) return;
            var r = new Rect(Margin, y0, ColW, h);
            k.Panel(r, "CASE DATA");
            float x = r.x + 16f, y = r.y + 34f;
            k.Text(new Rect(x, y, 368f, 24f), $"{p.Spec.Tooth}  -  {p.Spec.Canal.ToLowerInvariant()} canal", k.Small, ClinicalTheme.Text);
            k.Text(new Rect(x, y + 25f, 368f, 24f), $"Pre-op canal curvature  ~{p.CurvatureDeg:F0} deg", k.Small, ClinicalTheme.TextDim);
            k.Text(new Rect(x, y + 50f, 368f, 24f), $"Planned master apical file  ISO #{t.Maf}", k.Small, ClinicalTheme.TextDim);
            k.Para(x, y + 78f, 368f, "Anatomy sampled from published population means/SDs (see review queue).", k.WrapSmall, ClinicalTheme.TextDim);
        }

        // ------------------------------------------------------------------ right column
        void DrawImagingPanel(EndoSession s)
        {
            var k = _k; var t = s.Twin;
            var r = new Rect(k.Width - Margin - ColW, TopH + Margin, ColW, 470f);
            k.Panel(r, "PERIAPICAL RADIOGRAPH (SIM.)   |   APEX LOCATOR");

            // radiograph
            var img = new Rect(r.x + 14f, r.y + 34f, 168f, 420f);
            k.Fill(new Rect(img.x - 3f, img.y - 3f, img.width + 6f, img.height + 6f), new Color(0.75f, 0.78f, 0.8f, 0.9f));   // film mount
            GUI.DrawTexture(img, s.Radiograph.Texture, ScaleMode.StretchToFill, false);
            if (t.RecordedWl.HasValue)
            {
                float wy = img.y + RadiographView.DepthToV(t.RecordedWl.Value) * img.height;
                k.Fill(new Rect(img.x, wy - 1f, img.width, 2f), new Color(ClinicalTheme.Good.r, ClinicalTheme.Good.g, ClinicalTheme.Good.b, 0.85f));
                k.Text(new Rect(img.x + 4f, wy - 22f, 80f, 20f), "WL", k.Tiny, ClinicalTheme.Good);
            }
            k.Text(new Rect(img.x + 4f, img.yMax - 22f, 160f, 20f), "R", k.Tiny, new Color(1f, 1f, 1f, 0.7f));   // film orientation dot

            // electronic apex locator
            DrawApexLocator(new Rect(r.x + 196f, r.y + 34f, r.width - 210f, 420f), t.ApexLocator());
        }

        void DrawApexLocator(Rect r, float? reading)
        {
            var k = _k;
            k.Fill(r, new Color(0.02f, 0.03f, 0.035f, 1f)); k.Outline(r, ClinicalTheme.Edge);
            k.Text(new Rect(r.x + 10f, r.y + 8f, r.width - 20f, 20f), "EAL  (mm to apex)", k.Tiny, ClinicalTheme.TextDim, false);
            string val = reading.HasValue ? (reading.Value < 0f ? "OVER" : reading.Value.ToString("F1")) : "--";
            Color vc = !reading.HasValue ? ClinicalTheme.TextDim : reading.Value < 0f ? ClinicalTheme.Danger : reading.Value <= 0.7f ? ClinicalTheme.Warn : ClinicalTheme.Good;
            k.Text(new Rect(r.x + 10f, r.y + 28f, r.width - 20f, 44f), val, k.Title, vc);

            // bar graph: 11 segments from 3.0 mm (top) to 0.0 (APEX), plus OVER
            const int segs = 12;
            float top = r.y + 86f, bottom = r.yMax - 14f, sh = (bottom - top) / segs;
            float bx = r.x + 14f, bw = 44f;
            for (int i = 0; i < segs; i++)
            {
                bool over = i == segs - 1;
                float segVal = over ? -0.01f : 3.0f - i * 0.3f;               // value at which this segment lights
                bool lit = reading.HasValue && reading.Value <= segVal + 1e-3f;
                Color c = over ? ClinicalTheme.Danger : segVal <= 0.01f ? ClinicalTheme.Danger : segVal <= 0.65f ? ClinicalTheme.Warn : ClinicalTheme.Good;
                var sr = new Rect(bx, top + i * sh + 2f, bw, sh - 4f);
                k.Fill(sr, lit ? c : new Color(c.r * 0.18f, c.g * 0.18f, c.b * 0.18f, 1f));
                string lab = over ? "OVER" : i == segs - 2 ? "APEX" : i == 8 ? "0.5" : i == 5 ? "1.5" : i == 0 ? "3.0" : null;
                if (lab != null) k.Text(new Rect(bx + bw + 10f, sr.y - 3f, 80f, 22f), lab, k.Tiny, lit ? c : ClinicalTheme.TextDim, false);
            }
        }

        void DrawInstrumentPanel(EndoSession s)
        {
            var k = _k; var t = s.Twin;
            var r = new Rect(k.Width - Margin - ColW, TopH + Margin + 480f, ColW, 236f);
            k.Panel(r, "INSTRUMENT");
            float x = r.x + 16f, y = r.y + 34f, w = r.width - 32f;
            string name;
            if (t.Instrument == InstrumentKind.KFile)
            {
                k.Fill(new Rect(x, y + 3f, 18f, 18f), IsoColors.For(t.FileSize)); k.Outline(new Rect(x, y + 3f, 18f, 18f), ClinicalTheme.Edge);
                name = $"ISO #{t.FileSize} K-file   (0.02 taper)";
            }
            else name = t.Instrument == InstrumentKind.Bur ? "Access bur (high speed)" : "Gutta-percha + condenser";
            k.Text(new Rect(x + (t.Instrument == InstrumentKind.KFile ? 28f : 0f), y, w, 26f), name, k.Body, ClinicalTheme.Text);
            string depthLine = t.Instrument == InstrumentKind.GuttaPercha
                ? $"Filled from WL up to  <b>{t.P.TargetWl - t.FillLevel * (t.P.TargetWl - t.P.ChamberFloor):F1} mm</b>"
                : $"Tip depth  <b>{t.Depth:F2} mm</b>   from incisal reference";
            k.Text(new Rect(x, y + 28f, w, 26f), depthLine, k.Small, ClinicalTheme.Text);
            y += 64f;
            k.Meter(x, y, w, "File load (sim.)", t.Stress / 100f, Color.Lerp(ClinicalTheme.Good, ClinicalTheme.Danger, t.Stress / 100f), $"{t.Stress:F0}%"); y += 28f;
            k.Meter(x, y, w, "Canal debris", t.Debris / 100f, new Color(0.72f, 0.52f, 0.25f), $"{t.Debris:F0}%"); y += 28f;
            k.Meter(x, y, w, "Cleanliness", t.Cleanliness(), ClinicalTheme.Accent, $"{t.Cleanliness() * 100f:F0}%"); y += 28f;
            k.Meter(x, y, w, "Obturation", t.FillLevel, new Color(0.96f, 0.58f, 0.52f), $"{t.FillLevel * 100f:F0}%"); y += 30f;
            k.Text(new Rect(x, y, w, 22f), t.Irrigating ? "IRRIGATING  (NaOCl)" : $"Instruments drawn >= {InstrumentRig.MinVisualRadiusMm * 2f:F1} mm wide for visibility",
                   k.Tiny, t.Irrigating ? ClinicalTheme.Accent : ClinicalTheme.TextDim, false);
        }

        void DrawEventLog(EndoSession s)
        {
            var k = _k; var t = s.Twin;
            float y0 = TopH + Margin + 726f, h = HudKit.RefHeight - KeyBarH - Margin - y0;
            if (h < 60f) return;
            var r = new Rect(k.Width - Margin - ColW, y0, ColW, h);
            k.Panel(r, "PROCEDURE LOG");
            int rows = Mathf.FloorToInt((h - 36f) / 24f);
            for (int i = t.Events.Count - 1, n = 0; i >= 0 && n < rows; i--, n++)
            {
                var e = t.Events[i];
                Color c = e.level >= 3 ? ClinicalTheme.Danger : e.level == 2 ? new Color(1f, 0.6f, 0.3f) : e.level == 1 ? ClinicalTheme.Warn : ClinicalTheme.TextDim;
                string line = $"{e.t,4:F0}s  {e.text}";
                if (line.Length > 42) line = line.Substring(0, 40) + "...";      // full text is in the saved session log
                k.Text(new Rect(r.x + 14f, r.y + 32f + n * 24f, r.width - 24f, 24f), line, k.Small, c);
            }
        }

        // ------------------------------------------------------------------ overlays on the 3D model
        void DrawRuler(EndoSession s)
        {
            var k = _k; var p = s.Patient; var t = s.Twin; float sc = k.Scale;
            float xr = -p.CrownWidth * 0.5f - 2.4f, maxD = Mathf.Ceil(p.Apex + 2f);
            Color dim = new Color(0.75f, 0.85f, 0.92f, 0.75f);
            k.Line(s.ToothToGui(xr, 0f, sc), s.ToothToGui(xr, maxD, sc), dim, 1.5f);
            for (int mm = 0; mm <= (int)maxD; mm++)
            {
                Vector2 a = s.ToothToGui(xr, mm, sc);
                bool major = mm % 5 == 0;
                k.Line(a, a + new Vector2(major ? -14f : -7f, 0f), dim, major ? 2f : 1f);
                if (major) k.Text(new Rect(a.x - 50f, a.y - 10f, 32f, 20f), mm.ToString(), k.Tiny, dim, true);
            }
            Vector2 head = s.ToothToGui(xr, 0f, sc);
            k.Text(new Rect(head.x - 64f, head.y - 34f, 120f, 20f), "depth (mm)", k.Tiny, dim, true);

            if (!t.IsOver && t.Instrument != InstrumentKind.GuttaPercha)
            {
                Vector2 tp = s.ToothToGui(xr, t.Depth, sc);
                k.Line(tp + new Vector2(2f, 0f), tp + new Vector2(20f, 0f), ClinicalTheme.Accent, 3f);
                k.Text(new Rect(tp.x + 22f, tp.y - 11f, 90f, 22f), $"{t.Depth:F1}", k.Tiny, ClinicalTheme.Accent, true);
            }
            if (t.RecordedWl.HasValue)
            {
                Vector2 wp = s.ToothToGui(xr, t.RecordedWl.Value, sc);
                k.Line(wp + new Vector2(-18f, 0f), wp + new Vector2(18f, 0f), ClinicalTheme.Good, 2.5f);
                k.Text(new Rect(wp.x - 96f, wp.y - 11f, 44f, 22f), "WL", k.Tiny, ClinicalTheme.Good, true);
            }
        }

        void Label(EndoSession s, string text, float xMm, float dMm, float labelXMm)
        {
            var k = _k; float sc = k.Scale;
            Vector2 a = s.ToothToGui(xMm, dMm, sc), b = s.ToothToGui(labelXMm, dMm, sc);
            Color c = new Color(0.92f, 0.96f, 1f, 0.9f);
            k.Line(a, b, new Color(c.r, c.g, c.b, 0.55f), 1f);
            k.Fill(new Rect(a.x - 3f, a.y - 3f, 6f, 6f), c);
            float w = 12f + text.Length * 8.4f;
            k.Fill(new Rect(b.x, b.y - 11f, w, 22f), new Color(0.02f, 0.04f, 0.06f, 0.75f));
            k.Text(new Rect(b.x + 6f, b.y - 10f, w, 22f), text, k.Tiny, c, false);
        }

        void DrawAnatomyLabels(EndoSession s)
        {
            var p = s.Patient; float lx = 10.5f;
            float crownD = p.CrownLength, rootSpan = p.Apex - crownD, canalSpan = p.Apex - p.ChamberFloor;
            float dEn = crownD * 0.3f, dDe = crownD * 0.45f, dCh = (p.ChamberRoof + p.ChamberFloor) * 0.5f;
            float dPdl = crownD + 0.2f * rootSpan, dCa = p.ChamberFloor + 0.35f * canalSpan, dBo = crownD + 0.62f * rootSpan;
            Label(s, "Enamel", p.HalfWidth(dEn) - 0.25f, dEn, lx);
            Label(s, "Dentin", p.HalfWidth(dDe) * 0.6f, dDe, lx);
            Label(s, "Pulp chamber", 0.6f, dCh, lx);
            Label(s, "Root canal", p.CenterlineX(dCa), dCa, lx);
            Label(s, "Periodontal ligament", p.CenterlineX(dPdl) + p.HalfWidth(dPdl) + 0.15f, dPdl, lx);
            Label(s, "Alveolar bone", p.CenterlineX(dBo) + p.HalfWidth(dBo) + 2.5f, dBo, lx);
            Label(s, "Root apex", p.CenterlineX(p.Apex), p.Apex, lx);
        }

        // ------------------------------------------------------------------ bottom: prompt + keys
        void DrawPrompt(EndoSession s)
        {
            var k = _k; var pr = s.Prompts.Current;
            if (pr == null || s.Twin.IsOver) return;
            float w = Mathf.Min(1040f, k.Width - 2f * (ColW + Margin * 2f));
            var r = new Rect(k.Width * 0.5f - w * 0.5f, HudKit.RefHeight - KeyBarH - 104f, w, 88f);
            Color bg = pr.Level >= 2 ? new Color(0.45f, 0.07f, 0.06f, 0.92f) : pr.Level == 1 ? new Color(0.42f, 0.32f, 0.04f, 0.92f) : new Color(0.03f, 0.16f, 0.22f, 0.92f);
            k.Fill(r, bg); k.Fill(new Rect(r.x, r.y, 4f, r.height), ClinicalTheme.ForLevel(pr.Level == 0 ? 0 : pr.Level));
            k.Text(new Rect(r.x + 18f, r.y, r.width - 36f, r.height), s.Prompts.Text(pr, s.Twin), k.Banner, ClinicalTheme.Text);
        }

        void DrawKeyBar(EndoSession s)
        {
            var k = _k; var t = s.Twin; var kb = Keyboard.current;
            float y = HudKit.RefHeight - KeyBarH;
            k.Fill(new Rect(0f, y, k.Width, KeyBarH), new Color(0.02f, 0.035f, 0.05f, 0.95f));
            k.Fill(new Rect(0f, y, k.Width, 1f), ClinicalTheme.Edge);
            float x = 20f, ky = y + 14f;
            bool move = kb != null && (kb.upArrowKey.isPressed || kb.downArrowKey.isPressed);
            bool shift = kb != null && kb.shiftKey.isPressed;
            if (s.Phase == SessionPhase.Briefing) { x += k.KeyCap(x, ky, "ENTER", "Begin procedure", true); }
            else if (!t.IsOver)
            {
                string tool = t.Instrument == InstrumentKind.Bur ? "bur" : "file";
                switch (t.Stage)
                {
                    case Stage.Access:
                        x += k.KeyCap(x, ky, "UP / DOWN", "Move bur (or wheel)", move);
                        x += k.KeyCap(x, ky, "SHIFT", "Fine control", shift);
                        x += k.KeyCap(x, ky, "ENTER", "Chamber open: next step", t.AccessDepth >= t.P.ChamberRoof);
                        break;
                    case Stage.WorkingLength:
                        x += k.KeyCap(x, ky, "UP / DOWN", "Move " + tool, move);
                        x += k.KeyCap(x, ky, "SHIFT", "Fine control", shift);
                        x += k.KeyCap(x, ky, "W", "Record working length", t.InCanal && !t.RecordedWl.HasValue);
                        x += k.KeyCap(x, ky, "ENTER", "Next step", t.RecordedWl.HasValue);
                        break;
                    case Stage.Shaping:
                        x += k.KeyCap(x, ky, "UP / DOWN", "Move file", move);
                        x += k.KeyCap(x, ky, "SHIFT", "Fine control", shift);
                        x += k.KeyCap(x, ky, "I", "Irrigate (hold)", t.Irrigating || (!t.IrrigatedSinceFile) || t.Debris > 60f);
                        x += k.KeyCap(x, ky, "N", "Next file", t.MaxDepthThisFile >= t.Wl - 0.5f && t.IrrigatedSinceFile);
                        break;
                    case Stage.Obturation:
                        x += k.KeyCap(x, ky, "O", "Condense gutta-percha (hold)", t.FillLevel < 1f);
                        x += k.KeyCap(x, ky, "ENTER", "Complete treatment", t.FillLevel >= 1f);
                        break;
                }
            }
            else
            {
                x += k.KeyCap(x, ky, "F5", "New patient", true);
                x += k.KeyCap(x, ky, "F6", "Next tooth type", false);
                x += k.KeyCap(x, ky, "V", s.ShowReport ? "Hide report, inspect 3D" : "Show report", !s.ShowReport);
            }
            float rx = k.Width - 20f - 590f;
            if (rx > x)
            {
                rx += k.KeyCap(rx, ky, "C", "Camera", false);
                rx += k.KeyCap(rx, ky, "L", "Labels", s.ShowLabels);
                rx += k.KeyCap(rx, ky, "B", "Briefing", false);
                k.KeyCap(rx, ky, "F1", "All controls", s.ShowHelp);
            }
        }

        void DrawHelp()
        {
            var k = _k;
            var r = new Rect(k.Width * 0.5f - 470f, 120f, 940f, 710f);
            k.Fill(r, ClinicalTheme.PanelSolid); k.Outline(r, ClinicalTheme.Edge, 2f);
            k.Text(new Rect(r.x + 28f, r.y + 18f, 600f, 36f), "Controls", k.Title, ClinicalTheme.Text);
            string[,] rows =
            {
                { "UP / DOWN, wheel", "Advance / withdraw the instrument" },
                { "SHIFT (hold)", "Fine control - near the apex and in curves" },
                { "W", "Record working length (working-length step)" },
                { "ENTER", "Confirm the step / move to the next step" },
                { "N", "Next file in the ISO sequence (shaping)" },
                { "I (hold)", "Irrigate with NaOCl - clears debris" },
                { "O (hold)", "Condense gutta-percha (obturation)" },
                { "Right-mouse drag", "Orbit the camera" },
                { "C", "Camera presets: overview / crown / apex / follow tip" },
                { "L", "Anatomy labels on/off" },
                { "R / M", "Simulate AR tracking error / patient motion" },
                { "TAB", "Guided / expert prompt wording" },
                { "B", "Show the case briefing again" },
                { "V", "After the case: hide / show the report to inspect the tooth" },
                { "F5 / F6", "New patient / next tooth type" },
                { "F9", "Save the session log (CSV + JSON) now" },
            };
            for (int i = 0; i < rows.GetLength(0); i++)
            {
                float y = r.y + 74f + i * 36f;
                k.Text(new Rect(r.x + 40f, y, 260f, 30f), rows[i, 0], k.Body, ClinicalTheme.Accent);
                k.Text(new Rect(r.x + 310f, y, 600f, 30f), rows[i, 1], k.Body, ClinicalTheme.Text);
            }
            k.Text(new Rect(r.x + 28f, r.yMax - 34f, 880f, 24f), "F1 to close", k.Small, ClinicalTheme.TextDim);
        }

        static string Footer(EndoSession s)
        {
            string saved = s.SavedPath != null ? "   |   session saved: " + System.IO.Path.GetFileName(s.SavedPath) : "";
            return "F5 new patient   |   F6 next tooth type   |   B briefing" + saved;
        }
    }
}
