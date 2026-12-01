[CmdletBinding()]
param(
    [switch]$CpuOnly,
    [string]$SourceRoot = $PSScriptRoot,
    [switch]$Trial,
    [switch]$AllowModelDownload
)

$ErrorActionPreference = 'Stop'
if ($AllowModelDownload -and -not $Trial) {
    throw '-AllowModelDownload requires -Trial.'
}
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'The source environment is missing. See docs/OWNER-WORKSTATION-TEST.md for setup.'
}

$source = (Resolve-Path -LiteralPath $SourceRoot).ProviderPath
$entryPoint = if ($Trial) { 'src/trial_runner.py' } else { 'src/gui_med.py' }
if (-not (Test-Path -LiteralPath (Join-Path $source $entryPoint) -PathType Leaf)) {
    throw "MyTranscribe entry point $entryPoint was not found in $source."
}

$testProfile = Join-Path $env:LOCALAPPDATA 'MyTranscribe-Owner-Test'
$start = New-Object System.Diagnostics.ProcessStartInfo
$start.FileName = $python
$start.Arguments = $entryPoint
if ($Trial) {
    $reports = Join-Path $testProfile 'Reports'
    $start.Arguments += " --reports-dir `"$reports`""
    if ($CpuOnly) {
        $start.Arguments += ' --cpu-only'
    }
    if ($AllowModelDownload) {
        $start.Arguments += ' --allow-model-download'
    }
}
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
