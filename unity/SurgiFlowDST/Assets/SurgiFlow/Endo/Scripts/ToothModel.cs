// ToothModel.cs
// Builds and updates the procedural 3D "cutaway" tooth from the twin's state. No imported assets, so it is
// light enough for an 8 GB laptop (~20k vertices in total, updated at <= 30 Hz).
//
// Scene layout (Unity units; 1 unit = 10 mm, see Units):
//   - Outer shell   : the back half (z <= 0) of the revolved tooth surface   (enamel crown / cementum root)
//   - Cut face      : the flat section plane at z = 0: enamel, dentin and the cavity (pulp / canal / bur hole)
//   - Canal wall    : the back half of the cavity tube, vertex-coloured by pulp / cleaned / debris / irrigant / gutta-percha
//   - Bone + PDL    : flat section of the periodontal ligament and alveolar bone around the root
// The viewer looks from +z, so the half-removed tooth shows its inside, like a sectioned teaching model.
//
// Rendering contract with SurgiFlow/TissueRealistic: vertex colour = albedo, UV0.x = tissue id, UV0.y = baked AO.
// Geometry comes only from PatientTooth (dataset-driven). Colours, shade gradients and AO are visual choices.
// CLINICIAN-REVIEW: shade gradients (incisal translucency, cervical darkening) are illustrative, not shade data.
using System.Collections.Generic;
using UnityEngine;

namespace SurgiFlow.Endo
{
    public sealed class ToothModel : MonoBehaviour
    {
        // Colours (sRGB, illustrative).
        static readonly Color EnamelBody = new Color(0.94f, 0.92f, 0.86f);
        static readonly Color EnamelIncisal = new Color(0.80f, 0.85f, 0.90f);
        static readonly Color EnamelCervical = new Color(0.93f, 0.86f, 0.70f);
        static readonly Color DentinOuter = new Color(0.88f, 0.76f, 0.52f);
        static readonly Color DentinInner = new Color(0.95f, 0.87f, 0.66f);
        static readonly Color Cementum = new Color(0.86f, 0.77f, 0.58f);
        static readonly Color Pdl = new Color(0.70f, 0.32f, 0.34f);
        static readonly Color BoneCancellous = new Color(0.86f, 0.76f, 0.62f);
        static readonly Color BoneCortical = new Color(0.93f, 0.88f, 0.78f);
        static readonly Color Pulp = new Color(0.66f, 0.27f, 0.29f);
        static readonly Color PulpDeep = new Color(0.50f, 0.16f, 0.19f);     // narrower apical pulp reads darker
        static readonly Color CleanWall = new Color(0.93f, 0.88f, 0.76f);
        static readonly Color ShapedWall = new Color(0.88f, 0.84f, 0.77f);
        static readonly Color DebrisCol = new Color(0.40f, 0.30f, 0.18f);
        static readonly Color Irrigant = new Color(0.62f, 0.80f, 0.95f);
        static readonly Color Gutta = new Color(0.96f, 0.50f, 0.28f);         // orange-pink, distinct from pulp red
        static readonly Color FailCol = new Color(1.0f, 0.15f, 0.1f);

        // Tissue ids understood by SurgiFlow/TissueRealistic.
        const float TEnamel = 0, TDentin = 1, TCementum = 2, TPulp = 3, TBone = 4, TPdl = 5, TGutta = 6, TDebris = 7;

        const int RingSegs = 32;                     // half-ring resolution of the canal tube / shell
        const int CutVertsPerRow = 8;
        const float BoneHalfWidth = 9.5f, PdlThickness = 0.3f, BoneBelowApex = 2.4f;

        [SerializeField] Material material;
        public Material Material { get => material; set => material = value; }

        PatientTooth _t;
        Mesh _shell, _cut, _canal, _bone;
        Vector3[] _cutV, _canalV; Color[] _cutC, _canalC; Vector2[] _cutUv, _canalUv;
        int _rows;
        float[] _hw, _et;

        public PatientTooth Tooth => _t;

        public void Build(PatientTooth tooth)
        {
            _t = tooth;
            _rows = Mathf.Min(_t.Count, _t.Index(_t.Apex + BoneBelowApex) + 1);
            _hw = new float[_rows]; _et = new float[_rows];
            for (int i = 0; i < _rows; i++) { _hw[i] = _t.HalfWidth(_t.Depths[i]); _et[i] = _t.EnamelThickness(_t.Depths[i]); }

            BuildShell(); BuildBone(); BuildCutTopology(); BuildCanalTopology();
        }

        // ------------------------------------------------------------ static meshes
        MeshFilter Child(string name, ref Mesh mesh)
        {
            var tr = transform.Find(name);
            GameObject go = tr ? tr.gameObject : new GameObject(name);
            go.transform.SetParent(transform, false);
            var mf = go.GetComponent<MeshFilter>(); if (mf == null) mf = go.AddComponent<MeshFilter>();     // (no ?? : Unity fake-null)
            var mr = go.GetComponent<MeshRenderer>(); if (mr == null) mr = go.AddComponent<MeshRenderer>();
            mr.sharedMaterial = material;
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            mr.receiveShadows = false;
            if (mf.sharedMesh != null) Destroy(mf.sharedMesh);      // F5 restarts rebuild: don't leak the old mesh
            mesh = new Mesh { name = name, indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 };
            mf.sharedMesh = mesh;
            return mf;
        }

        /// <summary>Enamel shade along the crown: translucent incisal third, body, warmer cervical third.</summary>
        Color EnamelShade(float d)
        {
            float t = d / _t.CrownLength;
            if (t < 0.18f) return Color.Lerp(EnamelIncisal, EnamelBody, t / 0.18f);
            if (t > 0.72f) return Color.Lerp(EnamelBody, EnamelCervical, (t - 0.72f) / 0.28f);
            return EnamelBody;
        }

        void BuildShell()
        {
            Child("OuterShell", ref _shell);
            int rows = _t.Index(_t.Apex + 0.5f) + 1;
            var v = new Vector3[rows * (RingSegs + 1)]; var c = new Color[v.Length]; var uv = new Vector2[v.Length];
            for (int r = 0; r < rows; r++)
            {
                float d = _t.Depths[r], cx = _t.CenterlineX(d), hw = _hw[Mathf.Min(r, _rows - 1)];
                bool crown = d < _t.CrownLength;
                Color col = crown ? EnamelShade(d) : Cementum;
                for (int k = 0; k <= RingSegs; k++)
                {
                    float th = Mathf.PI * k / RingSegs;
                    int idx = r * (RingSegs + 1) + k;
                    v[idx] = Units.ToothToLocal(cx + hw * Mathf.Cos(th), d, -hw * Mathf.Sin(th));
                    c[idx] = col;
                    uv[idx] = new Vector2(crown ? TEnamel : TCementum, crown ? 1f : 0.85f);
                }
            }
            _shell.SetVertices(v); _shell.SetColors(c); _shell.SetUVs(0, uv);
            _shell.SetTriangles(GridIndices(rows, RingSegs + 1), 0);
            _shell.RecalculateNormals();                 // smooth normals follow the crown bulge and root taper
            _shell.RecalculateBounds();
        }

        void BuildBone()
        {
            Child("BonePdl", ref _bone);
            int i0 = _t.Index(_t.CrownLength + 1.5f), rows = _rows - i0;
            var v = new Vector3[rows * 6]; var n = new Vector3[v.Length]; var c = new Color[v.Length]; var uv = new Vector2[v.Length];
            Color[] col = { BoneCortical, BoneCancellous, Pdl, Pdl, BoneCancellous, BoneCortical };
            float[] id = { TBone, TBone, TPdl, TPdl, TBone, TBone };
            float[] ao = { 0.55f, 0.9f, 0.75f, 0.75f, 0.9f, 0.55f };       // outer edge darkened so the section fades out
            float bottom = _t.Depths[_rows - 1];
            for (int r = 0; r < rows; r++)
            {
                int i = i0 + r; float d = _t.Depths[i], cx = _t.CenterlineX(d), hw = _hw[i];
                float oL = cx - hw, oR = cx + hw;
                // PDL wraps the root and closes just below the apex instead of running to the bottom of the block
                float pdl = PdlThickness * Mathf.Clamp01(1f - (d - (_t.Apex + 0.5f)) / 0.6f);
                // Organic outline: crest rounds into the socket, lower corners round off (visual only, not anatomy data)
                float crest = Mathf.Clamp01((d - _t.Depths[i0]) / 1.5f), floor = Mathf.Clamp01((bottom - d) / 2.5f);
                float outer = BoneHalfWidth * (0.82f + 0.18f * Mathf.Sqrt(crest)) * (0.75f + 0.25f * Mathf.Sqrt(floor))
                            + 0.12f * Mathf.Sin(d * 1.7f) + 0.05f * Mathf.Sin(d * 4.1f + 1.3f);
                float[] px = { cx - outer, oL - pdl, oL, oR, oR + pdl, cx + outer };
                for (int k = 0; k < 6; k++)
                {
                    int idx = r * 6 + k;
                    v[idx] = Units.ToothToLocal(px[k], d, -0.02f); n[idx] = Vector3.forward; c[idx] = col[k];
                    uv[idx] = new Vector2(id[k], ao[k]);
                }
            }
            var tris = new List<int>();
            for (int r = 0; r < rows - 1; r++)
                foreach (int s in new[] { 0, 1, 3, 4 })     // bone, PDL, PDL, bone (segment 2 is the tooth itself)
                    Quad(tris, r * 6 + s, r * 6 + s + 1, (r + 1) * 6 + s, (r + 1) * 6 + s + 1);
            _bone.SetVertices(v); _bone.SetNormals(n); _bone.SetColors(c); _bone.SetUVs(0, uv); _bone.SetTriangles(tris, 0);
            _bone.RecalculateBounds();
        }

        void BuildCutTopology()
        {
            Child("CutFace", ref _cut);
            _cutV = new Vector3[_rows * CutVertsPerRow]; _cutC = new Color[_cutV.Length]; _cutUv = new Vector2[_cutV.Length];
            var n = new Vector3[_cutV.Length];
            for (int i = 0; i < n.Length; i++) n[i] = Vector3.forward;
            var tris = new List<int>();
            for (int r = 0; r < _rows - 1; r++)
                for (int s = 0; s < CutVertsPerRow; s += 2)  // (outerL,enamelL) (dentinL,cavityL) (cavityR,dentinR) (enamelR,outerR)
                    Quad(tris, r * CutVertsPerRow + s, r * CutVertsPerRow + s + 1, (r + 1) * CutVertsPerRow + s, (r + 1) * CutVertsPerRow + s + 1);
            _cut.vertices = _cutV; _cut.SetNormals(n); _cut.SetTriangles(tris, 0);
        }

        void BuildCanalTopology()
        {
            Child("CanalWall", ref _canal);
            _canalV = new Vector3[_rows * (RingSegs + 1)]; _canalC = new Color[_canalV.Length]; _canalUv = new Vector2[_canalV.Length];
            var n = new Vector3[_canalV.Length];
            for (int r = 0; r < _rows; r++)
                for (int k = 0; k <= RingSegs; k++)
                {
                    float th = Mathf.PI * k / RingSegs;
                    n[r * (RingSegs + 1) + k] = new Vector3(-Mathf.Cos(th), 0, Mathf.Sin(th));   // inward, toward the lumen axis
                }
            _canal.vertices = _canalV; _canal.SetNormals(n); _canal.SetTriangles(GridIndices(_rows, RingSegs + 1), 0);
        }

        static void Quad(List<int> t, int a, int b, int c, int d)
        { t.Add(a); t.Add(b); t.Add(c); t.Add(b); t.Add(d); t.Add(c); }

        static int[] GridIndices(int rows, int cols)
        {
            var t = new List<int>((rows - 1) * (cols - 1) * 6);
            for (int r = 0; r < rows - 1; r++)
                for (int k = 0; k < cols - 1; k++)
                    Quad(t, r * cols + k, r * cols + k + 1, (r + 1) * cols + k, (r + 1) * cols + k + 1);
            return t.ToArray();
        }

        // ------------------------------------------------------------ dynamic update
        public void Refresh(EndoTwin tw)
        {
            float fillFront = _t.TargetWl - tw.FillLevel * (_t.TargetWl - _t.ChamberFloor);
            float canalSpan = Mathf.Max(1f, _t.Apex - _t.ChamberFloor);
            for (int i = 0; i < _rows; i++)
            {
                float d = _t.Depths[i], cx = _t.CenterlineX(d), hw = _hw[i], r = tw.CavityRadiusAt(i), et = _et[i];
                float oL = cx - hw, oR = cx + hw;
                float cL = cx - r, cR = cx + r;
                float eL = Mathf.Min(oL + et, cL), eR = Mathf.Max(oR - et, cR);

                // --- cut face: 8 verts per row, duplicated at tissue boundaries so bands stay crisp
                int b = i * CutVertsPerRow;
                _cutV[b + 0] = Units.ToothToLocal(oL, d); _cutV[b + 1] = Units.ToothToLocal(eL, d);
                _cutV[b + 2] = Units.ToothToLocal(eL, d); _cutV[b + 3] = Units.ToothToLocal(cL, d);
                _cutV[b + 4] = Units.ToothToLocal(cR, d); _cutV[b + 5] = Units.ToothToLocal(eR, d);
                _cutV[b + 6] = Units.ToothToLocal(eR, d); _cutV[b + 7] = Units.ToothToLocal(oR, d);
                bool crown = d < _t.CrownLength;
                Color outerC = crown ? EnamelShade(d) : Cementum;
                float outerId = crown ? TEnamel : TCementum;
                float cavAo = r > 0.01f ? 0.62f : 0.95f;          // darken dentin only where it borders an open cavity
                _cutC[b + 0] = outerC; _cutC[b + 1] = outerC; _cutC[b + 6] = outerC; _cutC[b + 7] = outerC;
                _cutC[b + 2] = DentinOuter; _cutC[b + 3] = DentinInner; _cutC[b + 4] = DentinInner; _cutC[b + 5] = DentinOuter;
                _cutUv[b + 0] = new Vector2(outerId, 1f);    _cutUv[b + 1] = new Vector2(outerId, 0.95f);
                _cutUv[b + 2] = new Vector2(TDentin, 0.95f); _cutUv[b + 3] = new Vector2(TDentin, cavAo);
                _cutUv[b + 4] = new Vector2(TDentin, cavAo); _cutUv[b + 5] = new Vector2(TDentin, 0.95f);
                _cutUv[b + 6] = new Vector2(outerId, 0.95f); _cutUv[b + 7] = new Vector2(outerId, 1f);

                // --- canal wall: half tube, one tissue per row; AO deepens toward the narrow apical third
                float id;
                Color wall = CanalColor(tw, i, d, r, fillFront, out id);
                float aoDepth = d > _t.ChamberFloor ? Mathf.Lerp(0.95f, 0.55f, (d - _t.ChamberFloor) / canalSpan) : 0.85f;
                int cb = i * (RingSegs + 1);
                for (int k = 0; k <= RingSegs; k++)
                {
                    float th = Mathf.PI * k / RingSegs, sn = Mathf.Sin(th);
                    _canalV[cb + k] = Units.ToothToLocal(cx + r * Mathf.Cos(th), d, -r * sn);
                    _canalC[cb + k] = wall;
                    _canalUv[cb + k] = new Vector2(id, aoDepth * Mathf.Lerp(1f, 0.8f, sn));
                }
            }
            _cut.vertices = _cutV; _cut.colors = _cutC; _cut.SetUVs(0, _cutUv); _cut.RecalculateBounds();
            _canal.vertices = _canalV; _canal.colors = _canalC; _canal.SetUVs(0, _canalUv); _canal.RecalculateBounds();
        }

        Color CanalColor(EndoTwin tw, int i, float d, float r, float fillFront, out float id)
        {
            id = TPulp;
            if (r <= 0.001f) { id = TDentin; return CleanWall; }
            if (tw.Stage == Stage.Failed && Mathf.Abs(d - tw.FailDepth) < 0.6f) return FailCol;
            if (tw.FillLevel > 0f && d >= fillFront && d <= tw.P.TargetWl + 0.1f) { id = TGutta; return Gutta; }

            bool aboveRoofBur = tw.P.OrigRadius[i] <= 0.001f;                // the drilled shaft through enamel/dentin
            if (aboveRoofBur) id = TDentin;
            Color pulp = Color.Lerp(Pulp, PulpDeep, Mathf.Clamp01((d - tw.P.ChamberFloor) / Mathf.Max(1f, tw.P.Apex - tw.P.ChamberFloor)));
            Color wall = aboveRoofBur ? DentinInner : Color.Lerp(pulp, CleanWall, tw.Cleaned[i]);
            if (!aboveRoofBur && tw.Cleaned[i] > 0.6f) id = TDentin;           // cleaned canal wall is bare dentin
            bool shaped = tw.ShapedRadius[i] > tw.P.OrigRadius[i] + 0.02f && !aboveRoofBur;
            if (shaped) wall = Color.Lerp(wall, ShapedWall, 0.5f);

            float deb = shaped ? (tw.Debris / 100f) * (1f - 0.75f * tw.Cleaned[i]) : 0f;
            if (deb > 0f)
            {
                wall = Color.Lerp(wall, DebrisCol, Mathf.Clamp01(deb * 0.9f));
                if (deb > 0.45f) id = TDebris;
            }
            if (tw.Irrigating && d > tw.P.ChamberRoof && d <= tw.P.Apex) { wall = Color.Lerp(wall, Irrigant, 0.45f); id = TPulp; }   // wet sheen
            return wall;
        }
    }
}
