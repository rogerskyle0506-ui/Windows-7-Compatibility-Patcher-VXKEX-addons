# Win7 Revival & VxKex Toolkit v2.1

A 100% local, ad-free, zero-telemetry Windows 7 SP1 revival and VxKex companion suite.

## Why v2.1 Works on Stock Windows 7 SP1 (Fixes Error 87)
Earlier Python 3.8+ PyInstaller builds threw `DLL load failed while importing _tkinter / _ssl: The parameter is incorrect` (Win32 Error 87) on Windows 7 machines missing KB2533623 / KB3063858 / KB3126587.
- **v2.1 builds with Python 3.7.9 + `--noupx` + a Win7 DLL PATH runtime hook**, so all four EXEs launch cleanly even on unpatched Windows 7 SP1 systems.
- **Builds both 64-bit (`x64`) and 32-bit (`x86`) Windows 7 bundles** automatically in GitHub Actions.

## What's Inside Each Build (`x64` or `x86`)
1. **Win7RevivalHub.exe** — All-in-one 5-tab control center:
   - **Tab 1: Win7 Health & Patches** — Checks SP1, KB4474419 (SHA-2), KB3063858/KB3126587 (`AddDllDirectory`), KB2999226 (UCRT), KB4019990 (`d3dcompiler_47.dll`), VC++ 2015–2022, .NET 4.8, TLS 1.2, and VxKex — plus 1-click System Restore Point, TLS 1.2 Registry Fix, and Root Certificate Updater.
   - **Tab 2: DLL & App Scanner** — Scans static + delay-loaded imports & local sibling DLLs, catches 32/64-bit mismatches (`0xc000007b`), patches PE OS headers to 6.1 (`.win7bak` backup), shows step-by-step fixes, and generates C++ stubs.
   - **Tab 3: Error Code & Fix Finder** — Paste any missing DLL, hex code, or popup error (including Error 87 / `The parameter is incorrect`) for offline step-by-step guides + safe online search links.
   - **Tab 4: VxKex & Services Manager** — Manage IFEO profiles, launch stubborn Win10 installers, sync self-updating app folders, export/import JSON backups, and enable VxKex on background services.
   - **Tab 5: TLS 1.3 Sidekick** — Local multi-threaded TLS 1.3 loopback & HTTP/CONNECT proxy on `http://127.0.0.1:8899`.
2. **DllTriage.exe**, **VxKexManager.exe**, **TlsSidekick.exe** — Standalone single-file apps.
3. **stub_shim_x64.dll / stub_shim_x86.dll** — Zero-dependency Win7 SP1 micro-shim DLLs (includes real `ProcessPrng` via `RtlGenRandom`).

## How to Build & Install
1. Replace `.github/workflows/build-win7.yml` (and optionally add `.github/workflows/unzip-upload.yml`) in your GitHub repo.
2. Upload the updated files from `win7-vxkex-toolkit-v2.1.zip` to `main` (or click **Actions -> Build Win7 Revival & VxKex Toolkit v2.1 -> Run workflow**).
3. Download **Win7-VxKex-Toolkit-v2.1-x64** (for 64-bit Windows 7) or **Win7-VxKex-Toolkit-v2.1-x86** (for 32-bit Windows 7).
4. Extract to a folder (e.g., `C:\Tools\Win7-VxKex-Toolkit\`), run `backup_restore_point.bat` as Administrator, then double-click `install_toolkit.bat`.
