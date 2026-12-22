# PROBE ONLY - do not merge. Passive evidence for the line-44 "sign-in window
# closes itself" failure: a background poller logs Revu / msedgewebview2
# processes (pid, start, --type, exit code) and their visible window titles
# every 500 ms, and Save-BluebeamProbe copies WebView2 Crashpad reports, Revu
# logs and Application-log errors into Desktop\bluebeam_revu-steps\zz-probe so
# the CI diagnostics artifact carries them. Nothing here touches the app.

# PrepareTest wipes <Desktop>\bluebeam_revu-steps, so the probe writes to its
# own folder and Save-BluebeamProbe copies it into the steps folder at the end.
$script:ProbeDir = Join-Path ([Environment]::GetFolderPath('Desktop')) "bluebeam_revu-probe"
$script:ProbeStart = Get-Date

function Start-BluebeamProbe {
    New-Item -ItemType Directory -Force $script:ProbeDir | Out-Null
    $log = Join-Path $script:ProbeDir "poll.log"
    $script:ProbeJob = Start-Job -ArgumentList $log -ScriptBlock {
        param($log)
        Add-Type @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public static class ProbeWin {
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    public static List<string> List(HashSet<uint> pids) {
        var r = new List<string>();
        EnumWindows((h, l) => {
            uint pid; GetWindowThreadProcessId(h, out pid);
            if (pids.Contains(pid) && IsWindowVisible(h)) {
                var sb = new StringBuilder(512); GetWindowText(h, sb, 512);
                r.Add(pid + ":" + h.ToInt64().ToString("X") + ":'" + sb + "'");
            }
            return true;
        }, IntPtr.Zero);
        return r;
    }
}
"@
        function W($m) { Add-Content -Path $log -Value ("{0} {1}" -f (Get-Date -Format "HH:mm:ss.fff"), $m) }
        W "probe poller started"
        $known = @{}
        $lastWin = ""
        $end = (Get-Date).AddMinutes(20)
        while ((Get-Date) -lt $end) {
            $procs = @(Get-Process -Name Revu, msedgewebview2 -ErrorAction SilentlyContinue)
            $now = @{}
            foreach ($p in $procs) {
                $now[$p.Id] = $true
                if (-not $known.ContainsKey($p.Id)) {
                    try { $null = $p.Handle } catch {}
                    $cl = ""
                    try { $cl = (Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)" -ErrorAction Stop).CommandLine } catch {}
                    $type = if ($cl -match '--type=(\S+)') { $Matches[1] } else { "browser/main" }
                    $sub = if ($cl -match '--utility-sub-type=(\S+)') { " " + $Matches[1] } else { "" }
                    $par = ""
                    try { $par = (Get-CimInstance Win32_Process -Filter "ProcessId=$($p.Id)" -ErrorAction Stop).ParentProcessId } catch {}
                    $start = try { $p.StartTime.ToString("HH:mm:ss.fff") } catch { "?" }
                    W ("START {0} pid={1} ppid={2} started={3} type={4}{5}" -f $p.ProcessName, $p.Id, $par, $start, $type, $sub)
                    if ($p.ProcessName -eq 'msedgewebview2' -and $type -eq 'browser/main') { W ("  cmdline: " + $cl) }
                    $known[$p.Id] = $p
                }
            }
            foreach ($id in @($known.Keys)) {
                if (-not $now.ContainsKey($id)) {
                    $p = $known[$id]
                    $code = try { $p.WaitForExit(200) | Out-Null; '0x{0:X8}' -f $p.ExitCode } catch { "?" }
                    W ("EXIT {0} pid={1} exitcode={2}" -f $p.ProcessName, $id, $code)
                    $known.Remove($id)
                }
            }
            $set = New-Object 'System.Collections.Generic.HashSet[uint32]'
            foreach ($id in $now.Keys) { $null = $set.Add([uint32]$id) }
            $wins = ([ProbeWin]::List($set) | Sort-Object) -join " | "
            if ($wins -ne $lastWin) { W ("WINDOWS " + $wins); $lastWin = $wins }
            Start-Sleep -Milliseconds 500
        }
    }
}

function Save-BluebeamProbe {
    $log = Join-Path $script:ProbeDir "collect.log"
    function C($m) { Add-Content -Path $log -Value ("{0} {1}" -f (Get-Date -Format "HH:mm:ss.fff"), $m) }
    try {
        Start-Sleep -Seconds 2
        if ($script:ProbeJob) { Stop-Job $script:ProbeJob -ErrorAction SilentlyContinue; Remove-Job $script:ProbeJob -Force -ErrorAction SilentlyContinue }
        C "collect start"
        $roots = @(
            (Join-Path $env:LOCALAPPDATA "Turbo\Containers\sandboxes"),
            (Join-Path $env:LOCALAPPDATA "Turbo\Containers"),
            (Join-Path $env:LOCALAPPDATA "Bluebeam"),
            (Join-Path $env:APPDATA "Bluebeam"),
            $env:TEMP
        ) | Where-Object { Test-Path $_ } | Select-Object -Unique
        $out = Join-Path $script:ProbeDir "files"
        New-Item -ItemType Directory -Force $out | Out-Null
        $n = 0
        $seen = @{}
        foreach ($r in $roots) {
            C "scan $r"
            $files = @(Get-ChildItem -Path $r -Recurse -File -Force -ErrorAction SilentlyContinue | Where-Object {
                $_.LastWriteTime -ge $script:ProbeStart.AddMinutes(-2) -and $_.Length -lt 30MB -and (
                    ($_.FullName -match '\\Crashpad\\' ) -or
                    ($_.FullName -match 'Bluebeam' -and $_.Extension -in '.log', '.txt', '.json', '.xml') -or
                    ($_.FullName -match 'EBWebView' -and $_.Name -match '^(debug\.log|chrome_debug\.log|Local State)$') -or
                    ($_.Extension -eq '.dmp')
                ) })
            foreach ($f in $files) {
                if ($seen.ContainsKey($f.FullName)) { continue }
                $seen[$f.FullName] = $true
                $n++
                C ("FILE {0} {1} {2}" -f $f.LastWriteTime.ToString("HH:mm:ss.fff"), $f.Length, $f.FullName)
                $dst = Join-Path $out ("{0:D3}-{1}" -f $n, $f.Name)
                try {
                    $in = [System.IO.File]::Open($f.FullName, 'Open', 'Read', 'ReadWrite, Delete')
                    try { $o = [System.IO.File]::Create($dst); try { $in.CopyTo($o) } finally { $o.Dispose() } } finally { $in.Dispose() }
                } catch { C ("  copy failed: " + $_) }
                if ($n -ge 400) { break }
            }
        }
        # EBWebView folders, even without logs, show where the user data folder lives.
        foreach ($r in $roots) {
            Get-ChildItem -Path $r -Recurse -Directory -Force -Filter EBWebView -ErrorAction SilentlyContinue |
                ForEach-Object { C ("EBWEBVIEW " + $_.FullName) }
        }
        C "processes now:"
        Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -in 'Revu.exe', 'msedgewebview2.exe' } |
            ForEach-Object { C ("  {0} pid={1} ppid={2} created={3} {4}" -f $_.Name, $_.ProcessId, $_.ParentProcessId, $_.CreationDate, ($_.CommandLine -replace '^(.{0,300}).*$', '$1')) }
        C "application log since probe start:"
        Get-WinEvent -FilterHashtable @{ LogName = 'Application'; StartTime = $script:ProbeStart.AddMinutes(-2) } -ErrorAction SilentlyContinue |
            Where-Object { $_.LevelDisplayName -in 'Error', 'Warning', 'Critical' -or $_.ProviderName -match 'Error|Hang|\.NET|WER' } |
            Sort-Object TimeCreated |
            ForEach-Object { C ("  [{0}] {1} {2} {3}" -f $_.TimeCreated.ToString("HH:mm:ss.fff"), $_.ProviderName, $_.Id, (($_.Message -replace '\s+', ' ') -replace '^(.{0,1500}).*$', '$1')) }
        C "collect end ($n files)"
    } catch {
        C ("collect error: " + $_)
    }
    try {
        $dst = Join-Path ([Environment]::GetFolderPath('Desktop')) "bluebeam_revu-steps\zz-probe"
        New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
        Copy-Item -Path $script:ProbeDir -Destination $dst -Recurse -Force
    } catch {}
}
