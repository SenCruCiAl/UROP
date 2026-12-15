// PackageManifest.cs
// JsonUtility mirror of Code/contracts/package-manifest.schema.json. Field names must match the schema.
using System;

namespace SurgiFlow.Runtime.Content
{
    [Serializable]
    public sealed class PackageManifest
    {
        public const string FileName = "manifest.json";
        public const string SignatureFileName = "manifest.sig";

        public int schema;
        public string id;
        public string version;
        public string title;
        public string anatomicalRegion;
        public string procedureCategory;
        public string minRuntime;
        public PackageEntry entry;
        public PackageFile[] files;
        public PackageValidation validation;
        public PackageSource source;
    }

    [Serializable] public sealed class PackageEntry { public string kind; public string path; }
    [Serializable] public sealed class PackageFile { public string path; public string sha256; public long size; public string kind; }

    /// <summary>status is shown verbatim; only "clinician-reviewed" with reviewer and date may be called validated.</summary>
    [Serializable]
    public sealed class PackageValidation
    {
        public string status;
        public string reviewedBy;
        public string date;
        public string notes;

        public bool IsClinicianReviewed =>
            status == "clinician-reviewed" && !string.IsNullOrEmpty(reviewedBy) && !string.IsNullOrEmpty(date);
    }

    [Serializable] public sealed class PackageSource { public string tool; public string toolVersion; public string sourceFile; public string sourceCommit; }
}
