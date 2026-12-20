// InteractionZone.cs
// Generic trigger volume built from a glTF node's mesh. When a registered instrument tip enters, it emits the
// configured enter event {instrument, node}; when it leaves, the exit event {instrument, node, maxDepthMm}, where
// maxDepthMm is the furthest the tip got from its entry point while inside, in model millimetres (glTF metres x 1000,
// independent of AR display scale). Which node maps to which event comes from procedure.json, never from code.
using System;
using System.Collections.Generic;
using System.Globalization;
using SurgiFlow.Runtime.Ipc;
using UnityEngine;

namespace SurgiFlow.Runtime.Procedure
{
    public sealed class InteractionZone : MonoBehaviour
    {
        static readonly Dictionary<Collider, string> s_tips = new Dictionary<Collider, string>();

        [SerializeField] string nodeName;
        [SerializeField] string enterEvent;
        [SerializeField] string exitEvent;
        [Tooltip("Root of the loaded model; distances are measured in its local space.")]
        [SerializeField] Transform modelRoot;

        Action<string, string> _sink;
        // Per tip inside: entry point and furthest distance so far, both in modelRoot local space.
        readonly Dictionary<Collider, (Vector3 entry, float max)> _inside = new Dictionary<Collider, (Vector3, float)>();

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ResetStatics() => s_tips.Clear(); // play mode without domain reload

        /// <summary>Marks a trigger collider as an instrument tip. Its object (or a parent) needs a kinematic Rigidbody.</summary>
        public static void RegisterTip(Collider tip, string instrumentId) => s_tips[tip] = instrumentId;
        public static void UnregisterTip(Collider tip) => s_tips.Remove(tip);

        /// <summary>Adds a zone to the first mesh at or under <paramref name="node"/>. Null (and a warning) when there is no mesh.</summary>
        public static InteractionZone Attach(GameObject node, string nodeName, string enterEvent, string exitEvent, Transform modelRoot, Action<string, string> sink)
        {
            var mf = node.GetComponentInChildren<MeshFilter>(true);
            if (mf == null || mf.sharedMesh == null) { Debug.LogWarning($"[SurgiFlow] zone node '{nodeName}' has no mesh"); return null; }
            // shortcut: PhysX triggers need convex meshes, so concave shapes are approximated by their hull; split the node in Blender if a zone needs concavity.
            // PhysX distance queries are off by millimetres on millimetre-sized hulls in metres, so the hull lives in its own
            // space where 1 unit = 1 model millimetre, and tips are converted into it (Inside).
            var toMm = Matrix4x4.Scale(Vector3.one * 1000f) * (modelRoot != null ? modelRoot.worldToLocalMatrix : Matrix4x4.identity) * mf.transform.localToWorldMatrix;
            var verts = mf.sharedMesh.vertices;
            for (int i = 0; i < verts.Length; i++) verts[i] = toMm.MultiplyPoint3x4(verts[i]);
            var hull = new Mesh { name = nodeName + "_hull_mm", indexFormat = mf.sharedMesh.indexFormat, vertices = verts, triangles = mf.sharedMesh.triangles };
            var volume = new GameObject(nodeName + "_zone_mm") { layer = 2 }; // Ignore Raycast
            var col = volume.AddComponent<MeshCollider>();
            col.convex = true;
            col.isTrigger = true;
            col.sharedMesh = hull;
            var z = mf.gameObject.AddComponent<InteractionZone>();
            z.nodeName = nodeName; z.enterEvent = enterEvent; z.exitEvent = exitEvent; z.modelRoot = modelRoot; z._sink = sink;
            z._col = col;
            Debug.Log($"[SurgiFlow] zone '{nodeName}' -> {enterEvent}, collider size {col.bounds.size} mm");
            return z;
        }

        MeshCollider _col;
        bool _primed;

        void OnDestroy()
        {
            if (_col == null) return;
            Destroy(_col.sharedMesh);
            Destroy(_col.gameObject);
        }

        Vector3 Local(Vector3 world) => modelRoot != null ? modelRoot.InverseTransformPoint(world) : world;

        // Containment is tested directly every physics step instead of through OnTrigger* callbacks: PhysX did not
        // report this pair (kinematic trigger tip vs static trigger zone), so the callbacks never fired.
        readonly List<Collider> _gone = new List<Collider>();
        void FixedUpdate()
        {
            if (_col == null) return;
            foreach (var kv in s_tips)
            {
                var tip = kv.Key;
                if (tip == null) continue;
                Vector3 p = tip.transform.position;
                float r = tip.bounds.extents.x * 1000f / (modelRoot != null ? modelRoot.lossyScale.x : 1f);
                Vector3 mm = Local(p) * 1000f;
                // A lifted tool has its tip switched off: it is out, wherever it passes.
                bool inside = tip.enabled && (_col.ClosestPoint(mm) - mm).sqrMagnitude <= r * r; // ClosestPoint returns the point itself when it is inside
                if (inside && !_primed) _inside[tip] = (Local(p), 0f); // a tip that starts inside is not the trainee's doing: no event
                else if (inside) Stay(tip, kv.Value);
                else if (_inside.ContainsKey(tip)) _gone.Add(tip);
            }
            foreach (var tip in _gone) Leave(tip);
            _gone.Clear();
            _primed = true;
        }

        void Stay(Collider tip, string id)
        {
            if (!_inside.TryGetValue(tip, out var s))
            {
                _inside[tip] = (Local(tip.transform.position), 0f);
                Emit(enterEvent, new JsonWriter().Str("instrument", id).Str("node", nodeName).ToString());
                return;
            }
            float d = Vector3.Distance(s.entry, Local(tip.transform.position));
            if (d > s.max) _inside[tip] = (s.entry, d);
        }

        void Leave(Collider other)
        {
            // shortcut: a tip destroyed while inside never gets an exit event; fine while tips live for the whole session.
            if (!_inside.TryGetValue(other, out var s)) return;
            _inside.Remove(other);
            if (string.IsNullOrEmpty(exitEvent) || !s_tips.TryGetValue(other, out string id)) return;
            string mm = (s.max * 1000f).ToString("0.###", CultureInfo.InvariantCulture);
            Emit(exitEvent, new JsonWriter().Str("instrument", id).Str("node", nodeName).Raw("maxDepthMm", mm).ToString());
        }

        void Emit(string name, string data)
        {
            if (string.IsNullOrEmpty(name)) return;
            if (_sink != null) _sink(name, data);
            else Debug.LogWarning($"[SurgiFlow] zone '{nodeName}' has no event sink");
        }
    }
}
