// Win7 Revival Micro-Shim Stub DLL v2.0
// Targets Windows 7 SP1 (_WIN32_WINNT=0x0601), statically linked CRT (/MT).
// Includes working Windows 7 fallbacks for high-demand Win10/11 APIs:
//   - ProcessPrng (backed by real advapi32!SystemFunction036 / RtlGenRandom!)
//   - GetSystemTimePreciseAsFileTime (backed by GetSystemTimeAsFileTime)
//   - SetThreadDescription / GetThreadDescription
//   - DiscardVirtualMemory / OfferVirtualMemory / ReclaimVirtualMemory
//   - IsEnclaveTypeSupported
//   - GetDpiForWindow / GetDpiForSystem / SetProcessDpiAwarenessContext
//   - NtFlushBuffersFileEx / ZwFlushBuffersFileEx (backed by Win7 ntdll!NtFlushBuffersFile)
//
// Add any extra functions from DllTriage's "Generate C++ Stub Code" button
// inside extern "C" { ... }, push to GitHub, and download the rebuilt DLLs.

#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#include <windows.h>

#ifdef _M_IX86
#pragma comment(linker, "/EXPORT:ProcessPrng=_ProcessPrng@8")
#pragma comment(linker, "/EXPORT:GetSystemTimePreciseAsFileTime=_GetSystemTimePreciseAsFileTime@4")
#pragma comment(linker, "/EXPORT:IsEnclaveTypeSupported=_IsEnclaveTypeSupported@4")
#pragma comment(linker, "/EXPORT:SetThreadDescription=_SetThreadDescription@8")
#pragma comment(linker, "/EXPORT:GetThreadDescription=_GetThreadDescription@8")
#pragma comment(linker, "/EXPORT:DiscardVirtualMemory=_DiscardVirtualMemory@8")
#pragma comment(linker, "/EXPORT:OfferVirtualMemory=_OfferVirtualMemory@12")
#pragma comment(linker, "/EXPORT:ReclaimVirtualMemory=_ReclaimVirtualMemory@8")
#pragma comment(linker, "/EXPORT:GetDpiForWindow=_GetDpiForWindow@4")
#pragma comment(linker, "/EXPORT:GetDpiForSystem=_GetDpiForSystem@0")
#pragma comment(linker, "/EXPORT:SetProcessDpiAwarenessContext=_SetProcessDpiAwarenessContext@4")
#pragma comment(linker, "/EXPORT:NtFlushBuffersFileEx=_NtFlushBuffersFileEx@20")
#pragma comment(linker, "/EXPORT:ZwFlushBuffersFileEx=_ZwFlushBuffersFileEx@20")
#endif

typedef BOOLEAN (WINAPI *PFN_RtlGenRandom)(PVOID RandomBuffer, ULONG RandomBufferLength);

extern "C" {

// Real cryptographic random fallback for Rust / Go / Node.js / Electron apps
__declspec(dllexport) BOOL WINAPI ProcessPrng(PBYTE pbData, SIZE_T cbData) {
    if (!pbData && cbData > 0) {
        return FALSE;
    }
    if (cbData == 0) {
        return TRUE;
    }
    static PFN_RtlGenRandom pRtlGenRandom = NULL;
    if (!pRtlGenRandom) {
        HMODULE hAdv = LoadLibraryA("advapi32.dll");
        if (hAdv) {
            pRtlGenRandom = (PFN_RtlGenRandom)GetProcAddress(hAdv, "SystemFunction036");
        }
    }
    if (!pRtlGenRandom) {
        return FALSE;
    }
    SIZE_T offset = 0;
    while (offset < cbData) {
        ULONG chunk = (cbData - offset > 0x7FFFFFFFUL) ? 0x7FFFFFFFUL : (ULONG)(cbData - offset);
        if (!pRtlGenRandom(pbData + offset, chunk)) {
            return FALSE;
        }
        offset += chunk;
    }
    return TRUE;
}

// Clean fallback to Windows 7 system time
__declspec(dllexport) VOID WINAPI GetSystemTimePreciseAsFileTime(LPFILETIME lpSystemTimeAsFileTime) {
    if (lpSystemTimeAsFileTime) {
        GetSystemTimeAsFileTime(lpSystemTimeAsFileTime);
    }
}

// Report enclave features cleanly as unsupported on Windows 7
__declspec(dllexport) BOOL WINAPI IsEnclaveTypeSupported(DWORD flEnclaveType) {
    (void)flEnclaveType;
    return FALSE;
}

// No-op thread naming stubs (Win10 1607+)
__declspec(dllexport) HRESULT WINAPI SetThreadDescription(HANDLE hThread, PCWSTR lpThreadDescription) {
    (void)hThread;
    (void)lpThreadDescription;
    return S_OK;
}

__declspec(dllexport) HRESULT WINAPI GetThreadDescription(HANDLE hThread, PWSTR *ppszThreadDescription) {
    (void)hThread;
    if (!ppszThreadDescription) {
        return E_INVALIDARG;
    }
    *ppszThreadDescription = (PWSTR)LocalAlloc(LMEM_ZEROINIT, sizeof(WCHAR));
    return *ppszThreadDescription ? S_OK : E_OUTOFMEMORY;
}

// Safe memory hint stubs (Win8.1/10+)
__declspec(dllexport) DWORD WINAPI DiscardVirtualMemory(PVOID VirtualAddress, SIZE_T Size) {
    (void)VirtualAddress;
    (void)Size;
    return ERROR_SUCCESS;
}

__declspec(dllexport) DWORD WINAPI OfferVirtualMemory(PVOID VirtualAddress, SIZE_T Size, DWORD Priority) {
    (void)VirtualAddress;
    (void)Size;
    (void)Priority;
    return ERROR_SUCCESS;
}

__declspec(dllexport) DWORD WINAPI ReclaimVirtualMemory(LPCVOID VirtualAddress, SIZE_T Size) {
    (void)VirtualAddress;
    (void)Size;
    return ERROR_SUCCESS;
}

// DPI scaling fallbacks (returns standard 96 DPI cleanly)
__declspec(dllexport) UINT WINAPI GetDpiForWindow(HWND hwnd) {
    (void)hwnd;
    return 96;
}

__declspec(dllexport) UINT WINAPI GetDpiForSystem(VOID) {
    return 96;
}

__declspec(dllexport) BOOL WINAPI SetProcessDpiAwarenessContext(HANDLE value) {
    (void)value;
    return TRUE;
}

// Safe Win7 fallback for NtFlushBuffersFileEx / ZwFlushBuffersFileEx (Win8+ API used by Epic Games Launcher & Chromium)
typedef LONG NTSTATUS_T;
typedef struct _WIN7_IO_STATUS_BLOCK {
    union {
        NTSTATUS_T Status;
        PVOID Pointer;
    };
    ULONG_PTR Information;
} WIN7_IO_STATUS_BLOCK, *PWIN7_IO_STATUS_BLOCK;

typedef NTSTATUS_T (WINAPI *PFN_NtFlushBuffersFile)(HANDLE FileHandle, PWIN7_IO_STATUS_BLOCK IoStatusBlock);

__declspec(dllexport) NTSTATUS_T WINAPI NtFlushBuffersFileEx(
    HANDLE FileHandle,
    ULONG Flags,
    PVOID Parameters,
    ULONG ParametersSize,
    PWIN7_IO_STATUS_BLOCK IoStatusBlock
) {
    (void)Flags;
    (void)Parameters;
    (void)ParametersSize;
    static PFN_NtFlushBuffersFile pNtFlushBuffersFile = NULL;
    if (!pNtFlushBuffersFile) {
        HMODULE hNt = GetModuleHandleA("ntdll.dll");
        if (hNt) {
            pNtFlushBuffersFile = (PFN_NtFlushBuffersFile)GetProcAddress(hNt, "NtFlushBuffersFile");
        }
    }
    if (!pNtFlushBuffersFile) {
        return (NTSTATUS_T)0xC0000002L; // STATUS_NOT_IMPLEMENTED
    }
    return pNtFlushBuffersFile(FileHandle, IoStatusBlock);
}

__declspec(dllexport) NTSTATUS_T WINAPI ZwFlushBuffersFileEx(
    HANDLE FileHandle,
    ULONG Flags,
    PVOID Parameters,
    ULONG ParametersSize,
    PWIN7_IO_STATUS_BLOCK IoStatusBlock
) {
    return NtFlushBuffersFileEx(FileHandle, Flags, Parameters, ParametersSize, IoStatusBlock);
}

} // extern "C"

BOOL APIENTRY DllMain(HMODULE hModule, DWORD ul_reason_for_call, LPVOID lpReserved) {
    (void)hModule;
    (void)ul_reason_for_call;
    (void)lpReserved;
    return TRUE;
}
