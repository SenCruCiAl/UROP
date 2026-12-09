// RadiographView.cs
// Simulated periapical radiograph of the twin, the image an endodontist actually checks (working-length film,
// master-cone film, final obturation film). Built on the CPU from the SAME geometry as the 3D model, so what the
// X-ray shows (canal, file, gutta-percha) is always consistent with the twin state.
//
// Model: parallel projection along z. For each pixel, path lengths through enamel, dentin, the empty canal,
// gutta-percha, metal and bone are computed analytically (circular cross-sections) and combined as
// I = 1 - exp(-sum(mu * t)); bright = radiopaque, like a viewed film.
// CLINICIAN-REVIEW: the mu values are visual contrast choices, NOT calibrated X-ray attenuation coefficients;
// bone thickness is a constant placeholder. Image is illustrative only.
using UnityEngine;

namespace SurgiFlow.Endo
{
    public sealed class RadiographView
    {
        public const int W = 112, H = 300;
        public const float PxPerMm = 9f, TopMm = -1.5f;
        public const float SpanMm = H / PxPerMm, HalfWidthMm = W * 0.5f / PxPerMm;

        // visual radiodensity per mm (see header)
        const float MuEnamel = 0.22f, MuDentin = 0.12f, MuBone = 0.045f, MuGutta = 0.45f, MuMetal = 1.0f;
        const float BonePathMm = 6f, PdlMm = 0.3f, BoneBelowApex = 2.4f;

        public Texture2D Texture { get; }
        readonly Color32[] _px = new Color32[W * H];
        readonly float[] _grain = new float[W * H], _trab = new float[W * H];

        public RadiographView()
        {
            Texture = new Texture2D(W, H, TextureFormat.RGBA32, false)
            { name = "SimulatedRadiograph", filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
            var rng = new SeededRng(99);
            var raw = new float[W * H];
            for (int i = 0; i < raw.Length; i++) { raw[i] = rng.Gauss(0f, 1f); _grain[i] = rng.Gauss(0f, 1f); }
            // trabecular pattern: blurred noise, thresholded softly
            for (int y = 0; y < H; y++)
                for (int x = 0; x < W; x++)
                {
                    float s = 0f; int n = 0;
                    for (int dy = -2; dy <= 2; dy++)
                        for (int dx = -2; dx <= 2; dx++)
                        {
                            int xx = x + dx, yy = y + dy;
                            if (xx < 0 || yy < 0 || xx >= W || yy >= H) continue;
                            s += raw[yy * W + xx]; n++;
                        }
                    _trab[y * W + x] = Mathf.Clamp(s / n * 2.2f, -1f, 1f);
                }
        }

        /// <summary>Image-space y (0 = top, 1 = bottom) of a tooth-frame depth in mm.</summary>
        public static float DepthToV(float depthMm) => (depthMm - TopMm) / SpanMm;

        static float Chord(float r, float dx) => r > Mathf.Abs(dx) ? 2f * Mathf.Sqrt(r * r - dx * dx) : 0f;

        public void Render(EndoTwin tw)
        {
            var p = tw.P;
            float boneStart = p.CrownLength + 1.5f, boneEnd = p.Apex + BoneBelowApex;
            float fillFront = p.TargetWl - tw.FillLevel * (p.TargetWl - p.ChamberFloor);
            bool bur = tw.Instrument == InstrumentKind.Bur, file = tw.Instrument == InstrumentKind.KFile && !tw.IsOver;

            for (int row = 0; row < H; row++)
            {
                float d = TopMm + (row + 0.5f) / PxPerMm;
                bool inTooth = d >= 0f && d <= p.Apex + 0.5f;
                float cx = d > 0f ? p.CenterlineX(d) : 0f;
                float hw = inTooth ? p.HalfWidth(d) : 0f;
                float et = inTooth && d < p.CrownLength ? p.EnamelThickness(d) : 0f;
                float cav = inTooth ? tw.CavityRadiusAt(p.Index(d)) : 0f;
                bool inBone = d >= boneStart && d <= boneEnd;
                bool filled = tw.FillLevel > 0f && d >= fillFront && d <= p.TargetWl + 0.1f;

                float instR = 0f;
                if (bur && d <= tw.Depth) instR = EndoTwin.BurRadiusMm;
                else if (file && d <= tw.Depth) instR = tw.FileTipRadius + 0.01f * Mathf.Min(tw.Depth - d, 16f);

                int ty = H - 1 - row;                                   // texture origin is bottom-left
                for (int col = 0; col < W; col++)
                {
                    float x = (col + 0.5f) / PxPerMm - HalfWidthMm, dx = x - cx;
                    float outer = Chord(hw, dx), innerE = Chord(Mathf.Max(0f, hw - et), dx), lumen = Mathf.Min(Chord(cav, dx), innerE);
                    float tEnamel = outer - innerE, tDentin = innerE - lumen;
                    float a = MuEnamel * tEnamel + MuDentin * tDentin;
                    int idx = ty * W + col;

                    if (inBone)
                    {
                        float bone = Mathf.Max(0f, BonePathMm - outer) * (1f + 0.35f * _trab[idx]);
                        float gapToRoot = Mathf.Abs(dx) - hw;
                        if (gapToRoot > 0f && gapToRoot < PdlMm) bone *= 0.45f;   // radiolucent PDL space around the root
                        a += MuBone * bone;
                    }
                    if (filled) a += MuGutta * lumen;
                    if (instR > 0f) a += MuMetal * Chord(instR, dx);

                    float g = 1f - Mathf.Exp(-a);
                    g = Mathf.Pow(Mathf.Clamp01(g), 0.8f) + _grain[idx] * 0.018f + 0.04f;
                    byte v = (byte)(Mathf.Clamp01(g) * 255f);
                    _px[idx] = new Color32((byte)(v * 0.96f), v, (byte)Mathf.Min(255, v + 4), 255);
                }
            }
            Texture.SetPixels32(_px);
            Texture.Apply(false);
        }
    }
}
