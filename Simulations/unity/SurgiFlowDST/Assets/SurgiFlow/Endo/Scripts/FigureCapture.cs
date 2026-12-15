// FigureCapture.cs
// Reproducible figures for papers, posters and teaching material. Launch the player with
//     SurgiFlowEndo.exe -sfcapture <folder> [-sfseed 11] -screen-width 1920 -screen-height 1080 -screen-fullscreen 0
// and it plays a scripted, deterministic case through the twin's public API (no keyboard), saves a full-screen
// PNG (3D view + HUD) at each step, then repeats with a perforation to capture the failure debrief, and quits.
// Does nothing unless -sfcapture is given.
using System.Collections;
using System.IO;
using UnityEngine;

namespace SurgiFlow.Endo
{
    public sealed class FigureCapture : MonoBehaviour
    {
        string _dir;
        int _seed = 11;
        EndoSession _s;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Boot()
        {
            string dir = Arg("-sfcapture");
            if (string.IsNullOrEmpty(dir)) return;
            var fc = new GameObject("FigureCapture").AddComponent<FigureCapture>();
            fc._dir = dir;
            if (int.TryParse(Arg("-sfseed"), out int seed)) fc._seed = seed;
        }

        static string Arg(string name)
        {
            var a = System.Environment.GetCommandLineArgs();
            for (int i = 0; i < a.Length - 1; i++) if (a[i] == name) return a[i + 1];
            return null;
        }

        IEnumerator Snap(string name, float settle = 0.6f)
        {
            yield return new WaitForSecondsRealtime(settle);
            yield return new WaitForEndOfFrame();
            ScreenCapture.CaptureScreenshot(Path.Combine(_dir, name + ".png"));
            yield return null; yield return null;
        }

        /// <summary>Moves the instrument a little every frame like a user would, pausing so file load can recover.</summary>
        IEnumerator DriveTo(EndoTwin t, float depth, float step = 0.12f, bool irrigate = false)
        {
            int n = 0;
            while (Mathf.Abs(depth - t.Depth) > 1e-3f && !t.IsOver && n++ < 5000)
            {
                t.Move(Mathf.Clamp(depth - t.Depth, -step, step), true);
                if (irrigate) t.Tick(0.03f, true, false, false);
                if (n % 12 == 0) yield return new WaitForSecondsRealtime(0.25f);
                else yield return null;
            }
        }

        IEnumerator Start()
        {
            Directory.CreateDirectory(_dir);
            yield return null;
            _s = FindAnyObjectByType<EndoSession>();
            if (_s == null) { Debug.LogError("FigureCapture: no EndoSession in scene"); Application.Quit(1); yield break; }

            _s.StartCase(_seed);
            yield return Snap("01_briefing", 1.0f);
            _s.BeginProcedure();
            var t = _s.Twin;
            var p = t.P;

            yield return DriveTo(t, p.ChamberRoof - 1.2f);
            yield return Snap("02_access_drilling");
            yield return DriveTo(t, p.ChamberRoof + 0.3f);
            yield return Snap("03_chamber_open");
            t.NextStage();

            yield return DriveTo(t, p.TargetWl - 2.5f);
            yield return Snap("04_working_length_approach");
            yield return DriveTo(t, p.TargetWl, 0.05f);
            t.RecordWl();
            yield return Snap("05_working_length_recorded");
            t.NextStage();

            int guard = 0;
            while (t.Stage == Stage.Shaping && guard++ < 20)
            {
                yield return DriveTo(t, t.Wl, 0.12f, true);
                if (t.FileSize == 25) yield return Snap("06_shaping_iso25");
                yield return DriveTo(t, p.ChamberFloor + 0.5f, 0.3f, true);
                yield return DriveTo(t, t.Wl, 0.12f, true);
                t.Tick(2f, true, false, false);
                t.NextFile();
                if (t.Stage == Stage.Shaping) yield return DriveTo(t, 0f, 0.5f);
            }

            for (int i = 0; i < 40 && t.FillLevel < 0.5f; i++) { t.Tick(0.1f, false, true, false); yield return null; }
            yield return Snap("07_obturation_half");
            for (int i = 0; i < 80 && t.FillLevel < 1f; i++) { t.Tick(0.1f, false, true, false); yield return null; }
            t.NextStage();
            yield return Snap("08_debrief_complete", 1.0f);
            _s.SetReportVisible(false);
            yield return Snap("08b_result_3d");

            // second case: a perforation, to show the failure debrief and its patient consequence
            _s.StartCase(_seed + 1);
            _s.BeginProcedure();
            t = _s.Twin;
            yield return DriveTo(t, t.P.ChamberFloor + 1f, 0.2f);
            yield return Snap("09_debrief_perforation", 1.0f);
            _s.SetReportVisible(false);
            yield return Snap("09b_perforation_3d");

            Debug.Log("[SurgiFlow] Figures saved to " + _dir);
            Application.Quit(0);
        }
    }
}
