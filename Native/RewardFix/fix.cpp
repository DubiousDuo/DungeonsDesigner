// RewardFix: gives a map of ours a normal end-of-level reward.
//
// Why a map of ours gets none: the game's item generator copies the level number into a settings block it reads from
// the level's objective ring, and refuses to make items for a number it does not know (found with RewardTracer,
// 2026-12-19). This dll shows it a known number instead, only while the generator runs for one of our levels.
//
// How: CustomRealms\slots.txt has lines "200=43" (our number = the number of a real mission to borrow). When the game's
// item generator (exe+0xE2F830) starts for one of our numbers, the CPU's debug registers (hardware breakpoints, no code is
// patched) stop the game at the point where it finds the ring's settings (exe+0xC28919); we write the donor's number into
// the settings (+0x104) and carry on. At the generator's end (exe+0xE39A45) the patch stops. Nothing else is touched.
//
// Safety: before arming, the bytes at those three places are compared with the ones this was made for. If the game
// was updated and they differ, nothing is armed and rewardfix.log says so. The game then behaves as without this dll.
//
// Loaded by UE4SS from Mods\RewardFix\dlls\main.dll. It is pinned in memory: UE4SS unloads a dll that has no start_mod,
// and our exception handler would then crash the game.

#include <windows.h>
#include <tlhelp32.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>

static HANDLE g_log = INVALID_HANDLE_VALUE;
static char g_dir[MAX_PATH], g_slotsFile[MAX_PATH];
static unsigned long long g_base = 0;
static unsigned long long g_armed[4] = {0, 0, 0, 0};
static volatile unsigned char g_alias[256];       // our number -> donor number (0 = not ours)
static volatile long g_inGenerator = 0;
static volatile unsigned char g_level = 0;
static volatile long g_logged = 0;

static void say(const char* fmt, ...) {
    char line[512];
    SYSTEMTIME t; GetLocalTime(&t);
    int n = snprintf(line, 64, "%02d:%02d:%02d.%03d ", t.wHour, t.wMinute, t.wSecond, t.wMilliseconds);
    va_list a; va_start(a, fmt);
    n += vsnprintf(line + n, sizeof(line) - n - 2, fmt, a);
    va_end(a);
    line[n++] = '\n';
    DWORD wrote; WriteFile(g_log, line, n, &wrote, NULL);
}

static const unsigned RVA_GENERATOR = 0xE2F830, RVA_AFTER_LOOKUP = 0xC28919, RVA_GENERATOR_END = 0xE39A45;
static const unsigned char SIG_GENERATOR[8]  = { 0x48, 0x8B, 0xC4, 0x55, 0x53, 0x56, 0x57, 0x41 };
static const unsigned char SIG_AFTER_LOOKUP[8] = { 0x48, 0x85, 0xC0, 0x74, 0x0C, 0x48, 0x8B, 0xC8 };
static const unsigned char SIG_GENERATOR_END[8] = { 0x90, 0x48, 0x63, 0x7C, 0x24, 0x30, 0x48, 0xC1 };

static bool signatureOk(unsigned rva, const unsigned char* expected) {
    __try { return memcmp((const void*)(g_base + rva), expected, 8) == 0; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}

static LONG CALLBACK onException(EXCEPTION_POINTERS* info) {
    if (info->ExceptionRecord->ExceptionCode != EXCEPTION_SINGLE_STEP) return EXCEPTION_CONTINUE_SEARCH;
    CONTEXT* ctx = info->ContextRecord;
    int slot = -1;
    for (int i = 0; i < 3; i++) if (ctx->Dr6 & (1ULL << i)) { slot = i; break; }
    if (slot < 0) return EXCEPTION_CONTINUE_SEARCH;       // not ours
    ctx->Dr6 = 0;
    ctx->EFlags |= 0x10000;                                // resume flag: run the instruction instead of stopping on it again
    if (slot == 0) {                                       // the item generator starts; r9 = the mission settings, byte 0 = level number
        __try {
            g_level = *(unsigned char*)ctx->R9;
            g_inGenerator = g_alias[g_level] ? 1 : 0;
        } __except (EXCEPTION_EXECUTE_HANDLER) { g_inGenerator = 0; }
    } else if (slot == 1) {                                // the settings lookup returned; rax = the objective ring (or 0)
        if (g_inGenerator && ctx->Rax) {
            __try {
                unsigned long long holder = *(unsigned long long*)(ctx->Rax + 0x488);
                if (holder) {
                    *(unsigned char*)(holder + 0x1C0 + 0x104) = g_alias[g_level];
                    if (InterlockedIncrement(&g_logged) <= 20) say("reward: level number %u shown as %u", g_level, g_alias[g_level]);
                }
            } __except (EXCEPTION_EXECUTE_HANDLER) {}
        }
    } else {                                               // the generator is done
        g_inGenerator = 0;
    }
    return EXCEPTION_CONTINUE_EXECUTION;
}

static void armThread(DWORD id) {
    HANDLE th = OpenThread(THREAD_SUSPEND_RESUME | THREAD_GET_CONTEXT | THREAD_SET_CONTEXT, FALSE, id);
    if (!th) return;
    if (SuspendThread(th) != (DWORD)-1) {
        CONTEXT c; memset(&c, 0, sizeof(c)); c.ContextFlags = CONTEXT_DEBUG_REGISTERS;
        if (GetThreadContext(th, &c)) {
            unsigned long long dr7 = 0;
            unsigned long long* regs[4] = { &c.Dr0, &c.Dr1, &c.Dr2, &c.Dr3 };
            for (int i = 0; i < 4; i++) {
                *regs[i] = g_armed[i];
                if (g_armed[i]) dr7 |= (1ULL << (i * 2));      // local enable; type 00 = break on execute
            }
            c.Dr7 = dr7;
            SetThreadContext(th, &c);
        }
        ResumeThread(th);
    }
    CloseHandle(th);
}

static void armAllThreads() {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
    if (snap == INVALID_HANDLE_VALUE) return;
    THREADENTRY32 e; e.dwSize = sizeof(e);
    DWORD me = GetCurrentThreadId(), pid = GetCurrentProcessId();
    if (Thread32First(snap, &e)) do {
        if (e.th32OwnerProcessID == pid && e.th32ThreadID != me) armThread(e.th32ThreadID);
    } while (Thread32Next(snap, &e));
    CloseHandle(snap);
}

static void readSlots(char* last, size_t lastSize) {
    char text[1024]; DWORD got = 0;
    HANDLE f = CreateFileA(g_slotsFile, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, 0, NULL);
    if (f != INVALID_HANDLE_VALUE) { ReadFile(f, text, sizeof(text) - 1, &got, NULL); CloseHandle(f); }
    text[got] = 0;
    if (strcmp(text, last) == 0) return;
    strcpy_s(last, lastSize, text);
    unsigned char fresh[256]; memset(fresh, 0, sizeof(fresh));
    char* ctx = NULL;
    for (char* line = strtok_s(text, "\r\n", &ctx); line; line = strtok_s(NULL, "\r\n", &ctx)) {
        int ours = 0, donor = 0;
        if (sscanf_s(line, "%d=%d", &ours, &donor) == 2 && ours >= 200 && ours <= 254 && donor >= 1 && donor <= 199) fresh[ours] = (unsigned char)donor;
    }
    for (int i = 0; i < 256; i++) g_alias[i] = fresh[i];
    say("slots read: %s", last[0] ? last : "(none)");
}

static DWORD WINAPI worker(LPVOID) {
    Sleep(8000);                                           // let the game and UE4SS finish starting
    if (!signatureOk(RVA_GENERATOR, SIG_GENERATOR) || !signatureOk(RVA_AFTER_LOOKUP, SIG_AFTER_LOOKUP) ||
        !signatureOk(RVA_GENERATOR_END, SIG_GENERATOR_END)) {
        say("NOT armed: the game's code is not what this was made for (a game update?). Rewards for our maps will not work.");
        return 0;
    }
    g_armed[0] = g_base + RVA_GENERATOR; g_armed[1] = g_base + RVA_AFTER_LOOKUP; g_armed[2] = g_base + RVA_GENERATOR_END;
    say("armed on 3 places");
    char last[1024] = "";
    for (int round = 0;; round++) {
        readSlots(last, sizeof(last));
        if (round % 5 == 0) armAllThreads();               // also threads made since
        Sleep(1000);
    }
    return 0;
}

BOOL APIENTRY DllMain(HMODULE module, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(module);
        HMODULE pinned = NULL;
        GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_PIN | GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, (LPCSTR)&DllMain, &pinned);
        GetModuleFileNameA(module, g_dir, MAX_PATH);
        char* slash = strrchr(g_dir, '\\'); if (slash) *slash = 0;       // ...\Mods\RewardFix\dlls
        char logPath[MAX_PATH];
        snprintf(logPath, MAX_PATH, "%s\\..\\rewardfix.log", g_dir);
        snprintf(g_slotsFile, MAX_PATH, "%s\\..\\..\\CustomRealms\\slots.txt", g_dir);
        g_log = CreateFileA(logPath, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_ALWAYS, 0, NULL);
        g_base = (unsigned long long)GetModuleHandleA(NULL);
        say("RewardFix loaded; game exe at 0x%llX", g_base);
        AddVectoredExceptionHandler(1, onException);
        CreateThread(NULL, 0, worker, NULL, 0, NULL);
    }
    return TRUE;
}
