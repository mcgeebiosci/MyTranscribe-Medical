[CmdletBinding()]
param(
    [switch]$CpuOnly,
    [string]$SourceRoot = $PSScriptRoot
)

$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'The source environment is missing. See docs/OWNER-WORKSTATION-TEST.md for setup.'
}

$source = (Resolve-Path -LiteralPath $SourceRoot).ProviderPath
if (-not (Test-Path -LiteralPath (Join-Path $source 'src\gui_med.py') -PathType Leaf)) {
    throw "MyTranscribe source was not found in $source."
}

$testProfile = Join-Path $env:LOCALAPPDATA 'MyTranscribe-Owner-Test'
$start = New-Object System.Diagnostics.ProcessStartInfo
$start.FileName = $python
$start.Arguments = 'src/gui_med.py'
$start.WorkingDirectory = $source
$start.UseShellExecute = $false
# The installed app's settings and logs belong to the clinic profile.
$start.EnvironmentVariables['APPDATA'] = Join-Path $testProfile 'Roaming'
$start.EnvironmentVariables['LOCALAPPDATA'] = Join-Path $testProfile 'Local'
if ($CpuOnly) {
    $start.EnvironmentVariables['MYTRANSCRIBE_DEVICE'] = 'cpu'
    $start.EnvironmentVariables['CUDA_VISIBLE_DEVICES'] = '-1'
}

$process = [System.Diagnostics.Process]::Start($start)
try {
    $process.WaitForExit()
    if ($process.ExitCode -ne 0) {
        throw "MyTranscribe exited with code $($process.ExitCode)."
    }
} finally {
    $process.Dispose()
}
