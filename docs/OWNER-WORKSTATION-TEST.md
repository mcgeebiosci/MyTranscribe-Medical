# Owner workstation test

Use a Windows 11 workstation with PowerShell, Git, 64-bit Python 3.11, the x64 Microsoft Visual C++ runtime and the intended microphone. Close other MyTranscribe windows to free the microphone. Read only the fictional passages shown by the trial.

## Run the guided trial

From the trial checkout, run this after [source setup](#set-up-the-candidate-from-powershell).

```powershell
.\MyTranscribe.ps1 -Trial
```

Wait for **Read now**, then read the displayed passage aloud and pause where indicated. Stay quiet when prompted and after the last word. The trial starts and stops recording automatically and advances to the next passage. It uses your existing test profile's microphone selection and gain, or the Windows default microphone on a fresh setup.

The default pass runs one warm-up, one formatting reading and three repeats of the pause-and-timing reading. The trial repeats that set with forced CPU unless the default pass already used the same CPU model and configuration. In that case it runs one forced-CPU timing reading to confirm the override. For a CPU-only trial, use `.\MyTranscribe.ps1 -Trial -CpuOnly`.

The normal trial uses cached models. If a required model is missing and you agree to download it, close the trial and launch again with `.\MyTranscribe.ps1 -Trial -AllowModelDownload`. You can combine that option with `-CpuOnly`. One download is about 0.5 GB for `small.en` or about 3 GB for `large-v3`.

The trial measures latency both from automatic Stop and from the estimated end of speech. Stop-to-final includes the app's post-roll and excludes the silence before Stop. It verifies copy by replacing the current Windows clipboard contents with the synthetic draft. The reports record the copy result, timing and formatting checks. The draft can remain on the clipboard after the trial.

The results appear in the trial window. Each run also writes `summary.md`, `measurements.csv` and `report.json` under `%LOCALAPPDATA%\MyTranscribe-Owner-Test\Reports`. Choose **Open report folder** to find the saved files. The trial processes audio and transcript text in memory.

If PowerShell policy restricts scripts, launch the same trial directly from the checkout.

```powershell
$TestRoot = Join-Path $env:LOCALAPPDATA 'MyTranscribe-Owner-Test'
& .\.venv\Scripts\python.exe .\src\trial_runner.py --reports-dir (Join-Path $TestRoot 'Reports')
```

Add `--cpu-only` for CPU-only operation or `--allow-model-download` to approve a missing model download.

## Set up the candidate from PowerShell

Use an existing checkout of `review/automated-workstation-trial` with its Python environment, or create a separate checkout and environment once. The dependencies come from the configured Python package index.

```powershell
$TestRoot = Join-Path $env:LOCALAPPDATA 'MyTranscribe-Owner-Test'
$Candidate = Join-Path $TestRoot 'automated-trial'
New-Item -ItemType Directory -Path $TestRoot -Force | Out-Null
git clone --single-branch --branch review/automated-workstation-trial https://github.com/mcgeebiosci/MyTranscribe-Medical.git $Candidate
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

Compare the printed SHA with the commit supplied for the trial. On subsequent runs use the same checkout and environment. If the earlier owner test checkout is clean, you can switch it to the trial branch and reuse its `.venv`. Run this from that checkout if you have not yet created a local trial branch.

```powershell
$Changes = git status --porcelain
if ($LASTEXITCODE -ne 0 -or $Changes) { throw 'Use a clean MyTranscribe checkout or set up a separate copy.' }
git fetch origin review/automated-workstation-trial
if ($LASTEXITCODE -ne 0) { throw 'Could not fetch the trial branch.' }
git switch -c review/automated-workstation-trial FETCH_HEAD
if ($LASTEXITCODE -ne 0) { throw 'Could not switch to the trial branch.' }
git rev-parse HEAD
```

## Optional manual comparison

Use these steps for a manual comparison or to check the Windows behavior listed below. For copy and paste, open a blank Notepad window. From the trial checkout run the normal app.

```powershell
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
$env:APPDATA = Join-Path $TestRoot 'Roaming'
$env:LOCALAPPDATA = Join-Path $TestRoot 'Local'
& .\.venv\Scripts\python.exe .\src\gui_med.py

# Close MyTranscribe before the next launch.
$env:MYTRANSCRIBE_DEVICE = 'cpu'
$env:CUDA_VISIBLE_DEVICES = '-1'
& .\.venv\Scripts\python.exe .\src\gui_med.py
```

### Read two scripts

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

### Measure and compare

1. In the default mode and then forced CPU, perform one untimed warm-up and one formatting run. Run the pause and timing script three times in each mode. If the default was already CPU, one additional forced-CPU run is enough to confirm the override.
2. Record the commit, Windows build, CPU/GPU, microphone, loaded model/device/compute type, recording length, each Stop-to-final time and median, and any formatting or pause failure. Compare the **Loaded model** line with the expected mode. Forced CPU should show `small.en` on `cpu` (`int8`). If automatic mode falls back to CPU, record it as CPU.
3. Keep the sample and microphone settings constant when comparing against the base. Flag repeatable mistakes in the formatting checkpoints, missing or duplicated speech, a frozen window, or a draft that differs from the clipboard. Repeat a paired timing run if the candidate median is both more than 0.5 seconds and more than 25% above the base median. Treat persistent slowdowns on the same hardware and engine as a finding.

For a paired comparison, run the original branch tip from a separate worktree. The launcher uses the candidate's Python environment and the same isolated test settings for both revisions, so the comparison measures the source changes with dependencies held constant. Close each copy before launching the other.

```powershell
$TestRoot = Join-Path $env:LOCALAPPDATA 'MyTranscribe-Owner-Test'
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

## Separate Windows checks

- Run the trial on the clinic workstation to check PowerShell launch, capture through the intended microphone and CPU or CUDA timings. On an NVIDIA workstation, confirm the default run reports the expected CUDA model and that forced CPU reports `small.en` on `cpu` with `int8`.
- In the normal app, confirm microphone permission and a green input meter. Try the actual USB or Bluetooth headset if the workstation uses one. Make one synthetic dictation using F9 with blank Notepad focused. With the default copy-at-Stop setting, verify that pasting with Ctrl+V is what puts the draft into Notepad.
- If Windows clipboard history is enabled, verify with Win+V that the synthetic draft is absent from history and confirm it is still available to Ctrl+V.
- In the normal app on a cold launch with an uncached model, confirm the setup or download prompt identifies the download and asks for consent. After download, restart offline if the workstation allows it and confirm it transcribes from cache. Check the trial window, app, Options and download dialogs for readability in Windows dark mode.
