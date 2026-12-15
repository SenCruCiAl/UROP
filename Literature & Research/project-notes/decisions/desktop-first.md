# Desktop-first, local rendering

*2026-11-18, status: active*

Windows desktop first: the simulation renders locally on the clinician's machine; the cloud is for accounts, catalogue
and session sync only. Doctors never install Unity, Blender or Python.

- Tablet/mobile AR later via Unity as a Library + web UI (reduced scope).
- WebGL only for non-graded previews (no GPU/haptics access, memory caps).
- Offline: installed, signature-verified packages are launchable; events go to a local journal and sync later.

See [separate-unity-process-electron-shell](separate-unity-process-electron-shell.md), [system-overview](../architecture/system-overview.md).
