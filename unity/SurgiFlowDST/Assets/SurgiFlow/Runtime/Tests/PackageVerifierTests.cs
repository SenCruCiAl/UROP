using System;
using System.IO;
using System.Linq;
using System.Text;
using NUnit.Framework;
using SurgiFlow.Runtime.Content;

namespace SurgiFlow.Runtime.Tests
{
    public class PackageVerifierTests
    {
        string _dir;

        [SetUp]
        public void SetUp()
        {
            _dir = Path.Combine(Path.GetTempPath(), "sf-pkg-test-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(Path.Combine(_dir, "models"));
            File.WriteAllText(Path.Combine(_dir, "models", "tooth.glb"), "glb-bytes", Encoding.UTF8);
            File.WriteAllText(Path.Combine(_dir, "config.json"), "{\"a\":1}", Encoding.UTF8);
        }

        [TearDown]
        public void TearDown()
        {
            // Test-owned temp folder created in SetUp.
            if (Directory.Exists(_dir)) Directory.Delete(_dir, true);
        }

        string Entry(string path, string sha = null, long? size = null)
        {
            string full = Path.Combine(_dir, path.Replace('/', Path.DirectorySeparatorChar));
            sha = sha ?? (File.Exists(full) ? PackageVerifier.Sha256Hex(full) : new string('0', 64));
            size = size ?? (File.Exists(full) ? new FileInfo(full).Length : 0);
            return $"{{\"path\":\"{path}\",\"sha256\":\"{sha}\",\"size\":{size},\"kind\":\"other\"}}";
        }

        void WriteManifest(string minRuntime = "0.1.0", string entryPath = "models/tooth.glb", params string[] files)
        {
            if (files.Length == 0) files = new[] { Entry("models/tooth.glb"), Entry("config.json") };
            string json = "{\"schema\":1,\"id\":\"endo.molar\",\"version\":\"1.0.0\",\"title\":\"Molar\",\"minRuntime\":\"" + minRuntime + "\"," +
                          "\"entry\":{\"kind\":\"gltf\",\"path\":\"" + entryPath + "\"},\"files\":[" + string.Join(",", files) + "]," +
                          "\"validation\":{\"status\":\"draft\"},\"source\":{\"tool\":\"blender\"}}";
            File.WriteAllText(Path.Combine(_dir, "manifest.json"), json, Encoding.UTF8);
        }

        VerifyResult Verify() => PackageVerifier.Verify(_dir, "0.1.0");

        [Test]
        public void ValidPackagePasses()
        {
            WriteManifest();
            File.WriteAllText(Path.Combine(_dir, "manifest.sig"), "c2ln"); // signature file is allowed unlisted
            var r = Verify();
            Assert.IsTrue(r.Ok, r.ToString());
            Assert.AreEqual("endo.molar", r.Manifest.id);
            Assert.IsFalse(r.Manifest.validation.IsClinicianReviewed);
        }

        [Test]
        public void TamperedFileFailsHash()
        {
            WriteManifest();
            File.WriteAllText(Path.Combine(_dir, "config.json"), "{\"a\":2}", Encoding.UTF8); // same size, different bytes
            var r = Verify();
            Assert.IsFalse(r.Ok);
            Assert.IsTrue(r.Errors.Any(e => e.Contains("hash mismatch: config.json")), r.ToString());
        }

        [Test]
        public void WrongSizeFails()
        {
            WriteManifest(files: new[] { Entry("models/tooth.glb", size: 3), Entry("config.json") });
            Assert.IsTrue(Verify().Errors.Any(e => e.StartsWith("size mismatch")));
        }

        [Test]
        public void UnlistedFileFails()
        {
            WriteManifest();
            File.WriteAllText(Path.Combine(_dir, "models", "extra.dll"), "x");
            var r = Verify();
            Assert.IsFalse(r.Ok);
            Assert.IsTrue(r.Errors.Any(e => e == "unlisted file: models/extra.dll"), r.ToString());
        }

        [Test]
        public void MissingFileFails()
        {
            WriteManifest(files: new[] { Entry("models/tooth.glb"), Entry("config.json"), Entry("gone.png") });
            Assert.IsTrue(Verify().Errors.Contains("missing file: gone.png"));
        }

        [TestCase("../outside.txt")]
        [TestCase("models/../../outside.txt")]
        [TestCase("/etc/passwd")]
        [TestCase("C:/Windows/win.ini")]
        public void EscapingPathFails(string path)
        {
            WriteManifest(files: new[] { Entry("models/tooth.glb"), Entry("config.json"), Entry(path, new string('0', 64), 0) });
            var r = Verify();
            Assert.IsFalse(r.Ok);
            Assert.IsTrue(r.Errors.Any(e => e.StartsWith("unsafe path")), r.ToString());
        }

        [TestCase("a\\b.txt")]
        [TestCase("a//b.txt")]
        [TestCase("./a.txt")]
        [TestCase("a.txt.")]
        [TestCase("")]
        [TestCase("manifest.json")]
        [TestCase("Manifest.JSON")] // S4-05: aliases manifest.json on Windows
        [TestCase("MANIFEST.SIG")]
        public void UnsafeRelativePaths(string path) => Assert.IsFalse(PackageVerifier.IsSafeRelativePath(path));

        [TestCase("a.txt")]
        [TestCase("models/tooth v2.glb")]
        public void SafeRelativePaths(string path) => Assert.IsTrue(PackageVerifier.IsSafeRelativePath(path));

        [Test]
        public void RuntimeTooOldFails()
        {
            WriteManifest(minRuntime: "0.10.0");
            Assert.IsTrue(Verify().Errors.Any(e => e.StartsWith("package needs runtime 0.10.0")));
        }

        [Test]
        public void EntryMustBeListed()
        {
            WriteManifest(entryPath: "models/other.glb");
            Assert.IsTrue(Verify().Errors.Contains("entry file is not listed"));
        }

        [Test]
        public void MissingManifestFails()
        {
            Assert.IsTrue(Verify().Errors.Contains("manifest.json missing"));
        }

        // S4-01: a junction (or symlink) inside the package redirects a listed path outside the folder.
        [Test]
        public void JunctionInsidePackageIsRejected()
        {
            if (Path.DirectorySeparatorChar != '\\') return; // junctions are Windows-only; symlinks are rejected by the same attribute check
            string outside = _dir + "-outside";
            Directory.CreateDirectory(outside);
            try
            {
                File.WriteAllText(Path.Combine(outside, "x.txt"), "outside", Encoding.UTF8);
                var p = System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("cmd.exe", $"/c mklink /J \"{Path.Combine(_dir, "linked")}\" \"{outside}\"")
                    { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true });
                p.WaitForExit();
                Assert.IsTrue(Directory.Exists(Path.Combine(_dir, "linked", ".")) && File.Exists(Path.Combine(_dir, "linked", "x.txt")), "could not create junction");
                WriteManifest(files: new[] { Entry("models/tooth.glb"), Entry("config.json"), Entry("linked/x.txt") });
                var r = Verify();
                Assert.IsFalse(r.Ok, "package with a junction was accepted");
                Assert.IsTrue(r.Errors.Any(e => e.StartsWith("link not allowed")), r.ToString());
            }
            finally
            {
                Directory.Delete(Path.Combine(_dir, "linked")); // removes the junction itself, not its target
                Directory.Delete(outside, true);
            }
        }

        // S4-02: verified files stay locked against writers until the loader is done (verify/load TOCTOU).
        [Test]
        public void HeldResultLocksVerifiedFilesUntilDisposed()
        {
            WriteManifest();
            string entry = Path.Combine(_dir, "models", "tooth.glb");
            using (var r = PackageVerifier.Verify(_dir, "0.1.0", holdFiles: true))
            {
                Assert.IsTrue(r.Ok, r.ToString());
                Assert.Throws<IOException>(() => File.WriteAllText(entry, "swapped!!"));
                Assert.Throws<IOException>(() => File.Delete(entry));
                Assert.AreEqual("glb-bytes", File.ReadAllText(entry)); // the loader can still read it
            }
            File.WriteAllText(entry, "swapped!!");
        }
    }
    // S4-12: Unity accepts only a packageDir strictly inside the root the shell passed as -sf-package-root.
    public class PackageRootTests
    {
        string _root;

        [SetUp]
        public void SetUp()
        {
            _root = Path.Combine(Path.GetTempPath(), "sf-root-test-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(Path.Combine(_root, "packages", "endo.molar", "1.0.0"));
        }

        [TearDown]
        public void TearDown()
        {
            // Test-owned temp folder created in SetUp.
            if (Directory.Exists(_root)) Directory.Delete(_root, true);
        }

        string Pkg => Path.Combine(_root, "packages", "endo.molar", "1.0.0");

        [Test]
        public void PackageInsideRootIsAllowedAndNormalised()
        {
            string messy = Path.Combine(_root, "packages", "x", "..", "endo.molar", "1.0.0") + Path.DirectorySeparatorChar;
            Assert.IsNull(PackageVerifier.CheckInsideRoot(messy, _root, true, out string full));
            Assert.AreEqual(Pkg, full);
        }

        [Test]
        public void RootWithTrailingSeparatorIsAccepted()
        {
            Assert.IsNull(PackageVerifier.CheckInsideRoot(Pkg, _root + Path.DirectorySeparatorChar, true, out _));
        }

        [Test]
        public void OutsideRootIsRefused()
        {
            string other = _root + "-other";
            Assert.IsNotNull(PackageVerifier.CheckInsideRoot(other, _root, true, out string full));
            Assert.IsNull(full);
        }

        [Test]
        public void SiblingWithSamePrefixIsRefused() // C:\cache2 is not inside C:\cache
        {
            Directory.CreateDirectory(_root + "2");
            try { Assert.IsNotNull(PackageVerifier.CheckInsideRoot(_root + "2", _root, true, out _)); }
            finally { Directory.Delete(_root + "2"); }
        }

        [Test]
        public void DotDotEscapeIsRefused()
        {
            string escape = Path.Combine(_root, "packages", "..", "..", Path.GetFileName(_root) + "-evil");
            Assert.IsNotNull(PackageVerifier.CheckInsideRoot(escape, _root, true, out _));
        }

        [Test]
        public void RootItselfIsRefused()
        {
            Assert.IsNotNull(PackageVerifier.CheckInsideRoot(_root, _root, true, out _));
            Assert.IsNotNull(PackageVerifier.CheckInsideRoot(_root + Path.DirectorySeparatorChar, _root, true, out _));
        }

        [Test]
        public void RelativePathsAreRefused()
        {
            Assert.IsNotNull(PackageVerifier.CheckInsideRoot("packages/endo.molar/1.0.0", _root, true, out _));
            Assert.IsNotNull(PackageVerifier.CheckInsideRoot(Pkg, "relative-root", true, out _));
            if (Path.DirectorySeparatorChar == '\\') // drive-relative "C:foo" is rooted but not fully qualified
                Assert.IsNotNull(PackageVerifier.CheckInsideRoot(Pkg.Substring(0, 2) + "packages", _root, true, out _));
        }

        [Test]
        public void MissingFolderIsRefused()
        {
            Assert.IsNotNull(PackageVerifier.CheckInsideRoot(Path.Combine(_root, "packages", "nope"), _root, true, out _));
        }

        [Test]
        public void MissingRootIsRefusedWhenRequired()
        {
            Assert.IsNotNull(PackageVerifier.CheckInsideRoot(Pkg, null, true, out _));
            Assert.IsNotNull(PackageVerifier.CheckInsideRoot(Pkg, "", true, out _));
        }

        [Test]
        public void MissingRootIsAllowedInDevBuilds()
        {
            Assert.IsNull(PackageVerifier.CheckInsideRoot(Pkg, null, false, out string full));
            Assert.AreEqual(Pkg, full);
        }

        [Test]
        public void JunctionOnThePathIsRefused()
        {
            if (Path.DirectorySeparatorChar != '\\') return; // junctions are Windows-only; symlinks carry the same attribute
            string outside = _root + "-outside";
            Directory.CreateDirectory(Path.Combine(outside, "1.0.0"));
            string link = Path.Combine(_root, "packages", "linked");
            try
            {
                var p = System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("cmd.exe", $"/c mklink /J \"{link}\" \"{outside}\"")
                    { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true });
                p.WaitForExit();
                Assert.IsTrue(Directory.Exists(Path.Combine(link, "1.0.0")), "could not create junction");
                string reason = PackageVerifier.CheckInsideRoot(Path.Combine(link, "1.0.0"), _root, true, out _);
                Assert.IsNotNull(reason);
                StringAssert.StartsWith("link not allowed", reason);
                Assert.IsNotNull(PackageVerifier.CheckInsideRoot(link, _root, true, out _), "the package folder itself may not be a link");
            }
            finally
            {
                if (Directory.Exists(link)) Directory.Delete(link); // removes the junction itself, not its target
                Directory.Delete(outside, true);
            }
        }
    }
}
