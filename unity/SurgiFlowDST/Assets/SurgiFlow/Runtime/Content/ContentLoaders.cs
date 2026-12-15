// ContentLoaders.cs
// Turns a verified package's entry file into a GameObject. Always go through PackageLoader so verification runs first.
using System;
using System.IO;
using System.Threading.Tasks;
using SurgiFlow.Runtime.Procedure;
using UnityEngine;

namespace SurgiFlow.Runtime.Content
{
    public interface IContentLoader
    {
        /// <summary>Main thread only. Returns the instantiated root under <paramref name="parent"/>.</summary>
        Task<GameObject> LoadAsync(string entryFullPath, Transform parent);
    }

    public static class PackageLoader
    {
        /// <summary>Verifies the package, parses its procedure.json (null when the package has none), then loads its entry.
        /// Throws <see cref="InvalidDataException"/> if verification or the procedure definition fails.</summary>
        public static async Task<(PackageManifest manifest, GameObject root, ProcedureDefinition procedure)> LoadAsync(string packageDir, string runtimeVersion, Transform parent)
        {
            // shortcut: verification runs on the main thread and can stall a frame on big packages; move to Task.Run if it shows in the profiler.
            // holdFiles: verified files stay locked against writers/renames until loading finishes (verify/load TOCTOU).
            using (var result = PackageVerifier.Verify(packageDir, runtimeVersion, holdFiles: true))
            {
                if (!result.Ok) throw new InvalidDataException("package rejected: " + result);
                var m = result.Manifest;
                // Read while the verified files are still held, so this is exactly the hashed content. Unlisted files were rejected above.
                string procPath = Path.Combine(Path.GetFullPath(packageDir), ProcedureDefinition.FileName);
                var procedure = File.Exists(procPath) ? ProcedureDefinition.Parse(File.ReadAllText(procPath)) : null;
                IContentLoader loader = m.entry.kind == "gltf" ? new GltfContentLoader() : (IContentLoader)new AssetBundleContentLoader();
                var root = await loader.LoadAsync(Path.Combine(Path.GetFullPath(packageDir), m.entry.path), parent);
                return (m, root, procedure);
            }
        }
    }

    /// <summary>Loads .glb via glTFast. Compiled in only when com.unity.cloud.gltfast is installed (SURGIFLOW_GLTFAST).</summary>
    public sealed class GltfContentLoader : IContentLoader
    {
#if SURGIFLOW_GLTFAST
        public async Task<GameObject> LoadAsync(string entryFullPath, Transform parent)
        {
            var gltf = new GLTFast.GltfImport();
            // Without mipmaps (glTFast's default) fine skin and fabric textures shimmer at a distance.
            var settings = new GLTFast.ImportSettings { GenerateMipMaps = true, AnisotropicFilterLevel = 8 };
            if (!await gltf.Load(new Uri(entryFullPath), settings)) throw new InvalidDataException("glTF load failed: " + Path.GetFileName(entryFullPath));
            var root = new GameObject(Path.GetFileNameWithoutExtension(entryFullPath));
            root.transform.SetParent(parent, false);
            if (!await gltf.InstantiateMainSceneAsync(root.transform)) throw new InvalidDataException("glTF instantiate failed");
            return root;
        }
#else
        public Task<GameObject> LoadAsync(string entryFullPath, Transform parent) =>
            throw new NotSupportedException("glTF loading needs the com.unity.cloud.gltfast package, which is not installed");
#endif
    }

    /// <summary>Loads the first GameObject asset from an AssetBundle built from the same .glb.</summary>
    public sealed class AssetBundleContentLoader : IContentLoader
    {
        public async Task<GameObject> LoadAsync(string entryFullPath, Transform parent)
        {
            var bundle = await Await(AssetBundle.LoadFromFileAsync(entryFullPath), r => r.assetBundle);
            if (bundle == null) throw new InvalidDataException("AssetBundle load failed: " + Path.GetFileName(entryFullPath));
            try
            {
                var prefab = await Await(bundle.LoadAllAssetsAsync<GameObject>(), r => r.asset as GameObject);
                if (prefab == null) throw new InvalidDataException("AssetBundle has no GameObject");
                return UnityEngine.Object.Instantiate(prefab, parent, false);
            }
            finally { bundle.Unload(false); } // keep instantiated objects, free the bundle
        }

        static Task<T> Await<TOp, T>(TOp op, Func<TOp, T> result) where TOp : AsyncOperation
        {
            var tcs = new TaskCompletionSource<T>();
            if (op.isDone) tcs.SetResult(result(op));
            else op.completed += _ => tcs.SetResult(result(op));
            return tcs.Task;
        }
    }
}
