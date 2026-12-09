// InstrumentRig.cs
// Real 3D instrument meshes (bur, K-file, gutta-percha cone) that follow the canal centreline, replacing flat lines.
// Each instrument is a TubeMesh: a swept circle along a polyline with per-point radius and colour, rebuilt in place
// every frame without allocations (~1k vertices).
//
// Dimensions: K-file tip diameter = ISO size / 100 mm with a 0.02 mm/mm taper over a 16 mm fluted part (ISO 3630-1
// convention). Instruments are drawn no thinner than MinVisualRadiusMm so a #10 file stays visible at monitor
// distance; this is a deliberate VISUAL exaggeration and is labelled as such in the HUD.
// CLINICIAN-REVIEW: ISO taper/flute-length convention and handle colour code should be confirmed against ISO 3630-1.
using UnityEngine;

namespace SurgiFlow.Endo
{
    /// <summary>ISO 3630-1 hand-instrument colour code (sizes 10-40 used by this module).</summary>
    public static class IsoColors
    {
        static readonly Color[] Table =       // CLINICIAN-REVIEW: confirm
        {
            new Color(0.55f, 0.30f, 0.75f),   // 10 purple
            new Color(0.95f, 0.95f, 0.95f),   // 15 white
            new Color(1.00f, 0.88f, 0.20f),   // 20 yellow
            new Color(0.90f, 0.20f, 0.20f),   // 25 red
            new Color(0.20f, 0.40f, 0.95f),   // 30 blue
            new Color(0.20f, 0.70f, 0.30f),   // 35 green
            new Color(0.12f, 0.12f, 0.12f),   // 40 black
        };
        public static Color For(int iso) => Table[Mathf.Clamp(iso / 5 - 2, 0, Table.Length - 1)];
    }

    /// <summary>A tube swept along a polyline (local space), with fixed capacity so it can be rebuilt every frame.</summary>
    public sealed class TubeMesh
    {
        public readonly GameObject Go;
        readonly Mesh _mesh;
        readonly int _sides, _max;
        readonly Vector3[] _v, _n;
        readonly Vector2[] _uv;
        readonly Color[] _c;

        public TubeMesh(string name, Transform parent, Material mat, int maxPoints, int sides)
        {
            _sides = sides; _max = maxPoints;
            int ring = sides + 1, count = maxPoints * ring;
            _v = new Vector3[count]; _n = new Vector3[count]; _uv = new Vector2[count]; _c = new Color[count];

            Go = new GameObject(name);
            Go.transform.SetParent(parent, false);
            var mf = Go.AddComponent<MeshFilter>();
            var mr = Go.AddComponent<MeshRenderer>();
            mr.sharedMaterial = mat;
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            mr.receiveShadows = false;

            _mesh = new Mesh { name = name };
            _mesh.MarkDynamic();
            var idx = new int[(maxPoints - 1) * sides * 6];
            int t = 0;
            for (int r = 0; r < maxPoints - 1; r++)
                for (int k = 0; k < sides; k++)
                {
                    int a = r * ring + k, b = a + 1, c = a + ring, d = c + 1;
                    idx[t++] = a; idx[t++] = c; idx[t++] = b; idx[t++] = b; idx[t++] = c; idx[t++] = d;
                }
            _mesh.SetVertices(_v);
            _mesh.SetTriangles(idx, 0);
            mf.sharedMesh = _mesh;
        }

        public void SetActive(bool on) { if (Go.activeSelf != on) Go.SetActive(on); }

        /// <summary>Points run from the handle end to the tip. Radii in mm. Colour alpha: 1 metal, 0 non-metal.</summary>
        public void Set(Vector3[] pts, float[] radiusMm, Color[] col, int count)
        {
            count = Mathf.Clamp(count, 2, _max);
            int ring = _sides + 1;

            float total = 0f;
            for (int i = 1; i < count; i++) total += Vector3.Distance(pts[i - 1], pts[i]);
            float run = 0f;

            for (int i = 0; i < _max; i++)
            {
                int p = Mathf.Min(i, count - 1);
                if (i > 0 && i < count) run += Vector3.Distance(pts[i - 1], pts[i]);
                Vector3 tan = (pts[Mathf.Min(p + 1, count - 1)] - pts[Mathf.Max(p - 1, 0)]).normalized;
                Vector3 side = Vector3.Cross(tan, Vector3.forward);
                side = side.sqrMagnitude < 1e-6f ? Vector3.right : side.normalized;
                Vector3 bin = Vector3.Cross(side, tan);
                float r = radiusMm[p] * Units.MmToUnity;
                float fromTipMm = (total - Mathf.Min(run, total)) / Units.MmToUnity;
                for (int k = 0; k <= _sides; k++)
                {
                    float a = 2f * Mathf.PI * k / _sides;
                    Vector3 dir = Mathf.Cos(a) * side + Mathf.Sin(a) * bin;
                    int idx = i * ring + k;
                    _v[idx] = pts[p] + dir * r;          // rings past 'count' collapse onto the tip (degenerate, invisible)
                    _n[idx] = dir;
                    _uv[idx] = new Vector2((float)k / _sides, fromTipMm);
                    _c[idx] = col[p];
                }
            }
            _mesh.SetVertices(_v); _mesh.SetNormals(_n); _mesh.SetUVs(0, _uv); _mesh.SetColors(_c);
            _mesh.RecalculateBounds();
        }
    }

    public sealed class InstrumentRig : MonoBehaviour
    {
        public const float MinVisualRadiusMm = 0.15f;      // visual exaggeration floor (see header)
        const float HandleTop = -9f, HandleBottom = -5.5f, HandleRadius = 1.6f, Taper = 0.01f, FlutedMm = 16f;
        const int MaxPts = 64, Sides = 18;

        static readonly Color Steel = new Color(0.78f, 0.80f, 0.84f, 1f);
        static readonly Color BurShank = new Color(0.62f, 0.64f, 0.68f, 1f);
        static readonly Color BurHead = new Color(0.82f, 0.80f, 0.70f, 1f);      // carbide/diamond head, slightly warm
        static readonly Color GuttaCol = new Color(0.98f, 0.54f, 0.32f, 0f);

        TubeMesh _bur, _file, _gutta;
        readonly Vector3[] _p = new Vector3[MaxPts];
        readonly float[] _r = new float[MaxPts];
        readonly Color[] _c = new Color[MaxPts];
        int _n;

        public void Build(Transform parent)
        {
            _bur = new TubeMesh("Bur", parent, MakeMaterial(0f), MaxPts, Sides);
            _file = new TubeMesh("KFile", parent, MakeMaterial(1f), MaxPts, Sides);
            _gutta = new TubeMesh("GuttaPercha", parent, MakeMaterial(2f), MaxPts, Sides);
        }

        static Material MakeMaterial(float kind)
        {
            var sh = Shader.Find("SurgiFlow/InstrumentMetal");
            if (sh == null) sh = Shader.Find("Universal Render Pipeline/Unlit");
            var m = new Material(sh) { name = "Instrument" + kind };
            if (m.HasProperty("_Kind")) m.SetFloat("_Kind", kind);
            return m;
        }

        void Add(float xMm, float depthMm, float radiusMm, Color c)
        {
            if (_n >= MaxPts) return;
            _p[_n] = Units.ToothToLocal(xMm, depthMm, 0f); _r[_n] = radiusMm; _c[_n] = c; _n++;
        }

        public void Refresh(EndoTwin t)
        {
            _bur.SetActive(false); _file.SetActive(false); _gutta.SetActive(false);
            if (t.Stage == Stage.Complete) return;
            _n = 0;
            var p = t.P;

            if (t.Instrument == InstrumentKind.Bur)
            {
                float d = t.Depth, rb = EndoTwin.BurRadiusMm;
                Add(0f, HandleTop, rb, BurShank);
                Add(0f, d - 4.5f, rb, BurShank);
                Add(0f, d - 4.0f, rb, BurHead);
                Add(0f, d - 0.9f, rb, BurHead);
                Add(0f, d - 0.55f, rb * 0.9f, BurHead);
                Add(0f, d - 0.25f, rb * 0.62f, BurHead);
                Add(0f, d, 0.1f, BurHead);
                _bur.Set(_p, _r, _c, _n); _bur.SetActive(true);
                return;
            }

            bool file = t.Instrument == InstrumentKind.KFile;
            float tip = file ? t.Depth : p.TargetWl - t.FillLevel * (p.TargetWl - p.ChamberFloor) - 0.5f;
            if (file)
            {
                Color handle = IsoColors.For(t.FileSize); handle.a = 0f;
                Add(0f, HandleTop, HandleRadius, handle);
                Add(0f, HandleBottom, HandleRadius, handle);
                Add(0f, HandleBottom + 0.1f, FileRadius(t, tip, HandleBottom), Steel);
            }
            else Add(0f, HandleTop, 0.32f, GuttaCol);

            for (float d = 0f; d < tip - 0.05f; d += 1f)
                Add(p.CenterlineX(d), d, file ? FileRadius(t, tip, d) : GuttaRadius(tip, d), file ? Steel : GuttaCol);
            Add(p.CenterlineX(Mathf.Max(0f, tip)), tip, file ? Mathf.Max(t.FileTipRadius, 0.06f) : 0.16f, file ? Steel : GuttaCol);

            var tube = file ? _file : _gutta;
            tube.Set(_p, _r, _c, _n); tube.SetActive(true);
        }

        static float FileRadius(EndoTwin t, float tip, float d)
        {
            float s = Mathf.Clamp(tip - d, 0f, FlutedMm);
            return Mathf.Max(t.FileTipRadius + Taper * s, MinVisualRadiusMm);
        }

        static float GuttaRadius(float tip, float d) => Mathf.Lerp(0.18f, 0.32f, Mathf.Clamp01((tip - d) / 16f));
    }
}
