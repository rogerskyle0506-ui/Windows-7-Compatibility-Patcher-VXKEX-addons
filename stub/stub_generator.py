"""Generate safe C++ Win7 micro-shim stub snippets from missing API function lists."""


def generate_cpp_stubs(missing_pairs):
    """
    missing_pairs: list of (dll_name, func_name) tuples.
    Returns ready-to-paste C++ code for stub/stub_shim.cpp.
    """
    unique_funcs = []
    seen = set()
    for dll_name, fn in missing_pairs:
        if fn not in seen:
            seen.add(fn)
            unique_funcs.append((dll_name, fn))

    if not unique_funcs:
        return "// No missing functions provided.\n"

    lines = [
        "// === Auto-generated Win7 Micro-Shim Stubs ===",
        '// Paste inside extern "C" { ... } in stub/stub_shim.cpp',
        "// IMPORTANT: Check exact parameter count on Microsoft Learn for 32-bit (x86) stdcall!",
        "",
    ]
    for dll_name, fn in unique_funcs:
        lines.append(f"// Requested from: {dll_name}")
        lines.append(f"__declspec(dllexport) HRESULT WINAPI {fn}(void* arg1, void* arg2) {{")
        lines.append("    (void)arg1; (void)arg2;")
        lines.append("    return E_NOTIMPL; // Safe fallback — switch to S_OK or FALSE if required")
        lines.append("}")
        lines.append("")
    return "\n".join(lines)
