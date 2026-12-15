// PackageVerifier.cs
// Re-checks a simulation package on disk before anything in it is loaded (contract section 2):
// every listed file must exist with the listed size and SHA-256, nothing unlisted may be present,
// no path may escape the folder (also not via junctions/symlinks), and the runtime must meet minRuntime.
// The Ed25519 manifest signature is verified by the shell, not here.
using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

namespace SurgiFlow.Runtime.Content
{
    /// <summary>Dispose it when done. With holdFiles it keeps every verified file open (shared read; no writers,
    /// no delete/rename) so nothing can be swapped between verification and load.</summary>
    public sealed class VerifyResult : IDisposable
    {
        public PackageManifest Manifest;
        public readonly List<string> Errors = new List<string>();
        internal readonly List<FileStream> Held = new List<FileStream>();
        public bool Ok => Errors.Count == 0 && Manifest != null;
        public override string ToString() => Ok ? "ok" : string.Join("; ", Errors);

        public void Dispose()
        {
            foreach (var f in Held) f.Dispose();
            Held.Clear();
        }
    }

    public static class PackageVerifier
    {
        public static VerifyResult Verify(string packageDir, string runtimeVersion, bool holdFiles = false)
        {
            var r = new VerifyResult();
            try { Check(r, packageDir, runtimeVersion, holdFiles); }
            catch (Exception e) when (e is IOException || e is UnauthorizedAccessException)
            {
                r.Errors.Add("package unreadable: " + e.Message);
            }
            if (r.Errors.Count > 0) r.Manifest = null;
            if (!r.Ok || !holdFiles) r.Dispose();
            return r;
        }

        /// <summary>S4-12: the shell names packageDir in the welcome frame, so it must be strictly inside the package root the
        /// shell passed on the command line (-sf-package-root), after full normalisation, with no link/junction on the way
        /// from the root to it. Returns null if allowed (fullPackageDir is then the normalised path to load from), else the reason.
        /// A missing root is refused when requireRoot (release players); otherwise the folder is only normalised.</summary>
        public static string CheckInsideRoot(string packageDir, string packageRoot, bool requireRoot, out string fullPackageDir)
        {
            fullPackageDir = null;
            if (string.IsNullOrEmpty(packageDir) || !IsFullyQualified(packageDir)) return "package folder is not an absolute path";
            string dir;
            try { dir = Path.GetFullPath(packageDir).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar); }
            catch (Exception e) when (e is ArgumentException || e is NotSupportedException || e is PathTooLongException) { return "package folder path is invalid"; }

            if (string.IsNullOrEmpty(packageRoot))
            {
                if (requireRoot) return "no package root given (" + Ipc.RuntimeArgs.PackageRootFlag + ")";
                fullPackageDir = dir;
                return null;
            }
            if (!IsFullyQualified(packageRoot)) return "package root is not an absolute path";
            string root;
            try { root = Path.GetFullPath(packageRoot).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar) + Path.DirectorySeparatorChar; }
            catch (Exception e) when (e is ArgumentException || e is NotSupportedException || e is PathTooLongException) { return "package root path is invalid"; }

            var cmp = Path.DirectorySeparatorChar == '\\' ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;
            if (dir.Length < root.Length || !dir.StartsWith(root, cmp)) return "package folder is outside the package root";

            // A junction/symlink between the root and the package (the package folder itself included) would redirect it
            // elsewhere; the verifier only checks entries inside the package.
            try
            {
                for (string d = dir; d != null && d.Length > root.Length; d = Path.GetDirectoryName(d))
                    if ((File.GetAttributes(d) & FileAttributes.ReparsePoint) != 0) return "link not allowed on the package path";
            }
            catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { return "package folder not found"; }

            fullPackageDir = dir;
            return null;
        }

        static bool IsFullyQualified(string p)
        {
            try { return Path.IsPathFullyQualified(p); }
            catch (ArgumentException) { return false; }
        }

        static void Check(VerifyResult r, string packageDir, string runtimeVersion, bool holdFiles)
        {
            if (string.IsNullOrEmpty(packageDir) || !Directory.Exists(packageDir)) { r.Errors.Add("package folder not found"); return; }
            string root = Path.GetFullPath(packageDir).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar) + Path.DirectorySeparatorChar;

            string manifestPath = Path.Combine(root, PackageManifest.FileName);
            if (!File.Exists(manifestPath)) { r.Errors.Add("manifest.json missing"); return; }
            PackageManifest m;
            try { m = JsonUtility.FromJson<PackageManifest>(File.ReadAllText(manifestPath, Encoding.UTF8)); }
            catch (ArgumentException e) { r.Errors.Add("manifest.json unreadable: " + e.Message); return; }
            if (m == null || m.schema != 1) { r.Errors.Add("unsupported manifest schema"); return; }
            if (m.files == null || m.files.Length == 0) { r.Errors.Add("manifest lists no files"); return; }

            if (!TryParseVersion(m.minRuntime, out var min) || !TryParseVersion(runtimeVersion, out var have))
                r.Errors.Add("invalid minRuntime or runtime version");
            else if (have < min)
                r.Errors.Add($"package needs runtime {m.minRuntime}, this is {runtimeVersion}");

            // Junctions/symlinks first (files and folders): one would redirect a listed path outside the package.
            var present = new List<string>();
            foreach (string entry in Directory.EnumerateFileSystemEntries(root, "*", SearchOption.AllDirectories))
            {
                string rel = entry.Substring(root.Length).Replace('\\', '/');
                if ((File.GetAttributes(entry) & FileAttributes.ReparsePoint) != 0) r.Errors.Add("link not allowed: " + rel);
                else if (!Directory.Exists(entry) && !IsReserved(rel)) present.Add(rel);
            }
            if (r.Errors.Count > 0) return; // never open or hash anything through a link

            var listed = new HashSet<string>(StringComparer.OrdinalIgnoreCase); // Windows paths are case-insensitive
            foreach (var f in m.files)
            {
                if (f == null || !IsSafeRelativePath(f.path)) { r.Errors.Add("unsafe path: " + f?.path); continue; }
                if (!listed.Add(f.path)) { r.Errors.Add("duplicate path: " + f.path); continue; }
                string full = Path.GetFullPath(Path.Combine(root, f.path));
                if (!full.StartsWith(root, StringComparison.OrdinalIgnoreCase)) { r.Errors.Add("path escapes package: " + f.path); continue; }
                if (!File.Exists(full)) { r.Errors.Add("missing file: " + f.path); continue; }
                // Size and hash come from the handle that (with holdFiles) stays open, so nothing can change in between.
                var stream = new FileStream(full, FileMode.Open, FileAccess.Read, FileShare.Read);
                if (holdFiles) r.Held.Add(stream);
                try
                {
                    if (stream.Length != f.size) { r.Errors.Add($"size mismatch: {f.path}"); continue; }
                    if (!string.Equals(Sha256Hex(stream), f.sha256, StringComparison.Ordinal)) r.Errors.Add("hash mismatch: " + f.path);
                }
                finally { if (!holdFiles) stream.Dispose(); }
            }

            foreach (string rel in present)
                if (!listed.Contains(rel)) r.Errors.Add("unlisted file: " + rel);

            if (m.entry == null || (m.entry.kind != "gltf" && m.entry.kind != "assetbundle")) r.Errors.Add("invalid entry kind");
            else if (m.entry.path == null || !listed.Contains(m.entry.path)) r.Errors.Add("entry file is not listed");

            if (r.Errors.Count == 0) r.Manifest = m;
        }

        /// <summary>Forward-slash relative path: no '..' or '.' segments, no leading '/', no drive letter or ':', no backslash,
        /// not manifest.json / manifest.sig in any letter case.</summary>
        public static bool IsSafeRelativePath(string path)
        {
            if (string.IsNullOrEmpty(path) || path[0] == '/' || path.IndexOf('\\') >= 0 || path.IndexOf(':') >= 0) return false;
            foreach (char c in path) if (c < 0x20) return false;
            foreach (string seg in path.Split('/'))
                if (seg.Length == 0 || seg == "." || seg == ".." || seg.EndsWith(".") || seg.EndsWith(" ")) return false; // Windows strips trailing dots/spaces
            return !IsReserved(path);
        }

        static bool IsReserved(string rel) =>
            string.Equals(rel, PackageManifest.FileName, StringComparison.OrdinalIgnoreCase) ||
            string.Equals(rel, PackageManifest.SignatureFileName, StringComparison.OrdinalIgnoreCase);

        public static string Sha256Hex(string file)
        {
            using (var s = File.OpenRead(file)) return Sha256Hex(s);
        }

        /// <summary>Streams the whole stream from its current position and rewinds it for the next reader.</summary>
        public static string Sha256Hex(Stream s)
        {
            using (var sha = SHA256.Create())
            {
                byte[] hash = sha.ComputeHash(s);
                if (s.CanSeek) s.Position = 0;
                var sb = new StringBuilder(64);
                foreach (byte b in hash) sb.Append(b.ToString("x2"));
                return sb.ToString();
            }
        }

        static bool TryParseVersion(string s, out Version v)
        {
            v = null;
            return !string.IsNullOrEmpty(s) && s.Split('.').Length == 3 && Version.TryParse(s, out v);
        }
    }
}
