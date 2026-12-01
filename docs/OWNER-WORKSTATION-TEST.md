# Owner workstation test

Use a Windows 11 workstation with PowerShell, Git, 64-bit Python 3.11, the x64 Microsoft Visual C++ runtime and the clinic microphone. Close other MyTranscribe windows to free their microphone and hotkeys. Keep only this guide and a blank Notepad window open for the test. Read the fictional scripts below and keep any notes and measurements free of patient or personal data.

## Set up the candidate from PowerShell

Run once. This creates a separate source checkout and a Python environment under your Windows user profile. The dependencies come from the configured Python package index. The app runs directly from source.

```powershell
$TestRoot = Join-Path $env:LOCALAPPDATA 'MyTranscribe-Owner-Test'
$Candidate = Join-Path $TestRoot 'candidate'
New-Item -ItemType Directory -Path $TestRoot -Force | Out-Null
git clone --single-branch --branch review/owner-workstation-testing https://github.com/mcgeebiosci/MyTranscribe-Medical.git $Candidate
if ($LASTEXITCODE -ne 0) { throw 'Clone failed. Check the Git error above.' }
Set-Location -LiteralPath $Candidate
git rev-parse HEAD
py -3.11 -c "import struct, sys; print(sys.version); assert struct.calcsize('P') == 8, '64-bit Python is required'"
if ($LASTEXITCODE -ne 0) { throw 'The 64-bit Python 3.11 prerequisite is missing.' }
py -3.11 -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python environment.' }
& .\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r .\requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency setup failed. Check the pip error above.' }
& .\.venv\Scripts\python.exe -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Check the dependency error above before launching.' }
& .\.venv\Scripts\python.exe -c "import ctranslate2, pyaudio; from PySide6.QtWidgets import QApplication"
if ($LASTEXITCODE -ne 0) { throw 'A native dependency could not load. Check the error above.' }
```

Compare the printed SHA with the candidate commit supplied for this test. On subsequent runs use the checkout and environment already created.

```powershell
$TestRoot = Join-Path $env:LOCALAPPDATA 'MyTranscribe-Owner-Test'
Set-Location -LiteralPath (Join-Path $TestRoot 'candidate')
.\MyTranscribe.ps1
```

Complete the setup wizard. **Traditional dictation** enables the spoken punctuation needed for this test. Choose **Copy the text when I stop** and check the microphone. If the model is missing, read the download notice. Source setup needs the cached model or the one-time download it offers. The CPU model is `small.en` (about 0.5 GB). With a supported NVIDIA card and enough memory, **Best** uses `large-v3` (about 3 GB). Budget disk space for the environment as well. Time dictation only after the app says **Ready**.

Close the application and run this in the same checkout for the forced-CPU pass.

```powershell
.\MyTranscribe.ps1 -CpuOnly
```

If PowerShell policy restricts `.ps1` scripts, open a dedicated PowerShell window and use the direct launch below. Close the window when done so its test environment variables are discarded.

```powershell
$TestRoot = Join-Path $env:LOCALAPPDATA 'MyTranscribe-Owner-Test'
Set-Location -LiteralPath (Join-Path $TestRoot 'candidate')
$env:APPDATA = Join-Path $TestRoot 'Roaming'
$env:LOCALAPPDATA = Join-Path $TestRoot 'Local'
& .\.venv\Scripts\python.exe .\src\gui_med.py

# Close MyTranscribe before the next launch.
$env:MYTRANSCRIBE_DEVICE = 'cpu'
$env:CUDA_VISIBLE_DEVICES = '-1'
& .\.venv\Scripts\python.exe .\src\gui_med.py
```

## Read two scripts

Expand the transcript with **+**. In **Options**, enable **Spoken formatting**, **Spoken punctuation**, **Medical clean-up**, **Pause-aware dictation** and **Keep microphone ready**. Leave automatic paste and typing during dictation off for timing. Use the same microphone, gain and speaking pace for each comparison. Click the on-screen Start button, wait for the green light, and click Stop immediately after the last word. Use a stopwatch from clicking Stop until the complete visible draft replaces **Finishing transcription**. After **Copied**, paste into blank Notepad and check the same text is present.

**Formatting script.** Say each word and command aloud in order. The lines are for readability.

> Blood pressure one twenty slash eighty comma temperature thirty seven point two degrees Celsius period\
> New paragraph medications colon Jardiance slash empagliflozin ten milligrams daily period\
> Concentration two point five milligrams forward slash milliliter period\
> New paragraph plan dash continue monitoring comma follow hyphen up in two weeks period\
> New line one period repeat reading period\
> New line two period review the DASH diet comma repeat in two en dash four weeks period\
> The sigmoid colon is normal period her last period was in April period

Check `120/80`, `37.2 °C`, `Jardiance/empagliflozin 10 mg daily`, `2.5 mg/mL`, `Plan — continue monitoring, follow-up`, `2–4 weeks`, two paragraph breaks and the two numbered lines. Check that **DASH diet**, **sigmoid colon** and **last period** remain words, and that spoken punctuation and layout commands appear as marks or breaks.

**Pause and timing script.** Pause silently at brackets. Aim for 45–70 seconds from Start to Stop.

> This is a fictional microphone timing test period\
> The home log [pause 1.5 seconds] includes a reading before breakfast and a reading after the evening walk period\
> The first blood pressure was one twenty slash eighty comma and the second blood pressure was one twenty four slash eighty two period\
> The record also includes three notes about walking indoors and two notes about walking outside period\
> [Pause 3 seconds] new paragraph [pause 1.5 seconds]\
> Plan colon compare the two readings with the notes in the home log period\
> Read each number slowly comma then read it again at a normal pace period\
> Check that the beginning and end of this recording match the words spoken into the microphone period\
> The final words in this test are cedar lantern [click Stop]

Check that recording continues through the pauses, the sentence starting **The home log** stays together, **Plan** starts a new paragraph, and **cedar lantern** survives Stop. Note any repeated, skipped or invented words around pauses.

## Measure and compare

1. In the default mode and then forced CPU, perform one untimed warm-up and one formatting run. Run the pause and timing script three times in each mode. If the default was already CPU, one additional forced-CPU run is enough to confirm the override.
2. Record the commit, Windows build, CPU/GPU, microphone, loaded model/device/compute type, recording length, each Stop-to-final time and median, and any formatting or pause failure. Compare the **Loaded model** line with the expected mode. Forced CPU should show `small.en` on `cpu` (`int8`). If automatic mode falls back to CPU, record it as CPU.
3. Keep the sample and microphone settings constant when comparing against the base. Flag repeatable mistakes in the formatting checkpoints, missing or duplicated speech, a frozen window, or a draft that differs from the clipboard. Repeat a paired timing run if the candidate median is both more than 0.5 seconds and more than 25% above the base median. Treat persistent slowdowns on the same hardware and engine as a finding.

For a paired comparison, run the original branch tip from a separate worktree. The launcher uses the candidate's Python environment and the same isolated test settings for both revisions, so the comparison measures the source changes with dependencies held constant. Close each copy before launching the other.

```powershell
$TestRoot = Join-Path $env:LOCALAPPDATA 'MyTranscribe-Owner-Test'
Set-Location -LiteralPath (Join-Path $TestRoot 'candidate')
$Baseline = Join-Path $TestRoot 'baseline'
git worktree add --detach $Baseline 11666fe81f527e3a61dc947134be0b0b92ccbb6b
if ($LASTEXITCODE -ne 0) { throw 'Could not create the baseline worktree.' }
.\MyTranscribe.ps1 -SourceRoot $Baseline
.\MyTranscribe.ps1 -SourceRoot $Baseline -CpuOnly
```

Run this in the original PowerShell window to inspect engine and chunk timings after closing the app. The log's chunk timings measure decoder work. Use the stopwatch measurements for Stop-to-final text.

```powershell
$LogPath = Join-Path $env:LOCALAPPDATA 'MyTranscribe-Owner-Test\Local\MyTranscribe\mytranscribe.log'
Get-Content -LiteralPath $LogPath -Tail 150 |
    Select-String -Pattern 'Engine config:|Loaded model|Warmup done|Chunk .*RTF|Copied \d+ chars|CUDA model load failed'
```

## Windows checks

- On a cold launch with an uncached model, confirm setup or the model prompt identifies the download and asks for consent before it starts. After the download and a successful dictation, close the app and restart with connectivity off if the workstation allows it. Confirm it reaches **Ready** and transcribes from the cache.
- Confirm Windows microphone permission and a green input meter with the intended microphone. Try the actual USB or Bluetooth headset if the workstation uses one. Run one synthetic dictation using the Windows F9 hold-to-talk shortcut with Notepad focused. Confirm the draft is available to paste and appears in Notepad only after pressing Ctrl+V with default copy-at-Stop settings.
- If Windows clipboard history is already enabled, open it with Win+V and verify the synthetic draft is absent from history after copying. Confirm the draft remains available to Ctrl+V.
- With Windows dark mode active, check that the app, Options, and any setup or model download dialogs are readable.
- On an NVIDIA workstation expected to use CUDA, confirm the default run reports the expected CUDA model and completes a dictation. Record the forced-CPU result separately.
