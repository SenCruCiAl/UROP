// HudKit.cs
// Small IMGUI drawing kit shared by all SurgiFlow modules (panels, meters, key-caps, chips, lines).
// IMGUI keeps the prototype dependency-free; a module can swap it for UI Toolkit later without touching its logic,
// because modules only describe *what* to show (see ProcedureBriefing / OutcomeReport).
// Call Begin() first thing in OnGUI and End() last. Coordinates are in a virtual 1080-pixel-high space.
using UnityEngine;

namespace SurgiFlow.Core
{
    public enum ChipState { Idle, Active, Done, Bad }

    public sealed class HudKit
    {
        public const float RefHeight = 1080f;
        public float Scale { get; private set; } = 1f;
        public float Width { get; private set; } = 1920f;

        public GUIStyle Body, Small, Tiny, Heading, Title, Banner, Wrap, WrapSmall, Key;
        Texture2D _white;
        readonly GUIContent _tmp = new GUIContent();

        static GUIStyle MakeStyle(int size, FontStyle fs, TextAnchor anchor = TextAnchor.UpperLeft, bool wrap = false)
        {
            var s = new GUIStyle(GUI.skin.label)
            {
                fontSize = size, fontStyle = fs, alignment = anchor, wordWrap = wrap, richText = true,
                clipping = TextClipping.Overflow
            };
            s.normal.textColor = ClinicalTheme.Text;
            return s;
        }

        void Init()
        {
            if (Body != null) return;
            _white = Texture2D.whiteTexture;
            Body = MakeStyle(20, FontStyle.Normal);
            Small = MakeStyle(17, FontStyle.Normal);
            Tiny = MakeStyle(14, FontStyle.Bold);
            Heading = MakeStyle(22, FontStyle.Bold);
            Title = MakeStyle(32, FontStyle.Bold);
            Banner = MakeStyle(26, FontStyle.Bold, TextAnchor.MiddleCenter, true);
            Wrap = MakeStyle(19, FontStyle.Normal, TextAnchor.UpperLeft, true);
            WrapSmall = MakeStyle(17, FontStyle.Normal, TextAnchor.UpperLeft, true);
            Key = MakeStyle(17, FontStyle.Bold, TextAnchor.MiddleCenter);
        }

        public void Begin()
        {
            Init();
            Scale = Screen.height / RefHeight;
            Width = Screen.width / Scale;
            GUI.matrix = Matrix4x4.Scale(new Vector3(Scale, Scale, 1f));
        }

        public void End() => GUI.matrix = Matrix4x4.identity;

        // ------------------------------------------------------------ primitives
        public void Fill(Rect r, Color c)
        {
            var o = GUI.color; GUI.color = c; GUI.DrawTexture(r, _white); GUI.color = o;
        }

        public void Outline(Rect r, Color c, float t = 1f)
        {
            Fill(new Rect(r.x, r.y, r.width, t), c); Fill(new Rect(r.x, r.yMax - t, r.width, t), c);
            Fill(new Rect(r.x, r.y, t, r.height), c); Fill(new Rect(r.xMax - t, r.y, t, r.height), c);
        }

        public void Line(Vector2 a, Vector2 b, Color c, float w = 1.5f)
        {
            Vector2 d = b - a; float len = d.magnitude;
            if (len < 0.5f) return;
            var m = GUI.matrix; var o = GUI.color;
            GUIUtility.RotateAroundPivot(Mathf.Atan2(d.y, d.x) * Mathf.Rad2Deg, a);
            GUI.color = c; GUI.DrawTexture(new Rect(a.x, a.y - w * 0.5f, len, w), _white);
            GUI.color = o; GUI.matrix = m;
        }

        public void Text(Rect r, string s, GUIStyle st, Color c, bool shadow = true)
        {
            var old = st.normal.textColor;
            if (shadow && s.IndexOf("<color", System.StringComparison.Ordinal) < 0)
            {
                st.normal.textColor = new Color(0f, 0f, 0f, 0.7f);
                GUI.Label(new Rect(r.x + 1f, r.y + 1f, r.width, r.height), s, st);
            }
            st.normal.textColor = c;
            GUI.Label(r, s, st);
            st.normal.textColor = old;
        }

        public float Height(string s, GUIStyle st, float w) { _tmp.text = s; return st.CalcHeight(_tmp, w); }

        /// <summary>Wrapped paragraph; returns the y just below it (plus gap).</summary>
        public float Para(float x, float y, float w, string s, GUIStyle st, Color c, float gap = 8f)
        {
            float h = Height(s, st, w);
            Text(new Rect(x, y, w, h + 2f), s, st, c);
            return y + h + gap;
        }

        // ------------------------------------------------------------ widgets
        public void Panel(Rect r, string title = null)
        {
            Fill(r, ClinicalTheme.Panel); Outline(r, ClinicalTheme.Edge, 1f);
            if (title == null) return;
            Fill(new Rect(r.x, r.y, 3f, 26f), ClinicalTheme.Accent);
            Text(new Rect(r.x + 12f, r.y + 4f, r.width - 20f, 22f), title, Tiny, ClinicalTheme.TextDim, false);
        }

        public void Meter(float x, float y, float w, string label, float v01, Color c, string value = null)
        {
            Text(new Rect(x, y - 2f, 160f, 24f), label, Small, ClinicalTheme.TextDim);
            float bx = x + 160f, bw = w - 160f - (value != null ? 74f : 0f);
            Fill(new Rect(bx, y + 3f, bw, 14f), new Color(0f, 0f, 0f, 0.55f));
            Fill(new Rect(bx, y + 3f, bw * Mathf.Clamp01(v01), 14f), c);
            Outline(new Rect(bx, y + 3f, bw, 14f), ClinicalTheme.Edge);
            if (value != null) Text(new Rect(bx + bw + 8f, y - 2f, 66f, 24f), value, Small, ClinicalTheme.Text);
        }

        /// <summary>A keyboard key-cap with its action label. Returns the width consumed, so callers can lay out a row.</summary>
        public float KeyCap(float x, float y, string key, string action, bool highlight)
        {
            float kw = Mathf.Max(36f, 16f + key.Length * 12f);
            var kr = new Rect(x, y, kw, 34f);
            Fill(kr, highlight ? ClinicalTheme.Accent : ClinicalTheme.KeyCap);
            Outline(kr, highlight ? ClinicalTheme.Text : ClinicalTheme.Edge);
            Text(kr, key, Key, highlight ? new Color(0.02f, 0.05f, 0.08f) : ClinicalTheme.Text, false);
            float aw = 8f + action.Length * 9.2f;
            Text(new Rect(x + kw + 8f, y + 5f, aw, 26f), action, Small, highlight ? ClinicalTheme.Text : ClinicalTheme.TextDim);
            return kw + 8f + aw + 24f;
        }

        public void Chip(Rect r, string text, ChipState s)
        {
            Color bg = s == ChipState.Active ? ClinicalTheme.Accent : s == ChipState.Done ? new Color(0.14f, 0.36f, 0.24f)
                     : s == ChipState.Bad ? new Color(0.55f, 0.12f, 0.10f) : ClinicalTheme.KeyCap;
            Fill(r, bg); Outline(r, s == ChipState.Active ? ClinicalTheme.Text : ClinicalTheme.Edge);
            Text(r, text, Key, s == ChipState.Active ? new Color(0.02f, 0.05f, 0.08f) : ClinicalTheme.Text, false);
        }

        /// <summary>Small status box: filled = done, red = problem, outline only = still to do.</summary>
        public void CheckBox(float x, float y, int state)
        {
            var r = new Rect(x, y, 18f, 18f);
            if (state == 1) Fill(r, ClinicalTheme.Good);
            else if (state == 2) Fill(r, ClinicalTheme.Danger);
            else Fill(r, new Color(0f, 0f, 0f, 0.4f));
            Outline(r, state == 0 ? ClinicalTheme.Edge : ClinicalTheme.Text);
            if (state == 1) Fill(new Rect(x + 6f, y + 6f, 6f, 6f), new Color(0.02f, 0.07f, 0.04f));   // no glyph: default font may lack a tick
            else if (state == 2) Text(r, "!", Key, Color.white, false);
        }
    }
}
