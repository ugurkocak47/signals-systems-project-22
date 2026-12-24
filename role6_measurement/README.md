# Role 6: real sound tests with a laptop and a phone

We sent bits as sound from a laptop to a phone, in a living room and a hallway, and counted how many bits arrived wrong.

**New here? Read the [report](REPORT.md).** It explains how the link works, what we did and what we found.

## Results

The table shows the bit error rate (BER): the share of bits that arrived wrong. 0 is perfect, 0.01 means 1 wrong bit in 100, and 0.5 is as bad as guessing.

| BER | 0.5 m | 1 m | 2 m | 4 m |
| --- | --- | --- | --- | --- |
| Living room, 50 bits per second | below about 0.001 | 0.40 | 0.57 | 0.023 |
| Living room, 100 bits per second | 0.0045 | 0.45 | 0.39 | 0.15 |
| Living room, 200 bits per second | 0.036 | 0.37 | 0.49 | 0.25 |
| Hallway, 100 bits per second | 0.23 | 0.061 | 0.10 | 0.23 |

At 4 m in the hallway, only 22 of the 60 packets (groups of 50 bits) were found, so that value is uncertain.

![BER against distance](output/ber_vs_distance.png)

![BER against symbol rate](output/ber_vs_rate.png)

**What we learned**

1. **A higher speed gave more errors** at 0.5 m and 4 m in the living room.
2. **A longer distance did not always give more errors.** In the living room, 1 m and 2 m were worse than 4 m.
3. **Echo is the main problem, not noise.** At 1 m and 2 m in the living room, the receiver took an echo for the start of the message.

## What is in this folder

**To read**

| File | What it is |
| --- | --- |
| [REPORT.md](REPORT.md) | The full story: how it works, results, reasons and limits |
| [output/results.md](output/results.md) | The full results table, with error counts and lost packets |
| [recordings](../recordings/README.md) | The phone recordings, and how to read their names |
| [SESSION_SHEET.md](SESSION_SHEET.md) | How the recordings were made, and what went wrong |
| [NOTES_AI.md](NOTES_AI.md) | Where AI tools were used |

**Programs**

| File | What it does |
| --- | --- |
| `measure.py` | **The main program.** Reads all recordings and makes the table and the two graphs |
| `timing_test.py` | Extra test: how much better are the results with a corrected start? |
| `check_phone.py` | Checks if a phone app records well enough |
| `easy_session.py` | Cuts a long phone recording into files with the right names |
| `test_measure.py` | Checks that the error counting is correct |
| `simulate_room.py` | A computer prediction made before the recordings. **Not real results** |

**Folders**

| Folder | What is in it |
| --- | --- |
| `output/` | The real results: table and graphs |
| `output_timing_test/` | The result of the extra test |
| `output_simulated/` | The computer prediction. **Not real results** |

## Run it yourself

You need Python 3 with numpy, scipy and matplotlib. Run these from the main project folder (on macOS or Linux, write `python3` instead of `py`):

```
py role6_measurement/measure.py
py role6_measurement/timing_test.py
py role6_measurement/test_measure.py
```

## Details for experts

- **Counting:** each packet is compared with the sent packet of the same number. Lost packets are not part of the BER.
- **No errors** in 3,000 bits is written as "below about 0.001" (3/n, 95 % confidence). In the graphs it is a hollow marker with an arrow.
- **Error bars** are 95 % Clopper-Pearson intervals. Real errors come in bursts, so the true uncertainty is somewhat larger.
- **Repeated recordings:** the highest take number counts. All takes are in `output/all_takes.csv`.
- **SNR** compares the level during the data with the level in the silent gap, from 500 to 3500 Hz. Echo in the gap counts as noise.
- **Different from the work plan:** the volume was 30 % instead of 60–70 %, and the phone saved lossless M4A, which we converted to WAV. The [session sheet](SESSION_SHEET.md) explains the volume.
