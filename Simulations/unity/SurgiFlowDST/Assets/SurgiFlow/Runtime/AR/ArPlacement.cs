// ArPlacement.cs
// Phone AR (ARCore / ARKit via AR Foundation): detect planes, tap to place the loaded model, pinch to scale, with a
// locked true-scale option (1:1, glTF metres = AR world metres, so model millimetres are real millimetres), and
// environment-depth occlusion when the device supports it. New Input System (EnhancedTouch) only.
// Without com.unity.xr.arfoundation (desktop) the AR code compiles out and this component does nothing.
//
// Scene setup (AR scene only): AR Session + XR Origin with ARRaycastManager, ARPlaneManager and (optional)
// AROcclusionManager on the camera; this component with `target` = SessionHost's content root.
using UnityEngine;
#if SURGIFLOW_ARFOUNDATION
using System.Collections.Generic;
using UnityEngine.InputSystem.EnhancedTouch;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;
using Touch = UnityEngine.InputSystem.EnhancedTouch.Touch;
using TouchPhase = UnityEngine.InputSystem.TouchPhase;
#endif

namespace SurgiFlow.Runtime.AR
{
    public sealed class ArPlacement : MonoBehaviour
    {
        [Tooltip("Model root to place (SessionHost's content root). Hidden until placed.")]
        [SerializeField] Transform target;
        [Tooltip("Locks scale at 1:1 so model millimetres are real millimetres. Pinch is ignored while locked.")]
        [SerializeField] bool trueScaleLocked = true;
        [Tooltip("Pinch range as a multiple of true scale (display magnification only).")]
        [SerializeField] float minScale = 1f, maxScale = 20f;

        public bool IsPlaced { get; private set; }
        /// <summary>Display magnification relative to true scale (1 = 1:1).</summary>
        public float Scale => target != null ? target.localScale.x : 1f;

        public bool TrueScaleLocked
        {
            get => trueScaleLocked;
            set
            {
                trueScaleLocked = value;
                if (value && target != null) target.localScale = Vector3.one;
            }
        }

#if SURGIFLOW_ARFOUNDATION
        [SerializeField] ARRaycastManager raycastManager;
        [SerializeField] ARPlaneManager planeManager;
        [SerializeField] AROcclusionManager occlusionManager;

        static readonly List<ARRaycastHit> s_hits = new List<ARRaycastHit>();
        Camera _camera;
        float _pinchStartDistance, _pinchStartScale;
        bool _pinching;

        void OnEnable() => EnhancedTouchSupport.Enable();
        void OnDisable() => EnhancedTouchSupport.Disable();

        void Start()
        {
            _camera = Camera.main;
            if (target != null && raycastManager != null) // no AR rig (desktop scene): leave the model alone
            {
                if (trueScaleLocked) target.localScale = Vector3.one;
                target.gameObject.SetActive(false);
            }
            if (occlusionManager != null)
            {
                var d = occlusionManager.descriptor;
                if (d != null && d.environmentDepthImageSupported == Supported.Supported)
                    occlusionManager.requestedEnvironmentDepthMode = EnvironmentDepthMode.Fastest; // perf budget: cheapest depth
                else
                    occlusionManager.enabled = false;
            }
        }

        void Update()
        {
            if (target == null || raycastManager == null) return;
            var touches = Touch.activeTouches;
            if (touches.Count == 1 && !IsPlaced && touches[0].phase == TouchPhase.Began) TryPlace(touches[0].screenPosition);

            if (touches.Count == 2 && IsPlaced && !trueScaleLocked)
            {
                float dist = Vector2.Distance(touches[0].screenPosition, touches[1].screenPosition);
                if (!_pinching) { _pinching = true; _pinchStartDistance = Mathf.Max(dist, 1f); _pinchStartScale = target.localScale.x; }
                float s = Mathf.Clamp(_pinchStartScale * dist / _pinchStartDistance, minScale, maxScale);
                target.localScale = new Vector3(s, s, s);
            }
            else _pinching = false;
        }

        // shortcut: only the first tap places (so taps on the session UI never move the model); ResetPlacement() re-arms it.
        void TryPlace(Vector2 screenPoint)
        {
            if (!raycastManager.Raycast(screenPoint, s_hits, TrackableType.PlaneWithinPolygon)) return;
            var pose = s_hits[0].pose;
            Vector3 toCamera = _camera != null ? _camera.transform.position - pose.position : Vector3.forward;
            toCamera.y = 0f;
            target.SetPositionAndRotation(pose.position, toCamera.sqrMagnitude > 1e-6f ? Quaternion.LookRotation(toCamera) : pose.rotation);
            target.gameObject.SetActive(true);
            IsPlaced = true;
            SetPlanesVisible(false); // perf + clarity: stop plane detection once placed
        }

        public void ResetPlacement()
        {
            IsPlaced = false;
            if (target != null) target.gameObject.SetActive(false);
            SetPlanesVisible(true);
        }

        void SetPlanesVisible(bool on)
        {
            if (planeManager == null) return;
            planeManager.enabled = on;
            foreach (var plane in planeManager.trackables) plane.gameObject.SetActive(on);
        }
#else
        public void ResetPlacement() { }
#endif
    }
}
