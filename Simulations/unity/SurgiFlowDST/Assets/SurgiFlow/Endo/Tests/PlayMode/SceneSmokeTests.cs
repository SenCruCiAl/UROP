// Loads the real scene in play mode, drives a full procedure through the public API and renders screenshots.
// Shot() renders the 3D camera only; ScreenShot() captures the final frame including the IMGUI HUD.
// Set SF_SHOTS to a folder to keep the PNGs.
using System.Collections;
using System.IO;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace SurgiFlow.Endo.Tests
{
    public class SceneSmokeTests
    {
        static string ShotDir()
        {
            string dir = System.Environment.GetEnvironmentVariable("SF_SHOTS");
            if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
            return dir;
        }

        static void Shot(string name)
        {
            string dir = ShotDir();
            if (string.IsNullOrEmpty(dir)) return;
            var cam = Camera.main;
            var rt = new RenderTexture(1920, 1080, 24) { antiAliasing = 4 };
            cam.targetTexture = rt; cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(1920, 1080, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, 1920, 1080), 0, 0); tex.Apply();
            cam.targetTexture = null; RenderTexture.active = null;
            File.WriteAllBytes(Path.Combine(dir, name + ".png"), tex.EncodeToPNG());
            Object.DestroyImmediate(rt); Object.DestroyImmediate(tex);
        }

        static IEnumerator ScreenShot(string name)
        {
            string dir = ShotDir();
            if (string.IsNullOrEmpty(dir) || Application.isBatchMode) yield break;   // no Game view in batch mode: end-of-frame never fires
            yield return null;
            yield return new WaitForEndOfFrame();
            var tex = ScreenCapture.CaptureScreenshotAsTexture();
            File.WriteAllBytes(Path.Combine(dir, name + ".png"), tex.EncodeToPNG());
            Object.Destroy(tex);
        }

        static IEnumerator DriveTo(EndoTwin t, float depth, float step = 0.4f, bool irrigate = false)
        {
            int guard = 0;
            while (Mathf.Abs(depth - t.Depth) > 1e-3f && !t.IsOver && guard++ < 2000)
            {
                t.Move(Mathf.Clamp(depth - t.Depth, -step, step), true);
                if (irrigate) t.Tick(0.05f, true, false, false);
                if (guard % 5 == 0) yield return null;
            }
        }

        [UnityTest]
        public IEnumerator FullProcedureRendersWithoutErrors()
        {
            yield return SceneManager.LoadSceneAsync("EndoSim", LoadSceneMode.Single);
            yield return null;
            var s = Object.FindAnyObjectByType<EndoSession>();
            Assert.NotNull(s, "EndoSession missing from scene");
            s.StartCase(11);
            var t = s.Twin;
            yield return null; yield return null;
            Shot("0_start");
            yield return ScreenShot("hud_0_briefing");
            s.BeginProcedure();

            yield return DriveTo(t, t.P.ChamberRoof - 1.5f); yield return null; Shot("1_access_drilling");
            yield return ScreenShot("hud_1_access");
            yield return DriveTo(t, t.P.ChamberRoof + 0.3f); yield return null; Shot("2_chamber_open");
            t.NextStage();
            yield return DriveTo(t, t.P.TargetWl); t.RecordWl(); yield return null; Shot("3_working_length");
            yield return ScreenShot("hud_3_working_length");
            t.NextStage();
            yield return DriveTo(t, t.Wl); yield return null; Shot("4_shaping_file15");
            yield return ScreenShot("hud_4_shaping");

            int guard = 0;
            while (t.Stage == Stage.Shaping && guard++ < 20)
            {
                yield return DriveTo(t, t.Wl, 0.25f, true);                       // filing strokes: in, out, in
                yield return DriveTo(t, t.P.ChamberFloor + 0.5f, 0.25f, true);
                yield return DriveTo(t, t.Wl, 0.25f, true);
                t.Tick(2f, true, false, false);
                t.NextFile();
                if (t.Stage == Stage.Shaping) yield return DriveTo(t, 0f, 2f);
            }
            Assert.AreEqual(Stage.Obturation, t.Stage, t.FailReason);
            for (int i = 0; i < 10; i++) t.Tick(0.5f, false, true, false);
            yield return null; Shot("5_obturation_half");
            for (int i = 0; i < 10; i++) t.Tick(0.5f, false, true, false);
            t.NextStage();
            Assert.AreEqual(Stage.Complete, t.Stage);
            yield return null; Shot("6_complete");
            yield return ScreenShot("hud_6_debrief");
            LogAssert.NoUnexpectedReceived();
        }

        [UnityTest]
        public IEnumerator PerforationShowsFailureDebrief()
        {
            yield return SceneManager.LoadSceneAsync("EndoSim", LoadSceneMode.Single);
            yield return null;
            var s = Object.FindAnyObjectByType<EndoSession>();
            s.StartCase(5); s.BeginProcedure();
            var t = s.Twin;
            yield return DriveTo(t, t.P.ChamberFloor + 1f);
            Assert.AreEqual(Stage.Failed, t.Stage);
            Assert.NotNull(s.Outcome);
            yield return null; Shot("7_perforation");
            yield return ScreenShot("hud_7_perforation");
        }
    }
}
