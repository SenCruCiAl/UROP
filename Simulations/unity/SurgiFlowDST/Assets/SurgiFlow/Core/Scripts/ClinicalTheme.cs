// ClinicalTheme.cs
// Shared colour palette for every SurgiFlow procedure module, so a future knee / heart / spine module looks
// like the same product. Dark, low-glare, high-contrast: closer to a surgical monitor than to a game HUD.
using UnityEngine;

namespace SurgiFlow.Core
{
    public static class ClinicalTheme
    {
        public static readonly Color Panel = new Color(0.035f, 0.055f, 0.075f, 0.88f);
        public static readonly Color PanelSolid = new Color(0.035f, 0.055f, 0.075f, 1f);
        public static readonly Color Edge = new Color(0.20f, 0.30f, 0.38f, 1f);
        public static readonly Color Text = new Color(0.90f, 0.94f, 0.97f, 1f);
        public static readonly Color TextDim = new Color(0.60f, 0.69f, 0.76f, 1f);
        public static readonly Color Accent = new Color(0.27f, 0.78f, 0.90f, 1f);
        public static readonly Color Good = new Color(0.36f, 0.86f, 0.55f, 1f);
        public static readonly Color Warn = new Color(1.00f, 0.77f, 0.22f, 1f);
        public static readonly Color Danger = new Color(1.00f, 0.34f, 0.29f, 1f);
        public static readonly Color KeyCap = new Color(0.13f, 0.18f, 0.23f, 1f);
        public static readonly Color Disclaimer = new Color(1.00f, 0.70f, 0.28f, 1f);

        /// <summary>Rich-text colour tag helper: <c>$"{Hex(Good)}ok</color>"</c>.</summary>
        public static string Hex(Color c) => "<color=#" + ColorUtility.ToHtmlStringRGB(c) + ">";

        public static Color ForLevel(int level) => level >= 2 ? Danger : level == 1 ? Warn : Good;
    }
}
