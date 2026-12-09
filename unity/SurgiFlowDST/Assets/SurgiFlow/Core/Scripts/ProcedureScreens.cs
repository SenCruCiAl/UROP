// ProcedureScreens.cs
// Full-screen briefing (before the case) and debrief (after it) shared by every procedure module.
using UnityEngine;

namespace SurgiFlow.Core
{
    public static class ProcedureScreens
    {
        const float Pad = 36f;

        static float Section(HudKit k, float x, float y, float w, string heading, string body, Color headCol)
        {
            k.Text(new Rect(x, y, w, 26f), heading, k.Tiny, headCol, false);
            return k.Para(x, y + 26f, w, body, k.Wrap, ClinicalTheme.Text, 18f);
        }

        static float Bullets(HudKit k, float x, float y, float w, System.Collections.Generic.List<string> items, GUIStyle st, Color c)
        {
            foreach (var s in items)
            {
                k.Fill(new Rect(x + 2f, y + 9f, 6f, 6f), c);
                y = k.Para(x + 18f, y, w - 18f, s, st, ClinicalTheme.Text, 6f);
            }
            return y;
        }

        public static void DrawBriefing(HudKit k, ProcedureBriefing b, string startPrompt)
        {
            k.Fill(new Rect(0f, 0f, k.Width, HudKit.RefHeight), new Color(0.01f, 0.02f, 0.03f, 0.90f));
            float pw = Mathf.Min(1640f, k.Width - 60f), px = (k.Width - pw) * 0.5f, py = 40f, ph = 1000f;
            var r = new Rect(px, py, pw, ph);
            k.Fill(r, ClinicalTheme.PanelSolid); k.Outline(r, ClinicalTheme.Edge, 2f);
            k.Fill(new Rect(px, py, pw, 4f), ClinicalTheme.Accent);

            k.Text(new Rect(px + Pad, py + 20f, pw - 2f * Pad, 42f), b.Title, k.Title, ClinicalTheme.Text);
            k.Text(new Rect(px + Pad, py + 64f, pw - 2f * Pad, 26f), b.Subtitle, k.Small, ClinicalTheme.Accent);

            float inner = pw - 2f * Pad, gap = 44f, lw = inner * 0.40f, rw = inner - lw - gap;
            float lx = px + Pad, rx = lx + lw + gap, top = py + 110f;

            // ---- left column: patient, mission, success criteria, scoring
            float y = Section(k, lx, top, lw, "THE PATIENT", b.Situation, ClinicalTheme.TextDim);
            y = Section(k, lx, y, lw, "END GOAL OF THE PROCEDURE", b.Mission, ClinicalTheme.Good);
            k.Text(new Rect(lx, y, lw, 26f), "A SUCCESSFUL CASE MEANS", k.Tiny, ClinicalTheme.TextDim, false);
            y = Bullets(k, lx, y + 26f, lw, b.SuccessCriteria, k.WrapSmall, ClinicalTheme.Good) + 12f;
            if (!string.IsNullOrEmpty(b.Scoring)) Section(k, lx, y, lw, "HOW YOU ARE ASSESSED", b.Scoring, ClinicalTheme.TextDim);

            // ---- right column: the steps, each with its consequence for the patient
            k.Fill(new Rect(rx - gap * 0.5f, top, 1f, ph - 230f), ClinicalTheme.Edge);
            k.Text(new Rect(rx, top, rw, 26f), "THE PROCEDURE, STEP BY STEP", k.Tiny, ClinicalTheme.TextDim, false);
            float ry = top + 32f;
            for (int i = 0; i < b.Steps.Count; i++)
            {
                var s = b.Steps[i];
                k.Chip(new Rect(rx, ry, 34f, 34f), (i + 1).ToString(), ChipState.Active);
                k.Text(new Rect(rx + 48f, ry + 3f, rw - 48f, 30f), s.Name, k.Heading, ClinicalTheme.Text);
                ry = k.Para(rx + 48f, ry + 38f, rw - 48f, s.What, k.WrapSmall, ClinicalTheme.Text, 4f);
                ry = k.Para(rx + 48f, ry, rw - 48f, ClinicalTheme.Hex(ClinicalTheme.Warn) + "Why it matters for the patient: </color>" + s.WhyItMatters,
                            k.WrapSmall, ClinicalTheme.TextDim, 18f);
            }

            // ---- footer
            float fy = py + ph - 104f;
            k.Fill(new Rect(px + Pad, fy, pw - 2f * Pad, 1f), ClinicalTheme.Edge);
            var btn = new Rect(px + pw * 0.5f - 240f, fy + 18f, 480f, 44f);
            k.Fill(btn, ClinicalTheme.Accent);
            k.Text(btn, startPrompt, k.Key, new Color(0.02f, 0.05f, 0.08f), false);
            k.Text(new Rect(px + Pad, fy + 70f, pw - 2f * Pad, 26f), b.Disclaimer, k.Small, ClinicalTheme.Disclaimer);
        }

        static float BulletsHeight(HudKit k, float w, System.Collections.Generic.List<string> items, GUIStyle st)
        {
            float h = 0f;
            foreach (var s in items) h += k.Height(s, st, w - 18f) + 6f;
            return h;
        }

        public static void DrawDebrief(HudKit k, OutcomeReport o, string footer)
        {
            k.Fill(new Rect(0f, 0f, k.Width, HudKit.RefHeight), new Color(0.01f, 0.02f, 0.03f, 0.55f));
            float pw = Mathf.Min(1180f, k.Width - 60f), px = (k.Width - pw) * 0.5f, py = 70f;
            // size the panel to its content so as little of the 3D result as possible is covered
            float cw0 = pw - 2f * Pad, ph = 104f + ((o.Metrics.Count + 2) / 3) * 78f + 10f
                     + 26f + k.Height(o.PatientImpact, k.Wrap, cw0) + 16f
                     + (o.Findings.Count > 0 ? 26f + BulletsHeight(k, cw0, o.Findings, k.WrapSmall) + 10f : 0f)
                     + (o.Learning.Count > 0 ? 26f + BulletsHeight(k, cw0, o.Learning, k.WrapSmall) : 0f) + 96f;
            ph = Mathf.Min(ph, HudKit.RefHeight - py - 70f);
            var r = new Rect(px, py, pw, ph);
            Color tierCol = o.Tier == OutcomeTier.Favourable ? ClinicalTheme.Good : o.Tier == OutcomeTier.Guarded ? ClinicalTheme.Warn : ClinicalTheme.Danger;
            k.Fill(r, ClinicalTheme.PanelSolid); k.Outline(r, ClinicalTheme.Edge, 2f);
            k.Fill(new Rect(px, py, pw, 4f), tierCol);

            string tier = o.Tier == OutcomeTier.Failed ? "CASE STOPPED" : "SIMULATED PROGNOSIS: " + o.Tier.ToString().ToUpperInvariant();
            k.Text(new Rect(px + Pad, py + 22f, pw - 2f * Pad, 24f), tier, k.Tiny, tierCol, false);
            k.Text(new Rect(px + Pad, py + 46f, pw - 2f * Pad, 42f), o.Headline, k.Title, ClinicalTheme.Text);

            // metrics grid (3 per row)
            float mx = px + Pad, my = py + 104f, cw = (pw - 2f * Pad - 24f) / 3f;
            for (int i = 0; i < o.Metrics.Count; i++)
            {
                var m = o.Metrics[i];
                var cr = new Rect(mx + (i % 3) * (cw + 12f), my + (i / 3) * 78f, cw, 66f);
                k.Fill(cr, new Color(0f, 0f, 0f, 0.35f)); k.Fill(new Rect(cr.x, cr.y, 3f, cr.height), ClinicalTheme.ForLevel(m.Level));
                k.Text(new Rect(cr.x + 14f, cr.y + 8f, cw - 20f, 20f), m.Label.ToUpperInvariant(), k.Tiny, ClinicalTheme.TextDim, false);
                k.Text(new Rect(cr.x + 14f, cr.y + 28f, cw - 20f, 32f), m.Value, k.Heading, ClinicalTheme.Text);
            }
            float y = my + ((o.Metrics.Count + 2) / 3) * 78f + 10f;
            float w = pw - 2f * Pad;

            k.Text(new Rect(mx, y, w, 26f), "WHAT THIS MEANS FOR THE PATIENT", k.Tiny, tierCol, false);
            y = k.Para(mx, y + 26f, w, o.PatientImpact, k.Wrap, ClinicalTheme.Text, 16f);
            if (o.Findings.Count > 0)
            {
                k.Text(new Rect(mx, y, w, 26f), "FINDINGS", k.Tiny, ClinicalTheme.TextDim, false);
                y = Bullets(k, mx, y + 26f, w, o.Findings, k.WrapSmall, ClinicalTheme.Warn) + 10f;
            }
            if (o.Learning.Count > 0)
            {
                k.Text(new Rect(mx, y, w, 26f), "LEARNING POINTS", k.Tiny, ClinicalTheme.TextDim, false);
                Bullets(k, mx, y + 26f, w, o.Learning, k.WrapSmall, ClinicalTheme.Accent);
            }

            float fy = py + ph - 74f;
            k.Fill(new Rect(mx, fy, w, 1f), ClinicalTheme.Edge);
            k.Text(new Rect(mx, fy + 10f, w, 24f), o.Disclaimer, k.Small, ClinicalTheme.Disclaimer);
            k.Text(new Rect(mx, fy + 38f, w, 24f), footer, k.Small, ClinicalTheme.TextDim);
        }
    }
}
