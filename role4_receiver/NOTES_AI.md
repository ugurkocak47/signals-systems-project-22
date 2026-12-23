# AI use in Role 4 (receiver)

Tool: Claude Code (Anthropic, model Claude Opus 5.5), December 2026.

## What the AI did

* Read Role 3's `README.txt`, `settings.py` and `transmitter.py`. Extracted the
  signal format into a table and checked the WAV durations against the
  durations computed from the code (all four match to the sample). Asked the
  student about three points the code did not settle: text length, recording
  format, and how to count BER for hi.wav.
* Wrote all code in this folder:
  * `receiver.py`: WAV loading and resampling, band-pass filter, preamble
    detection (analytic-chirp correlation, peak picking), `estimate_phase()`,
    per-symbol correlation and decisions, text decoding.
  * `channel.py`: fake channel (phase shift, clock offset, delay, noise) and
    BPSK theory curve.
  * `test_receiver.py`: tests A, B, C.
  * `debug_plots.py`: debug figures in `plots/`.
* Wrote `README.md` and this file.
* Second round (student's requests): position-based packet indexing
  (`index_packets`), per-packet results from `decode()`, per-index comparison
  in the tests with missed/false/index errors reported separately, Eb/N0 and
  loss columns in test B, file-name parsing for recordings. The AI also added
  the indexing check in test A, and narrowed the find_peaks distance from 0.8
  packet lengths to 0.1 s (so a false peak cannot hide a real packet).
* Third round: optional `_hi` field in recording names (test C compares with
  hi.wav and checks the text), API section and "possible improvements" in README.
* Moving into the team repository (signals-systems-project-22): extracted Role 3's
  zip into role3_transmitter/ (byte-identical, SHA-256 checked) and removed the
  zip in a normal commit; copied role4_receiver/ and recordings/ without caches
  and plots; made `_take<n>` optional in recording names (default take 1);
  added .gitignore, .gitattributes (role3_transmitter/output/** -text, so git
  never converts Role 3's output files) and a "Repository layout" section to
  the team README, plus the one agreed edit to decode()'s row in its function
  table.
* Ran the tests and generated the plots.

## What the student decided / specified

* The receiver structure: preamble cross-correlation, per-packet phase via
  `C`, `S`, `atan2(-S, C)` from the known bits, sign decision. Also
  `estimate_phase()` as a separate function for Role 5, the test plan, the plots,
  and the dependency limit (numpy/scipy/matplotlib).
* Answers to the open questions: strip trailing zero bytes for text, WAV only
  (the student converts other formats with ffmpeg), resample with
  `resample_poly` with a warning, and hi.wav BER over all 50 bits plus a
  separate "Hi" check.

## Choices made by the AI (worth reviewing in the group)

* Correlate with the *analytic* chirp and use the envelope, so detection does not
  depend on the channel's phase.
* A zero-phase band-pass filter (500–3500 Hz) before detection.
* Peak rules: ≥ 50 % of the strongest peak, ≥ 4× the median, at most one peak per
  0.1 s, and the packet must fit in the file.
* The SNR definition used in test B (power while transmitting / noise per sample)
  and the Eb/N0 conversion.
* In test B, lost and spurious packets are reported separately and are not counted in the BER.
* Packet grid: voting over anchors, least-squares fit of the spacing, 2 ms tolerance,
  up to 200 ppm clock offset allowed; in test C, picking the numbering offset by
  fewest bit errors when packet 0 may be missing.

The student is responsible for checking and explaining the code.
