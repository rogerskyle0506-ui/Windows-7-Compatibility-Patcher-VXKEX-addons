# Win7 Revival & VxKex Toolkit v2.0

A 100% local, ad-free, zero-telemetry Windows 7 SP1 revival and VxKex companion suite.

## What's Inside
1. **Win7RevivalHub.exe** — All-in-one 5-tab control center:
   - **Tab 1: Win7 Health & Patches** — Scans all 9 core Windows 7 prerequisites (SP1, KB4474419 SHA-2, KB3063858 `AddDllDirectory`, KB2999226 Universal CRT, KB4019990 `d3dcompiler_47.dll`, VC++ 2015–2022, .NET 4.8, TLS 1.2, and VxKex), with 1-click System Restore Point, 1-click TLS 1.2 Registry Fix, and 1-click Root Certificate Updater.
   - **Tab 2: DLL & App Scanner (Triage + Guided Fixer)** — Scans static AND delay-loaded imports plus local sibling DLLs, detects 32-bit/64-bit mismatches (`0xc000007b`), checks PE OS Subsystem version (with safe `.win7bak` 6.1 header patcher), cross-checks VxKex exports, shows step-by-step fix instructions with official links, and auto-generates C++ stub code.
   - **Tab 3: Error Code & Fix Finder** — Paste any missing DLL name, hex error code (`0xc000007b`, `0x80070643`, `0x80092026`), or popup text for offline step-by-step fixes plus targeted online search buttons.
   - **Tab 4: VxKex & Services Manager** — Manage IFEO profiles, launch stubborn Win10-blocked installers with Strong Spoof, auto-sync self-updating app folders, export/import JSON backups, and inspect or VxKex-enable third-party Windows background services.
   - **Tab 5: TLS 1.3 Sidekick** — Local multi-threaded TLS 1.3 loopback & HTTP/CONNECT proxy on `http://127.0.0.1:8899`.
2. **DllTriage.exe**, **VxKexManager.exe**, **TlsSidekick.exe** — Standalone single-file builds of each tool.
3. **stub_shim_x64.dll & stub_shim_x86.dll** — Zero-dependency Windows 7 SP1 micro-shim DLLs (including real `ProcessPrng` via `RtlGenRandom`, `GetSystemTimePreciseAsFileTime`, thread descriptions, virtual memory hints, and DPI fallbacks).
4. **Right-click "Send To -> Scan with Win7 DLL Triage"** installed automatically by `install_toolkit.bat`.

## Build & Install via GitHub Actions
1. Upload all folders and files from `win7-vxkex-toolkit-v2.zip` to your GitHub repo (`main` branch).
2. Open the **Actions** tab on GitHub and click the completed **Build Win7 Revival & VxKex Toolkit v2** run.
3. Download the **Win7-VxKex-Toolkit-v2** artifact zip.
4. Extract it anywhere on your Windows 7 PC (for example, `C:\Tools\Win7-VxKex-Toolkit\`).
5. Run `backup_restore_point.bat` as Administrator (recommended), then run `install_toolkit.bat`.
