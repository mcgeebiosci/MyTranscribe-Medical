# From working evidence to release material

| Tier | What belongs here | How to carry it forward |
| --- | --- | --- |
| 1 | Working notes, alternate wording, trial scripts, local receipts and open questions. | Explore freely. Keep audio, raw drafts, machine logs and build output outside the source repository. |
| 2 | Short review material for someone to inspect, with the exact decision or evidence in view. | State what was measured, what is proposed and which version the review uses. |
| 2.1 | Material between a working review and a deliverable. | Decide whether the intended use calls for alignment. Recheck any part reused in release material. |
| 3 and higher | The website, project README, release documentation and assets people use. | Match the product status, metrics, comparison scope and evidence across all these surfaces. |

The [benchmark scorecard](BENCHMARKS.md) records sample sizes, hardware, models and measurement scope. Use that record for the figures in the [README](../README.md) and the website. Check both surfaces together whenever a new capture changes the headline note or timing. A synthetic playback pair illustrates the Windows app’s behavior with that recording. Report broader validation separately.

## Windows 11 release preparation

The desktop app runs recognition locally. The installer targets a standard Windows user and bundles a private Python runtime and an offline CPU model. An optional model download requires consent. The installer review branch includes staged updates, destination checks and verification of bundled files and dependency versions.

Record the final package version and hash. Check the signature and payload extraction on the exact signed artifact, then exercise install, update and uninstall in a disposable Windows 11 profile. Record the antivirus result and publish that artifact’s SHA-256 with the release. The [installer guide](../installer/README.md) describes the build and release checks.

## Compare workflows and measure speed separately

For the public product comparison, start with where recognition runs and how the user gets a draft into the chart. MyTranscribe runs locally and opens a reviewable draft, with optional live insertion. Philips SpeechLive offers direct dictation and recorded-dictation routing for review. Dragon Medical One offers cloud clinical dictation with a dictation box, direct app entry and EHR integrations. Attribute vendor descriptions to the vendors. The earlier accuracy comparison retains the name “commercial reference” used in its release report. [Philips SpeechLive healthcare](https://www.speechlive.com/us/industries/medical/) · [Microsoft Dragon Medical One](https://www.microsoft.com/en-us/health-solutions/clinical-workflow/dragon-medical-one)

A future named comparison needs authorized access to use the products and report the results. Use identical held-out audio, equivalent dictation modes and the same destination field. Record product and model versions, app settings, hardware and network conditions. Repeat each playback. Measure time to first editable text, Stop to stable text, time to a reviewed note and errors in medication names, doses, numbers and negation. Keep the same endpoint definitions and show sample counts and variation.
