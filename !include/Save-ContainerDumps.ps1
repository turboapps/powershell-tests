<#
.SYNOPSIS
    Write a full memory dump of every process still running in the test's Turbo containers.

.DESCRIPTION
    util.check_running() calls this when `turbo sessions -l` still lists a session as Running
    after the app was closed. The client log only says the session never ended. These dumps
    show which process kept it alive, and what each of that process's threads was waiting on.

    A container's processes run under its VM host process, "<vm image hash>.svm", started from
    C:\ProgramData\Turbo\Containers\repo\images\. That process and every process below it in
    the tree are dumped. The VM host this script itself runs under is left out: it is
    SikuliX's own container (sikulixide), which runs this test.

    Dumps are written with MiniDumpWriteDump and MiniDumpWithFullMemory plus handle, thread,
    unloaded-module and token data. That is what WER's DumpType=2 (full) writes for the crash
    gate. They go to OutDir, which should be <Desktop>\<app>-vm-logs\hang-dumps: the CI
    harness uploads that folder with the VM logs. It is deliberately not CRASH_DUMP_DIR, whose
    *.dmp files mark the run as a crash. A process tree summary goes to processes.txt next to
    the dumps.

    Never throws. A process that cannot be opened or dumped is reported and skipped.
#>
param(
    [Parameter(Mandatory)][string]$OutDir,
    # Stop dumping when the dumps written so far reach this total. Full dumps of browser-based
    # apps run to several hundred MB per process.
    [long]$MaxTotalBytes = 6GB,
    # Stop dumping after this long, so the test still ends inside the job's time budget.
    [int]$MaxSeconds = 300
)

$ErrorActionPreference = 'Continue'

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
public static class HangDump {
    [DllImport("dbghelp.dll", SetLastError = true)]
    static extern bool MiniDumpWriteDump(IntPtr hProcess, uint processId, SafeFileHandle hFile,
        uint dumpType, IntPtr exceptionParam, IntPtr userStreamParam, IntPtr callbackParam);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
    [DllImport("kernel32.dll")]
    static extern bool CloseHandle(IntPtr h);

    // MiniDumpWithFullMemory | WithHandleData | WithUnloadedModules | WithProcessThreadData
    // | WithFullMemoryInfo | WithThreadInfo | WithTokenInformation
    const uint DumpType = 0x2 | 0x4 | 0x20 | 0x100 | 0x800 | 0x1000 | 0x40000;
    const uint Access = 0x0400 | 0x0010; // PROCESS_QUERY_INFORMATION | PROCESS_VM_READ

    // Returns null on success, else the reason.
    public static string Write(uint pid, string path) {
        IntPtr h = OpenProcess(Access, false, pid);
        if (h == IntPtr.Zero) return "OpenProcess failed, error " + Marshal.GetLastWin32Error();
        try {
            using (var fs = new System.IO.FileStream(path, System.IO.FileMode.Create,
                       System.IO.FileAccess.ReadWrite, System.IO.FileShare.None)) {
                if (!MiniDumpWriteDump(h, pid, fs.SafeFileHandle, DumpType, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero))
                    return "MiniDumpWriteDump failed, error 0x" + Marshal.GetHRForLastWin32Error().ToString("X8");
            }
            return null;
        } finally { CloseHandle(h); }
    }
}
"@

$started = Get-Date
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
$summary = New-Object System.Collections.Generic.List[string]
function Say([string]$line) { $summary.Add($line); Write-Output $line }

try {
    $all = @(Get-CimInstance Win32_Process)
    $byPid = @{}
    foreach ($p in $all) { $byPid[[uint32]$p.ProcessId] = $p }
    $children = @{}
    foreach ($p in $all) {
        $ppid = [uint32]$p.ParentProcessId
        if (-not $children.ContainsKey($ppid)) { $children[$ppid] = New-Object System.Collections.Generic.List[object] }
        $children[$ppid].Add($p)
    }

    # Our own VM host: the first *.svm above this PowerShell process. A parent id that was
    # reused by a later process would loop or lie, so the walk only accepts a parent that
    # started before its child.
    $own = $null
    $cur = $byPid[[uint32]$PID]
    for ($i = 0; $cur -and $i -lt 32; $i++) {
        if ($cur.Name -like '*.svm') { $own = [uint32]$cur.ProcessId; break }
        $parent = $byPid[[uint32]$cur.ParentProcessId]
        if (-not $parent -or $parent.CreationDate -gt $cur.CreationDate) { break }
        $cur = $parent
    }

    $hosts = @($all | Where-Object { $_.Name -like '*.svm' -and [uint32]$_.ProcessId -ne $own })
    Say ("{0:u} hang dump: {1} VM host process(es) outside this script's own container (own host: {2})" -f `
        $started.ToUniversalTime(), $hosts.Count, $(if ($own) { $own } else { 'not found' }))

    # Depth-first, so processes.txt reads as a tree and the VM host is dumped before its children.
    $targets = New-Object System.Collections.Generic.List[object]
    function Add-Tree($p, [int]$depth) {
        $targets.Add([pscustomobject]@{ Proc = $p; Depth = $depth })
        $kids = $children[[uint32]$p.ProcessId]
        if ($kids) {
            foreach ($k in ($kids | Sort-Object CreationDate)) {
                if ($k.CreationDate -ge $p.CreationDate -and [uint32]$k.ProcessId -ne [uint32]$p.ProcessId) { Add-Tree $k ($depth + 1) }
            }
        }
    }
    foreach ($h in $hosts) { Add-Tree $h 0 }

    $total = [long]0
    foreach ($t in $targets) {
        $p = $t.Proc
        $procId = [uint32]$p.ProcessId
        $window = ''
        try {
            $gp = Get-Process -Id $procId -ErrorAction Stop
            if ($gp.MainWindowHandle -ne [IntPtr]::Zero) { $window = " window='$($gp.MainWindowTitle)'" }
        } catch { }
        $cmd = "$($p.CommandLine)"
        if ($cmd.Length -gt 300) { $cmd = $cmd.Substring(0, 300) + '...' }
        $indent = '  ' * $t.Depth
        $info = "{0}{1} pid={2} ppid={3} started={4:HH:mm:ss}{5} | {6}" -f $indent, $p.Name, $procId, $p.ParentProcessId, $p.CreationDate, $window, $cmd

        $elapsed = ((Get-Date) - $started).TotalSeconds
        if ($total -ge $MaxTotalBytes) { Say "$info`n$indent  not dumped: the dumps already total $([math]::Round($total / 1MB)) MB"; continue }
        if ($elapsed -ge $MaxSeconds) { Say "$info`n$indent  not dumped: $([int]$elapsed) s budget used"; continue }

        $file = Join-Path $OutDir ("{0}.{1}.hang.dmp" -f ($p.Name -replace '[^\w.-]', '_'), $procId)
        $t0 = Get-Date
        $err = $null
        try { $err = [HangDump]::Write($procId, $file) } catch { $err = "$_" }
        if ($err) {
            Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
            Say "$info`n$indent  not dumped: $err"
        } else {
            $len = (Get-Item -LiteralPath $file).Length
            $total += $len
            Say ("{0}`n{1}  dumped: {2} ({3:N0} MB, {4:N1} s)" -f $info, $indent, (Split-Path $file -Leaf), ($len / 1MB), ((Get-Date) - $t0).TotalSeconds)
        }
    }
    Say ("hang dump: {0} process(es), {1:N0} MB written to {2} in {3:N0} s" -f `
        $targets.Count, ($total / 1MB), $OutDir, ((Get-Date) - $started).TotalSeconds)
} catch {
    Say "hang dump failed: $_"
} finally {
    try { $summary | Set-Content -LiteralPath (Join-Path $OutDir 'processes.txt') -Encoding UTF8 } catch { }
}
