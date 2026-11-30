# MyTranscribe Medical: benchmark scorecard

**Open-source, offline medical dictation with word error rates similar to or better than
commercial-grade medical dictation in our testing**, and ahead of every other open speech
model we tried, on real clinicians, on the developer's own voice, and on hundreds of synthetic
recordings in difficult conditions.

MyTranscribe accuracy figures use Whisper large-v3 running on the user's own PC unless a
row specifies another configuration. The tests use pause-aware dictation, medical clean-up
and spoken punctuation where speakers dictate the marks. The website playback compares
the GPU and CPU configurations separately. Measured in November 2026.

## At a glance

| | |
|---|---|
| **2.1%** | word errors, developer reading invented consult letters with every mark dictated |
| **7.2%** | word errors on real clinicians' dictation it was never tuned on (Corti Med-Dictate) |
| **24 / 24** | drug names right on the developer's reading; **15 / 15** doses |
| **86%** | clinical terms right across 462 synthetic recordings, 28 voices, six recording conditions |
| **92%** | clinical terms right over telephone-quality audio |
| **0.8 s** | median wait from Stop to finished text in the live app (graphics card) |
| **0** | bytes of audio or text sent anywhere |

Images of these results for sharing are in [images/](images/). To redraw them after changing
a figure here, and for the rules they follow, see [images/README.md](https://github.com/seanmichaelmcgee/MyTranscribe/blob/v2026.11.22/docs/images/README.md).

## Head to head: the same audio through every system

![Head to head](images/head_to_head.png)

Word error rate. Each system got the same recordings; the best result in each row is in bold.

| Test set | **MyTranscribe Medical** (Whisper large-v3 + pipeline) | MedASR (Google) | Parakeet TDT 0.6B v2 (NVIDIA) | Canary 1B v2 (NVIDIA) | Commercial medical dictation |
|---|---|---|---|---|---|
| **Real clinicians**: [Corti Med-Dictate](https://huggingface.co/datasets/corti/med-dictate), English, 23 notes, every mark dictated | 7.18% | 8.90% | 12.16% | 12.29% | **6.04%** |
| **Developer's voice, held out** from all tuning (23 recordings) | **3.32%** | 7.23% | 6.86% | 6.93% | 5.73% |
| **Developer reading invented letters** and messages, every mark dictated (26 items) | **2.08%** | 5.83% | not run | not run | 4.83% |
| Developer's voice, development set used for tuning (24 recordings) | **10.48%** | 13.33% | 12.91% | 13.12% | not run |
| Compute for 66 minutes of audio (RTX 4070 Ti SUPER) | 209 s | 20 s | 32 s | 99 s | cloud |

- **MyTranscribe is the most accurate open system on every set**, and beats the commercial
  system on the developer's voice by a wide margin (2.1% vs 4.8%, 3.3% vs 5.7%).
- **On other clinicians' voices it is within about one point of the commercial system**
  (7.2% vs 6.0%), with no tuning to those speakers. On all 24 Corti notes: 7.01%.
- **MedASR** is ten times faster and good on drug names, but loses people's names, dates of birth
  and the first words of a note. **Parakeet** and **Canary** have no medical vocabulary and miss
  drug and clinical terms.
- The developer's development set is harder (two scripts were read inconsistently), which is
  why every system scores higher on it; compare across a row, not down a column.

## What the pipeline adds to the open model

The same Whisper large-v3 model files, first exactly as they come (faster-whisper's own
defaults: no prompt, its own 30 s windows, previous text carried forward), then with the app's
steps added one at a time:

![What the app adds to Whisper](images/steps.png)

| Step | Real clinicians (Corti, 24 notes) | Developer's voice, held out (23) |
|---|---|---|
| Whisper large-v3 as it comes | 44.89% | 13.87% |
| + spoken punctuation and commands turned into marks and layout | 14.20% | 5.88% |
| + medical clean-up (readings, units, spoken numbers, drug names) | 12.25% | 3.92% |
| + the app's recognition: medical prompt, pause-aware windows, term correction (**the full build**) | **7.01%** | **2.86%** |

- **Half the errors of Whisper used sensibly.** Against off-the-shelf Whisper with only the
  dictated marks converted, which any dictation tool would need, the full build makes about
  half the word errors on both sets (14.2% → 7.0%, 5.9% → 2.9%).
- The first row is mostly the dictated words "period", "comma", "new paragraph" left in the text.
  It also includes a known Whisper failure: on one Corti note it repeated a sentence 13 times
  (121 extra words). The app's own windows and settings prevent that.
- Layout (paragraphs, lists) on the held-out recordings: 0 / 12 as it comes, 12 / 12 with the
  commands step.
- Compute for Corti's 66 minutes: 334 s as it comes, 209 s for the full build (RTX 4070 Ti SUPER).
- Measured 2026-11-17 with `scripts/untouched_whisper.py`; the text steps were applied to the
  same raw text, and the full build's Corti text is the saved November 15 run, scored again
  beside it with the same frozen scorer. This was one further Corti run, evaluation only.

## Drug names, doses and clinical terms

| | MyTranscribe Medical | MedASR | Commercial |
|---|---|---|---|
| Drug names right, developer's reading (24) | **24** | **24** | 23 |
| Doses right, developer's reading (15) | **15** | 14 | 14 |
| Drug names found, Modulate synthetic test split (924 mentions) | **88%** (73% before drug-name correction) | 67% | not run |

Drug-name correction only ever writes a real, approved drug name (2,364 from the FDA Orange
Book and RxNorm), and only where a drug belongs (before a dose, in a medication list). Of 204
changes on the Modulate test split, 193 were right; the 11 wrong ones turned a garbled word
into a different real drug, so drug names must still be checked, as with any dictation.

**Classical terms (2026-11-20).** These are eponymous signs, tests, syndromes and fractures,
plus organisms, scores and drugs. About 350 terms in 47 short fictional notes were read by 4
OpenAI voices (`validation/term_set_en_v1.txt`, `scripts/term_bench.py`), and the app's own
pipeline wrote them.

| Terms right (1,376) | large-v3 (graphics card) | small.en (processor) |
|---|---|---|
| As the app was | 77.7% | 63.7% |
| With classical-term fixes | **93.0%** | **86.8%** |
| Held-out half only | 84.7% → **95.7%** | 69.3% → **88.2%** |

- **What fails:** most misses were near spellings ("Phelan's test", "Hoffman sign"). Some were
  ordinary words ("centaur score", "our rods", "charcoal foot").
- **The fix:** `src/classical_terms.py` fixes the words before a term's last word ("sign",
  "syndrome", "score") from a list of 552 terms, by spelling and sound.
- **How it was tuned:** on the other half of the notes. It changed nothing in the owner's 47
  recordings, the 960 synthetic letters or the 124 saved validation readings.
- **Where it is on:** on the processor. On a graphics card, only once the owner approves.
- **Limit:** synthetic voices are clearer than real dictation, so these figures overstate both
  models.

## Many voices, difficult audio

[Modulate synthetic medical dictation](https://huggingface.co/datasets/modulate/synthetic-medical-dictation)
(CC BY 4.0): 77 test notes read by 28 computer voices in six recording conditions, 462
recordings, 5.6 hours. Score: share of 9,366 clinical terms (drugs, doses, lab values,
findings, names, dates of birth, chart numbers) written correctly.

![Clinical terms right by recording condition](images/difficult_audio.png)

| Condition | **MyTranscribe Medical** | Plain Whisper pipeline | MedASR |
|---|---|---|---|
| All recordings | **86.1%** | 80.8% | 58.2% |
| Clean | **91.5%** | 85.6% | 70.0% |
| Telephone | **91.9%** | 86.6% | 70.7% |
| Low-bitrate MP3 | **91.7%** | 85.6% | 69.3% |
| Fast speech | **90.2%** | 84.7% | 69.4% |
| Busy ward | **81.3%** | 76.4% | 41.4% |
| Fast + ward + MP3 together | **69.7%** | 65.9% | 28.2% |
| Dates of birth | **83.1%** | 0.0% | 0.9% |
| Chart numbers | **91.3%** | 83.3% | 5.6% |
| Doses / lab values | **98.8% / 98.2%** | 98.5% / 96.9% | 87.3% / 87.2% |

## Dictation that works like dictation

| Developer's held-out recordings (23) | Plain pipeline | **MyTranscribe Medical** |
|---|---|---|
| Spoken commands found (new paragraph, new line, quotes, numbered items) | 54 / 56 | **56 / 56** |
| Layout right (paragraphs, lists) | 11 / 12 | **12 / 12** |
| Last word kept when Stop comes 0.15 s early | 2 / 23 | **18 / 23** |
| Sentence breaks wrongly put at a 1.5 s thinking pause | 6 | **2** |

**Live app**, recordings played in real time into the running window: 3.01% word errors,
56 / 56 commands, 12 / 12 layouts, text **0.8 s** after Stop (median; 1.8 s at most).

## Typing as you dictate

Text pasted at the cursor while you keep talking, against the text copied at Stop, on the
developer's 54 recordings with a script (2,855 words):

| | Copied at Stop | Typed as you dictate |
|---|---|---|
| Word errors | 2.35% | 2.91% |
| Layout right (paragraphs, lists) | 24 / 24 | 24 / 24 |
| New text appears | at Stop | about every 6 s |
| Typed text identical to the copied text | | 54 of 54 recordings |

Details: [optimization/2026-11-17-live-insert.md](https://github.com/seanmichaelmcgee/MyTranscribe/blob/v2026.11.22/docs/optimization/2026-11-17-live-insert.md).

## Hardware

| | |
|---|---|
| Graphics card | NVIDIA, 6 GB or more. large-v3 used about 2.2 GB on an RTX 4070 Ti SUPER (int8_float16) and up to 3.9 GB of a 6 GB GTX card (int8_float32), with the same accuracy (2.08% on the developer's reading). |
| Processor only | Whisper small.en, in the installer. Live app on 4 laptop-class cores, the developer's 23 held-out recordings: 6.0% word errors (large-v3 on a card: 3.0%), text 1.9 s after Stop (median). About three times as many medical-word errors as large-v3 (36 against 12 of 314). Details: [installer/README.md](../installer/README.md), [CPU_AND_OTHER_HARDWARE_PLAN.md](https://github.com/seanmichaelmcgee/MyTranscribe/blob/v2026.11.22/docs/CPU_AND_OTHER_HARDWARE_PLAN.md). |
| Model | OpenAI Whisper large-v3 (MIT), about 3 GB, downloaded once after asking, then fully offline. |

## Experimental languages

Same model, with commands, punctuation and draft medical terms in each language. Not yet
reviewed by clinicians who dictate in them.

| | Word errors |
|---|---|
| Spanish, public read speech ([FLEURS](https://huggingface.co/datasets/google/fleurs), 300 sentences) | 2.29% |
| French, public read speech (FLEURS, 300 sentences) | 5.52% |
| **French, real clinicians dictating** (Corti, 7 notes) | **8.68%** (32.96% without the French pack) |

## How these were measured, and how far to trust them

- **Word error rate** counts substituted, missing and extra words against what was meant to be
  said, after lower-casing and removing punctuation. It is mechanical: "5 mg" against "five
  milligrams" counts as an error, so small differences between systems are noise. Look for a gap
  of a point or more.
- **Corti Med-Dictate** was used for evaluation only, as its licence requires, and run a small,
  fixed number of times; nothing was tuned on it. The commercial system's Corti figure is from
  October 2026 captures of 23 of the 24 notes.
- **The developer's recordings** are invented texts read through an ordinary headset. They show
  what the app does for a voice it has been tuned with; Corti and Modulate show other voices.
- **Modulate** voices are synthetic: good for comparing systems and conditions, not a measure of
  accuracy on real clinicians. Its test split was consulted while setting the drug-name
  thresholds, so the drug-name figure is not fully held out.
- **The commercial reference** is a widely used cloud medical dictation product with a medical
  vocabulary, run on the same audio (played through a virtual audio cable for the developer's
  recordings).
- **Not yet measured:** many real clinicians' voices and accents, real clinic noise, and
  everyday use by anyone but the developer. That is what the tester phase is for.

Method details, every condition and the raw tables:
[VALIDATION.md](https://github.com/seanmichaelmcgee/MyTranscribe/blob/v2026.11.22/docs/VALIDATION.md),
[optimization/2026-11-15-dictation-reliability.md](https://github.com/seanmichaelmcgee/MyTranscribe/blob/v2026.11.22/docs/optimization/2026-11-15-dictation-reliability.md),
[optimization/2026-11-16-multilingual.md](https://github.com/seanmichaelmcgee/MyTranscribe/blob/v2026.11.22/docs/optimization/2026-11-16-multilingual.md).

## Website evidence and feedback

The November 29 review called for believable fictional dictation, genuine app captures and the recording length next to the measured wait. The earlier consultation at 151 and 219 words per minute used one synthetic voice and the same script. On both configurations, all observed chunks finished before the next one arrived.

The November 30 review called for an unlabeled four-paragraph primary-care note. The history introduces the diary and keeps lightheadedness and fainting distinct. The examination and prior tests are grouped in the second paragraph, followed by the assessment, medication reconciliation and follow-up. The final medication instructions use one empagliflozin prescription at 25 mg daily and apixaban. That website revision displayed the regular-pace GPU replay.

### Earlier same-note timing

One synthetic voice read the same 252 spoken words, including formatting commands, at both paces. The Windows app received real-time playback through VB-Cable. The warmed desktop used Whisper large-v3 on an RTX 4070 Ti SUPER and Whisper small.en on four pinned Core i9-14900KF efficiency cores. Each recording ran once per configuration.

| Audio length | Speaking rate | GPU after Stop | Four-core CPU after Stop | Chunks finished before the next one, per configuration |
| ---: | ---: | ---: | ---: | ---: |
| 111.6 s | 135.5 words/min | 1.08 s | 6.17 s | 4 of 4 |
| 77.3 s | 195.6 words/min | 1.44 s | 7.12 s | 2 of 2 |

Speaking faster shortened the recording by 34.3 s. Stop-to-draft timing measures the remaining audio and final formatting. The GPU had 7.0 s of audio buffered at Stop for the regular pace and 14.5 s for the faster pace. Both configurations kept pace between measured chunk arrivals.

Timing and transcription quality are tracked separately. The faster GPU draft and both CPU drafts misheard the Jardiance brand in the dated chart wording while preserving the generic and dose. The regular CPU draft also joined the words in “paroxysmal atrial.” Follow-up checks should use the observed chart wording and verify that brand corrections still require a matching generic. Keep these consulted synthetic fixtures on the development side.

### Published vendor context

Philips documents text entry at the cursor during dictation and explains that the final words can still be processing after Stop. Its healthcare ROI calculator assumes 150 words per minute. [Desktop guide](https://www.speechlive.com/us/help/topic/speechlive-desktop-app/use-the-speechlive-desktop-app/) · [Philips ROI assumptions](https://www.speechlive.com/us/pricing-healthcare/)

Nuance’s Dragon Medical One Marketplace listing describes cloud-based clinical dictation and advertises 99% recognition accuracy and 50% less documentation time. These describe recognition and workflow outcomes. This playback test measures the wait from pressing Stop to the complete draft. [Nuance’s Microsoft Marketplace listing](https://marketplace.microsoft.com/en-us/product/nuance_gskaff.dragon_medical_one?tab=Overview)

## Current website playback

The revised fictional note documents a regular pulse that rises from 84 to 86 with standing. The assessment lists apixaban for stroke prevention. The return advice covers increasing lightheadedness and any episode of fainting. The website uses the actual regular-pace GPU draft from the Windows review source. The draft contains 232 words in four unlabeled paragraphs.

One synthetic voice read the same script at two rates. We replayed each recording once per configuration on a warmed Windows 11 desktop. The GPU used Whisper large-v3 on an RTX 4070 Ti SUPER. The CPU used Whisper small.en pinned to four Core i9-14900KF efficiency cores. The script contains 258 spoken words, including formatting commands.

| Recording | Audio length | Speaking rate | GPU after Stop | Four-core CPU after Stop |
| --- | ---: | ---: | ---: | ---: |
| Regular pace | 112.9 s | 137 wpm | 1.05 s | 4.53 s |
| Faster pace | 78.1 s | 198 wpm | 1.28 s | 4.61 s |

| Pacing check | GPU chunks finished before the next arrival | Four-core CPU chunks finished before the next arrival |
| --- | ---: | ---: |
| 137 wpm | 4 of 4 | 4 of 4 |
| 198 wpm | 2 of 2 | 2 of 2 |

The app processes audio while the recording is playing. The clock for the timing table starts at Stop and ends when the complete draft appears. Each row represents one playback per configuration. See the [release workflow](RELEASE-WORKFLOW.md#compare-workflows-and-measure-speed-separately) for the scope of a named product comparison.
