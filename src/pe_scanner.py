import os
import shutil
import pefile
from win7_health import get_vxkex_dir
from fix_engine import FixEngine


def get_exports(dll_path):
    try:
        pe = pefile.PE(dll_path, fast_load=True)
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"]])
        exports = set()
        if hasattr(pe, "DIRECTORY_ENTRY_EXPORT"):
            for exp in pe.DIRECTORY_ENTRY_EXPORT.symbols:
                if exp.name:
                    exports.add(exp.name.decode("utf-8", errors="ignore"))
        pe.close()
        return exports
    except Exception:
        return set()


def get_pe_machine(binary_path):
    try:
        pe = pefile.PE(binary_path, fast_load=True)
        machine = pe.FILE_HEADER.Machine
        pe.close()
        return machine
    except Exception:
        return None


def load_vxkex_exports(is_64bit):
    kex_dir = get_vxkex_dir()
    if not kex_dir:
        return set(), None

    arch_sub = "Kex64" if is_64bit else "Kex86"
    search_dirs = [os.path.join(kex_dir, arch_sub), kex_dir]
    all_kex_exports = set()
    for folder in search_dirs:
        if not os.path.isdir(folder):
            continue
        for fname in os.listdir(folder):
            low = fname.lower()
            if low.endswith(".dll") and (low.startswith("kx") or low.startswith("kex")):
                all_kex_exports.update(get_exports(os.path.join(folder, fname)))
    return all_kex_exports, kex_dir


def find_dll_path(dll_name, exe_dir, sys_dir):
    for folder in (exe_dir, sys_dir):
        candidate = os.path.join(folder, dll_name)
        if os.path.isfile(candidate):
            return candidate
    return None


def patch_pe_subsystem_to_win7(exe_path):
    """
    Safely back up exe_path to .win7bak and lower MajorOperatingSystemVersion /
    MajorSubsystemVersion from 10.0 to 6.01 (Windows 7) when Win7 refuses to start it.
    """
    exe_path = os.path.abspath(exe_path)
    backup_path = exe_path + ".win7bak"
    if not os.path.isfile(backup_path):
        shutil.copy2(exe_path, backup_path)

    pe = pefile.PE(exe_path)
    oh = pe.OPTIONAL_HEADER
    old_os = (oh.MajorOperatingSystemVersion, oh.MinorOperatingSystemVersion)
    old_sub = (oh.MajorSubsystemVersion, oh.MinorSubsystemVersion)

    if old_os <= (6, 1) and old_sub <= (6, 1):
        pe.close()
        return False, f"Already Windows 7 compatible (OS {old_os[0]}.{old_os[1]}, Subsystem {old_sub[0]}.{old_sub[1]})."

    oh.MajorOperatingSystemVersion = 6
    oh.MinorOperatingSystemVersion = 1
    oh.MajorSubsystemVersion = 6
    oh.MinorSubsystemVersion = 1
    # Recalculate PE checksum if one was set
    if oh.CheckSum != 0:
        oh.CheckSum = pe.generate_checksum()
    pe.write(exe_path)
    pe.close()
    return True, (
        f"Patched PE header from OS {old_os[0]}.{old_os[1]} / Sub {old_sub[0]}.{old_sub[1]} -> 6.1 (Windows 7).\n"
        f"Original backup saved at: {backup_path}"
    )


def _scan_single_pe(binary_path, target_machine, exe_dir, sys_dir, kex_exports, export_cache):
    pe = pefile.PE(binary_path, fast_load=True)
    pe.parse_data_directories(
        directories=[
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"],
        ]
    )

    oh = pe.OPTIONAL_HEADER
    os_ver = (oh.MajorOperatingSystemVersion, oh.MinorOperatingSystemVersion)
    sub_ver = (oh.MajorSubsystemVersion, oh.MinorSubsystemVersion)

    missing_dlls = []
    arch_mismatches = []
    covered_by_vxkex = []
    still_missing = []
    delay_missing_dlls = []
    delay_still_missing = []
    ucrt_needed = False

    def inspect_import_list(import_entries, is_delay=False):
        nonlocal ucrt_needed
        for entry in import_entries:
            dll_name = entry.dll.decode("utf-8", errors="ignore")
            low = dll_name.lower()

            if low.startswith("api-ms-win-crt-"):
                ucrt_needed = True
                # Verify real ucrtbase.dll exists on Windows 7
                ucrt_path = find_dll_path("ucrtbase.dll", exe_dir, sys_dir)
                if not ucrt_path:
                    (delay_missing_dlls if is_delay else missing_dlls).append(dll_name)
                continue

            if low.startswith("api-ms-win-") or low.startswith("ext-ms-win-"):
                # Virtual API sets redirected by OS/VxKex
                continue

            dll_path = find_dll_path(dll_name, exe_dir, sys_dir)
            if not dll_path:
                (delay_missing_dlls if is_delay else missing_dlls).append(dll_name)
                continue

            # Check 32-bit vs 64-bit mismatch (0xc000007b killer!)
            dll_machine = get_pe_machine(dll_path)
            if dll_machine and dll_machine != target_machine:
                arch_mismatches.append((dll_name, dll_path, dll_machine))
                continue

            if dll_path not in export_cache:
                export_cache[dll_path] = get_exports(dll_path)
            exports = export_cache[dll_path]

            for imp in entry.imports:
                if imp.name:
                    fn = imp.name.decode("utf-8", errors="ignore")
                    if fn not in exports:
                        if fn in kex_exports:
                            covered_by_vxkex.append((dll_name, fn))
                        else:
                            (delay_still_missing if is_delay else still_missing).append((dll_name, fn))

    if hasattr(pe, "DIRECTORY_ENTRY_IMPORT"):
        inspect_import_list(pe.DIRECTORY_ENTRY_IMPORT, is_delay=False)
    if hasattr(pe, "DIRECTORY_ENTRY_DELAY_IMPORT"):
        inspect_import_list(pe.DIRECTORY_ENTRY_DELAY_IMPORT, is_delay=True)

    pe.close()
    return {
        "os_ver": os_ver,
        "sub_ver": sub_ver,
        "missing_dlls": sorted(set(missing_dlls)),
        "delay_missing_dlls": sorted(set(delay_missing_dlls)),
        "arch_mismatches": arch_mismatches,
        "covered_by_vxkex": sorted(set(covered_by_vxkex)),
        "still_missing": sorted(set(still_missing)),
        "delay_still_missing": sorted(set(delay_still_missing)),
        "ucrt_needed": ucrt_needed,
    }


def scan_binary(exe_path, scan_sibling_dlls=False, fix_engine=None):
    """Deep scan an EXE or DLL, cross-checking Win7, VxKex, and FixEngine recipes."""
    fix_engine = fix_engine or FixEngine()
    exe_path = os.path.abspath(exe_path)
    exe_dir = os.path.dirname(exe_path)

    pe = pefile.PE(exe_path, fast_load=True)
    target_machine = pe.FILE_HEADER.Machine
    is_64bit = target_machine == 0x8664
    arch_str = "64-bit (x64)" if is_64bit else ("32-bit (x86)" if target_machine == 0x014C else hex(target_machine))
    pe.close()

    windir = os.environ.get("WINDIR", r"C:\Windows")
    syswow64 = os.path.join(windir, "SysWOW64")
    system32 = os.path.join(windir, "System32")
    sys_dir = system32 if is_64bit or not os.path.isdir(syswow64) else syswow64

    kex_exports, kex_dir = load_vxkex_exports(is_64bit)
    export_cache = {}

    main_res = _scan_single_pe(exe_path, target_machine, exe_dir, sys_dir, kex_exports, export_cache)

    missing_dlls = set(main_res["missing_dlls"])
    delay_missing_dlls = set(main_res["delay_missing_dlls"])
    arch_mismatches = list(main_res["arch_mismatches"])
    covered_by_vxkex = set(main_res["covered_by_vxkex"])
    still_missing = set(main_res["still_missing"])
    delay_still_missing = set(main_res["delay_still_missing"])
    scanned_siblings = []

    if scan_sibling_dlls and os.path.isdir(exe_dir):
        for fname in sorted(os.listdir(exe_dir)):
            if not fname.lower().endswith(".dll"):
                continue
            full = os.path.join(exe_dir, fname)
            if os.path.abspath(full) == exe_path:
                continue
            sib_machine = get_pe_machine(full)
            if sib_machine != target_machine:
                continue
            try:
                sib = _scan_single_pe(full, target_machine, exe_dir, sys_dir, kex_exports, export_cache)
                scanned_siblings.append(fname)
                missing_dlls.update(sib["missing_dlls"])
                delay_missing_dlls.update(sib["delay_missing_dlls"])
                arch_mismatches.extend(sib["arch_mismatches"])
                covered_by_vxkex.update(sib["covered_by_vxkex"])
                still_missing.update(sib["still_missing"])
                delay_still_missing.update(sib["delay_still_missing"])
            except Exception:
                continue

    # Gather matched step-by-step fixes from FixEngine
    recommended_fixes = []
    seen_ids = set()

    def add_fix(entry):
        if entry and entry.get("id") not in seen_ids:
            seen_ids.add(entry.get("id"))
            recommended_fixes.append(entry)

    if main_res["os_ver"] > (6, 1) or main_res["sub_ver"] > (6, 1):
        add_fix(fix_engine.get_by_id("err_winver_blocked"))

    if arch_mismatches:
        add_fix(fix_engine.get_by_id("err_0xc000007b"))

    for d in sorted(missing_dlls | delay_missing_dlls):
        for f in fix_engine.match_dll(d):
            add_fix(f)

    for d, fn in sorted(still_missing | delay_still_missing):
        for f in fix_engine.match_function(d, fn):
            add_fix(f)

    return {
        "exe_path": exe_path,
        "exe_name": os.path.basename(exe_path),
        "arch": arch_str,
        "is_64bit": is_64bit,
        "sys_dir": sys_dir,
        "kex_dir": kex_dir,
        "kex_export_count": len(kex_exports),
        "os_ver": main_res["os_ver"],
        "sub_ver": main_res["sub_ver"],
        "needs_pe_patch": (main_res["os_ver"] > (6, 1) or main_res["sub_ver"] > (6, 1)),
        "scanned_siblings": scanned_siblings,
        "missing_dlls": sorted(missing_dlls),
        "delay_missing_dlls": sorted(delay_missing_dlls),
        "arch_mismatches": arch_mismatches,
        "covered_by_vxkex": sorted(covered_by_vxkex),
        "still_missing": sorted(still_missing),
        "delay_still_missing": sorted(delay_still_missing),
        "recommended_fixes": recommended_fixes,
    }


def format_scan_report(result):
    lines = []
    lines.append(f"=== Deep DLL Triage Report: {result['exe_name']} ===")
    lines.append(f"Full Path       : {result['exe_path']}")
    lines.append(f"Architecture    : {result['arch']}")
    lines.append(
        f"PE Header Ver   : OS {result['os_ver'][0]}.{result['os_ver'][1]} / "
        f"Subsystem {result['sub_ver'][0]}.{result['sub_ver'][1]}"
        + ("  [!! TOO HIGH FOR WIN7 — Patch to 6.1 !!]" if result["needs_pe_patch"] else "  [OK for Win7]")
    )
    lines.append(f"System Folder   : {result['sys_dir']}")
    if result["kex_dir"]:
        lines.append(f"VxKex Detected  : {result['kex_dir']} ({result['kex_export_count']} shimmed exports)")
    else:
        lines.append("VxKex Detected  : Not found in registry")
    if result["scanned_siblings"]:
        lines.append(f"Sibling DLLs    : Scanned {len(result['scanned_siblings'])} local DLLs in app folder")
    lines.append("")

    if result["arch_mismatches"]:
        lines.append(f"[!!] 32-BIT / 64-BIT MISMATCHES (Causes 0xc000007b!) ({len(result['arch_mismatches'])}):")
        for d, p, mach in result["arch_mismatches"]:
            m_str = "64-bit" if mach == 0x8664 else "32-bit"
            lines.append(f"    [MISMATCH] {d} is {m_str} at {p}")
        lines.append("")

    lines.append(f"[1] Missing Static DLLs ({len(result['missing_dlls'])}):")
    for d in result["missing_dlls"] or ["(None)"]:
        lines.append(f"    {'[X] ' if result['missing_dlls'] else ''}{d}")

    if result["delay_missing_dlls"]:
        lines.append(f"\n[1b] Missing Delay-Loaded DLLs ({len(result['delay_missing_dlls'])}):")
        for d in result["delay_missing_dlls"]:
            lines.append(f"    [?] {d} (loaded after startup)")

    lines.append(f"\n[2] Missing on Win7, ALREADY Shimmed by VxKex ({len(result['covered_by_vxkex'])}):")
    if result["covered_by_vxkex"]:
        for d, fn in result["covered_by_vxkex"]:
            lines.append(f"    [OK] {d} -> {fn}")
    else:
        lines.append("    (None)")

    lines.append(f"\n[3] STILL MISSING Static Functions ({len(result['still_missing'])}):")
    if result["still_missing"]:
        for d, fn in result["still_missing"]:
            lines.append(f"    [!] {d} -> {fn}")
    else:
        lines.append("    None! Static imports look clean.")

    if result["delay_still_missing"]:
        lines.append(f"\n[3b] STILL MISSING Delay-Load Functions ({len(result['delay_still_missing'])}):")
        for d, fn in result["delay_still_missing"]:
            lines.append(f"    [!] {d} -> {fn} (delay-loaded)")

    if result["recommended_fixes"]:
        lines.append("\n" + "=" * 68)
        lines.append(f"GUIDED STEP-BY-STEP FIXES ({len(result['recommended_fixes'])} matched):")
        lines.append("=" * 68)
        for fix in result["recommended_fixes"]:
            lines.append("")
            lines.append(FixEngine.format_entry_text(fix))

    return "\n".join(lines)
