"""Deep PE Binary, Export & DLL Dependency Scanner for Windows 7 SP1 (v6.0)."""

import os
import shutil

try:
    import pefile
except ImportError:
    pefile = None

WIN7_MISSING_APIS = {
    "kernel32.dll": {
        "GetSystemTimePreciseAsFileTime", "SetDefaultDllDirectories", "AddDllDirectory",
        "RemoveDllDirectory", "SetThreadDescription", "GetThreadDescription",
        "DiscardVirtualMemory", "OfferVirtualMemory", "ReclaimVirtualMemory",
        "VirtualAlloc2", "MapViewOfFile3", "GetCurrentThreadStackLimits",
        "PrefetchVirtualMemory", "CreateFile2", "GetProcessMitigationPolicy",
        "SetProcessMitigationPolicy",
    },
    "ntdll.dll": {"NtFlushBuffersFileEx", "ZwFlushBuffersFileEx", "RtlGetVersion"},
    "bcryptprimitives.dll": {"ProcessPrng"},
    "user32.dll": {
        "SetProcessDpiAwarenessContext", "GetDpiForWindow", "GetDpiForSystem",
        "EnableNonClientDpiScaling", "AreDpiAwarenessContextsEqual",
        "AdjustWindowRectExForDpi", "GetSystemMetricsForDpi",
    },
    "shcore.dll": {"SetProcessDpiAwareness", "GetDpiForMonitor", "GetScaleFactorForMonitor"},
    "dxgi.dll": {"CreateDXGIFactory2"},
}

WIN7_MISSING_DLLS = {
    "api-ms-win-core-path-l1-1-0.dll": "Windows 8+ path API (fixed by VxKex)",
    "api-ms-win-core-synch-l1-2-0.dll": "Windows 8+ sync API (fixed by VxKex)",
    "api-ms-win-core-winrt-l1-1-0.dll": "Windows 8+ WinRT runtime (fixed by VxKex)",
    "api-ms-win-core-winrt-string-l1-1-0.dll": "Windows 8+ WinRT strings (fixed by VxKex)",
    "api-ms-win-shcore-scaling-l1-1-1.dll": "Windows 8.1+ DPI scaling (fixed by VxKex)",
    "api-ms-win-crt-runtime-l1-1-0.dll": "Universal C Runtime (install KB2999226 / VC++ AIO)",
    "api-ms-win-crt-heap-l1-1-0.dll": "Universal C Runtime (install KB2999226 / VC++ AIO)",
    "api-ms-win-crt-stdio-l1-1-0.dll": "Universal C Runtime (install KB2999226 / VC++ AIO)",
    "api-ms-win-crt-math-l1-1-0.dll": "Universal C Runtime (install KB2999226 / VC++ AIO)",
    "vcruntime140.dll": "Visual C++ 2015–2022 Runtime (install VC++ AIO)",
    "vcruntime140_1.dll": "Visual C++ 2015–2022 Runtime x64 (install VC++ AIO)",
    "msvcp140.dll": "Visual C++ 2015–2022 Runtime (install VC++ AIO)",
    "d3dcompiler_47.dll": "Direct3D Shader Compiler (install KB4019990)",
    "xinput1_4.dll": "Windows 8+ XInput (VxKex maps this to xinput1_3.dll)",
    "icu.dll": "Windows 10+ Unicode library (fixed by VxKex NEXT)",
    "shcore.dll": "Windows 8.1+ Shell Core DLL (fixed by VxKex)",
    "dcomp.dll": "Windows 8+ DirectComposition (fixed by VxKex)",
}


def get_exports(dll_path):
    """Return a set of exported symbol names from a PE DLL (used to check kxnt.dll!)."""
    exports = set()
    if pefile is None or not dll_path or not os.path.isfile(dll_path):
        return exports
    try:
        pe = pefile.PE(dll_path, fast_load=True)
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"]])
        exp_dir = getattr(pe, "DIRECTORY_ENTRY_EXPORT", None)
        if exp_dir:
            for sym in exp_dir.symbols:
                if sym.name:
                    exports.add(sym.name.decode("utf-8", errors="replace"))
        pe.close()
    except Exception:
        pass
    return exports


def _find_dll_on_system(dll_name, app_dir, is_64bit):
    if os.path.isfile(os.path.join(app_dir, dll_name)):
        return True
    win_dir = os.environ.get("SystemRoot", r"C:\Windows")
    sys_dirs = [os.path.join(win_dir, "System32")]
    if not is_64bit:
        sys_dirs.insert(0, os.path.join(win_dir, "SysWOW64"))
    for d in sys_dirs:
        if os.path.isfile(os.path.join(d, dll_name)):
            return True
    return False


def scan_binary(file_path, scan_siblings=True):
    result = {
        "path": file_path, "name": os.path.basename(file_path), "ok": True, "error": None,
        "arch": "Unknown", "is_64bit": True, "os_version": "0.0", "subsystem_version": "0.0",
        "needs_subsystem_patch": False, "missing_dlls": [], "missing_apis": [],
        "delay_missing_dlls": [], "arch_mismatches": [], "recommendations": [], "siblings_scanned": 0,
    }
    if pefile is None:
        result["ok"] = False
        result["error"] = "The 'pefile' library is not available in this build."
        return result
    if not os.path.isfile(file_path):
        result["ok"] = False
        result["error"] = "File not found: %s" % file_path
        return result

    app_dir = os.path.dirname(os.path.abspath(file_path))
    try:
        pe = pefile.PE(file_path, fast_load=False)
    except Exception as exc:
        result["ok"] = False
        result["error"] = "Could not parse PE header: %s" % exc
        return result

    try:
        machine = pe.FILE_HEADER.Machine
        is_64 = (machine == 0x8664)
        result["is_64bit"] = is_64
        result["arch"] = "64-bit (x64)" if is_64 else ("32-bit (x86)" if machine == 0x14C else hex(machine))

        opt = pe.OPTIONAL_HEADER
        os_ver = (opt.MajorOperatingSystemVersion, opt.MinorOperatingSystemVersion)
        sub_ver = (opt.MajorSubsystemVersion, opt.MinorSubsystemVersion)
        result["os_version"] = "%d.%d" % os_ver
        result["subsystem_version"] = "%d.%d" % sub_ver
        if os_ver > (6, 1) or sub_ver > (6, 1):
            result["needs_subsystem_patch"] = True

        seen_dlls, seen_apis = set(), set()

        def _inspect(directory, is_delay=False):
            if not directory:
                return
            for entry in directory:
                try:
                    raw_dll = entry.dll.decode("utf-8", errors="replace")
                except Exception:
                    continue
                low_dll = raw_dll.lower()
                if not _find_dll_on_system(raw_dll, app_dir, is_64) and low_dll not in seen_dlls:
                    seen_dlls.add(low_dll)
                    reason = WIN7_MISSING_DLLS.get(low_dll, "Missing from app folder & Windows 7 System32")
                    item = {"dll": raw_dll, "reason": reason, "delay": is_delay}
                    (result["delay_missing_dlls"] if is_delay else result["missing_dlls"]).append(item)
                known_missing = WIN7_MISSING_APIS.get(low_dll, set())
                for imp in entry.imports:
                    if not imp.name:
                        continue
                    fn = imp.name.decode("utf-8", errors="replace")
                    if fn in known_missing and (low_dll, fn) not in seen_apis:
                        seen_apis.add((low_dll, fn))
                        result["missing_apis"].append({"dll": raw_dll, "func": fn, "delay": is_delay})

        _inspect(getattr(pe, "DIRECTORY_ENTRY_IMPORT", None), False)
        _inspect(getattr(pe, "DIRECTORY_ENTRY_DELAY_IMPORT", None), True)

        if scan_siblings and os.path.isdir(app_dir):
            scanned = 0
            for fname in sorted(os.listdir(app_dir)):
                if not fname.lower().endswith(".dll") or scanned >= 40:
                    continue
                full_sib = os.path.join(app_dir, fname)
                if os.path.abspath(full_sib) == os.path.abspath(file_path):
                    continue
                scanned += 1
                try:
                    spe = pefile.PE(full_sib, fast_load=True)
                    sm = spe.FILE_HEADER.Machine
                    spe.close()
                    if sm in (0x8664, 0x14C) and sm != machine:
                        result["arch_mismatches"].append({
                            "dll": fname, "expected": result["arch"],
                            "actual": "64-bit (x64)" if sm == 0x8664 else "32-bit (x86)",
                        })
                except Exception:
                    continue
            result["siblings_scanned"] = scanned
    finally:
        try:
            pe.close()
        except Exception:
            pass

    recs = []
    if result["needs_subsystem_patch"]:
        recs.append("Locked to Windows %s+. Click '2. Unlock Win7 Header' or enable Windows 10 Mode (VxKex)." % result["subsystem_version"])
    if any(k in d["dll"].lower() for d in result["missing_dlls"] for k in ("api-ms-win-crt", "vcruntime", "msvcp140")):
        recs.append("Install Visual C++ All-in-One (2005–2022 + UCRT) from Win7 Updater or Mods Store.")
    if any("d3dcompiler_47" in d["dll"].lower() for d in result["missing_dlls"]):
        recs.append("Install KB4019990 (Direct3D Shader Compiler) from Win7 Updater.")
    if result["missing_apis"] or any(d["dll"].lower().startswith("api-ms-win-") or d["dll"].lower() in ("shcore.dll", "icu.dll", "xinput1_4.dll") for d in result["missing_dlls"]):
        recs.append("Enable Windows 10 Mode via VxKex NEXT (click '1. Enable Win10 Mode' above).")
    if result["arch_mismatches"]:
        recs.append("Architecture mismatch detected (%d sibling DLLs are wrong 32/64-bit — causes 0xc000007b!)." % len(result["arch_mismatches"]))
    if not recs:
        recs.append("No missing Windows 7 imports detected! If it still won't open, enable Windows 10 Mode (VxKex NEXT).")
    result["recommendations"] = recs
    return result


def patch_pe_subsystem_win7(file_path):
    if pefile is None:
        return False, "pefile library is unavailable."
    if not os.path.isfile(file_path):
        return False, "File not found."
    bak = file_path + ".win7bak"
    try:
        if not os.path.exists(bak):
            shutil.copy2(file_path, bak)
        pe = pefile.PE(file_path)
        pe.OPTIONAL_HEADER.MajorOperatingSystemVersion = 6
        pe.OPTIONAL_HEADER.MinorOperatingSystemVersion = 1
        pe.OPTIONAL_HEADER.MajorSubsystemVersion = 6
        pe.OPTIONAL_HEADER.MinorSubsystemVersion = 1
        pe.OPTIONAL_HEADER.CheckSum = pe.generate_checksum()
        pe.write(file_path)
        pe.close()
        return True, "Patched PE header to Windows 7 (6.1). Backup saved as %s" % os.path.basename(bak)
    except PermissionError:
        return False, "Permission denied. Close the program first or run Rabbit's Patcher as Administrator."
    except Exception as exc:
        return False, "Could not patch PE header: %s" % exc
