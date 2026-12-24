# Role 6 – Measurement of the real acoustic link

We played Role 3's test sounds on a laptop, recorded them with a phone, decoded the recordings with Role 4's receiver, and counted the wrong bits. All 16 planned conditions are measured, with 3,000 bits sent in each.

**Full text for the final report: [REPORT.md](REPORT.md)**

## Results

| BER | 0.5 m | 1 m | 2 m | 4 m |
| --- | --- | --- | --- | --- |
| Living room, 50 symbols/s | below about 0.001 | 0.40 | 0.57 | 0.023 |
| Living room, 100 symbols/s | 0.0045 | 0.45 | 0.39 | 0.15 |
| Living room, 200 symbols/s | 0.036 | 0.37 | 0.49 | 0.25 |
| Hallway, 100 symbols/s | 0.23 | 0.061 | 0.10 | 0.23 |

The error counts, 95 % intervals and lost packets are in [output/results.md](output/results.md). At 4 m in the hallway only 22 of 60 packets were found, so that value is uncertain.

![BER against distance](output/ber_vs_distance.png)

![BER against symbol rate](output/ber_vs_rate.png)

**What we found**

- **A higher symbol rate gave more errors** where the receiver found the right timing (0.5 m and 4 m in the living room).
- **A longer distance did not always give more errors.** 1 m and 2 m in the living room were the worst.
- **Echo, not noise, is the main problem.** At 1 m and 2 m the signal was strong, but the receiver took an echo for the start of the packet. With a corrected start, the BER at 50 symbols/s fell from 0.40 to 0.022 (1 m) and from 0.57 to 0.0003 (2 m). This is a separate test ([timing_test.csv](output_timing_test/timing_test.csv)), not our official result.

## Setup

HP Spectre x360 laptop at 30 % volume with audio enhancements off, and an iPhone 14 Pro Max with Voice Memos (lossless, 48 kHz mono), 24–25 December 2026. Two settings differ from the work plan: the volume (30 % instead of 60–70 %) and the file format (lossless M4A, converted to WAV). [SESSION_SHEET.md](SESSION_SHEET.md) explains why the volume was changed and which recordings were repeated.

## Files

| File | What it is |
| --- | --- |
| [REPORT.md](REPORT.md) | Text for the final report |
| [output/](output/) | The results table and the two plots |
| [SESSION_SHEET.md](SESSION_SHEET.md) | Checklist and log of the recording session |
| [NOTES_AI.md](NOTES_AI.md) | Where AI tools were used |
| `measure.py` | Decodes `recordings/` and writes the table and the plots |
| `timing_test.py` | Tests a timing fix for the receiver, in `output_timing_test/` |
| `check_phone.py` | Tests a recording app: format, clipping, automatic gain |
| `easy_session.py` | Makes one long test sound, and cuts long phone recordings into correctly named files |
| `test_measure.py` | Tests the counting on simulated sound with a known number of errors |
| `simulate_room.py` | **Prediction only**, made before the session, in `output_simulated/`. Not measurements |

## Run it again

Python 3 with numpy, scipy and matplotlib. From the repository root (on macOS or Linux use `python3`):

```
py role6_measurement/measure.py         # table and plots from recordings/
py role6_measurement/timing_test.py     # timing test
py role6_measurement/test_measure.py    # tests
```

## How the numbers are made

- **BER** = wrong bits / compared bits. Each packet is compared with the sent packet of the same number, so a lost packet does not shift the others. Lost packets are not part of the BER; they have their own column.
- **No errors** in 3,000 bits is reported as "below about 0.001" (3/n, 95 % confidence), and drawn as a hollow marker with an arrow.
- **95 % interval** is Clopper-Pearson. It assumes independent errors. Real errors come in bursts, so the true uncertainty is somewhat larger.
- **Repeated takes:** the highest take number counts. All takes stay visible in `output/all_takes.csv`.
- **SNR** is measured in the receiver's 500–3500 Hz band: level during the data against level in the silent gap. Echo in the gap counts as noise.
