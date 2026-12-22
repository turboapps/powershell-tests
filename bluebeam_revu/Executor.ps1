param (
        [string]$extra,
        [string]$localLogsDir
    )

$IncludePath = Join-Path -Path $PSScriptRoot -ChildPath "..\!include\Test.ps1"
. $IncludePath

$image = "bluebeam/revu"
$using = "turbobuild/isolate-edge-wc,microsoft/edgewebview2"
$isolate = "merge-user"

# PROBE ONLY (probe-bluebeam-signin-close): passive process/window/crashpad evidence.
. (Join-Path $PSScriptRoot "probe.ps1")
Start-BluebeamProbe

StandardTest -image $image -using $using -isolate $isolate -extra $extra -localLogsDir $localLogsDir

Save-BluebeamProbe