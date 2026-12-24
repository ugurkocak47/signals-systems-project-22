# Project 22 work plan: BPSK and QPSK over sound

Dec 17, 2026 · Signals and Systems term project, team of six

## Overview

We send bits as sound from a laptop speaker, record them with a phone, and measure how many bits arrive wrong. That share of wrong bits is the bit error rate (BER), and it is how we judge every part of the project.

The work has two halves:

- **Simulation (items 1–4 of the brief):** everything runs in Python. The noisy channel is simulated, so we can check our results against theory.
- **Real acoustic link (items 5–7):** the simulated channel is replaced by a speaker, air and a phone microphone.

The report should answer one question: what does theory predict, does our simulation confirm it, and how far does the real link fall short, and why?

## Who does what

Each person owns one part, and people work in pairs so nobody gets stuck alone. Roles 1, 2 and 5 lean on theory; roles 3 and 4 lean on programming.

| Role | Pair | Responsibility | Brief items | Main output | Name |
| --- | --- | --- | --- | --- | --- |
| 1 | A: Simulation | BPSK and BER against theory | 1, 2 | BER curve | To assign |
| 2 | A: Simulation | QPSK and constellations | 3 | Three constellation plots | To assign |
| 3 | B: Acoustic link | Transmitter | 5 | Three .wav files | To assign |
| 4 | B: Acoustic link | Receiver | 6 | `decode()` function | Uğur |
| 5 | C: Phase and measurement | Phase error and phase correction | 4 | `estimate_phase()` function | To assign |
| 6 | C: Phase and measurement | Recordings and BER results | 7 | Results table and two plots | To assign |

The final report is not assigned to one person. All six write it together at the end.

## Shared conventions

Agree on these before writing code, because the six parts only fit together if everyone uses the same values and names. We use Python with `numpy`, `scipy` and `matplotlib`.

### Settings

Keep these in one file, `settings.py`, that every script imports.

| Setting | Value | Why |
| --- | --- | --- |
| Sample rate `FS` | 48,000 Hz | Divides evenly by all three symbol rates |
| Carrier `FC` | 2,000 Hz | Set by the brief |
| Symbol rate `RATE` | 50, 100 or 200 symbols/s | 960, 480 or 240 samples per symbol |
| Preamble | 0.1 s chirp, 1,000 to 3,000 Hz | Easy to find by cross-correlation |
| Known bits | `10110010` | Used to estimate the carrier phase |
| Bit mapping | 1 → +cos, 0 → −cos | Set by the brief |

### Packet format

The two device clocks run at slightly different speeds, so the phase drifts during a long transmission. We therefore send short packets, each with its own preamble:

`preamble (0.1 s) → 8 known bits → 50 data bits → silence (0.2 s)`

Each .wav file also starts and ends with 1 second of silence, because some laptops cut off the first moment of a sound.

### Function names

| Function | Owner | Takes | Returns |
| --- | --- | --- | --- |
| `modulate(bits, rate)` | Role 3 | Bits and symbol rate | Sound samples |
| `channel(signal, noise)` | Role 1 | Clean samples | Delayed, noisy samples |
| `estimate_phase(known_part, known_bits)` | Role 5 | Received known bits | Phase in radians |
| `decode(wav_file, rate)` | Role 4 | A recording | (bits, text, packets, false_detections); see role4_receiver/README.md |

### Files

Keep all code in one GitHub repository, not in chat messages. Name recordings by place, distance and symbol rate, for example `quiet_1m_100.wav`.

## Role details

### Role 1: BPSK and BER

Show that our simulated BPSK link makes exactly as many errors as theory predicts.

1. Generate random bits and send +cos for 1 and −cos for 0, using rectangular pulses.
2. Add Gaussian noise. With Eb equal to the sum of squared samples in one symbol, the noise standard deviation per sample is:

```latex
\sigma = \sqrt{\frac{E_b}{2\,(E_b/N_0)}}
```

3. At the receiver, multiply each symbol by cos and sum. A positive result is 1, a negative result is 0.
4. Repeat for Eb/N0 from 0 to 10 dB and compare with the theoretical curve:

```latex
P_b = Q\!\left(\sqrt{2E_b/N_0}\right), \qquad Q(x) = \tfrac{1}{2}\,\mathrm{erfc}\!\left(x/\sqrt{2}\right)
```

- **Output:** one BER plot with a logarithmic vertical axis, showing simulation points and the theory curve.
- **Done when:** the points sit on the curve. At 4 dB, the BER should be about 0.0125.
- **Watch out:** a BER near 0.0001 needs about a million bits. Process them in blocks of 10,000, or the full waveform may not fit in memory.

### Role 2: QPSK and constellations

Show that QPSK carries two bits per symbol and still has the same BER per bit as BPSK.

1. Group the bits in pairs. The first bit goes on cos (I), the second on sin (Q).
2. At the receiver, correlate with cos and sin separately to recover the two bits.
3. Plot I against Q for the received symbols at low, medium and high noise.

- **Output:** three constellation plots and a BER comparison with BPSK.
- **Done when:** low noise shows four clear clusters, and the BER per bit matches BPSK at the same Eb/N0.
- **Watch out:** compare at equal energy per bit, not per symbol. One QPSK symbol carries two bits of energy.

### Role 3: Transmitter

Turn text or test bits into sound files that the laptop can play.

1. Convert text to bits with UTF-8, 8 bits per byte.
2. Split the bits into packets and build each one in the agreed format.
3. Create a test message of 1,000 random bits with a fixed random seed. Save it so that role 6 can compare against it.
4. Write one .wav file per symbol rate, with the test message repeated three times.

- **Output:** three .wav files (50, 100 and 200 symbols/s), one short text file such as “Hi”, and the saved test bits.
- **Done when:** role 4’s decoder reads each file directly, without a speaker, and finds zero errors.
- **Watch out:** without the saved test bits, the BER cannot be calculated.

### Role 4: Receiver

Take a phone recording and return the bits that were sent.

1. Read the .wav file and convert it to mono.
2. Cross-correlate with the chirp. Each sharp peak marks the start of a packet.
3. Cut out each packet and pass its known bits to `estimate_phase()`.
4. Correlate each data symbol with a cosine shifted by that phase, then decide 1 or 0.

- **Output:** one function, `decode()`, that turns a recording into bits or text.
- **Done when:** “Hi” is decoded correctly from a real recording made at 0.5 m.
- **Watch out:** timing is very sensitive. At 2 kHz, an offset of about 0.125 ms is a quarter cycle, and anything beyond that starts to flip the bits. Preamble detection alone is therefore not enough.

### Role 5: Phase error and correction

This role has two parts: show what a phase error does, then write the function that removes it.

**Analysis.** Shift the receiver’s carrier by 0°, 15°, 30°, 45° and 90°, and plot the constellation and BER each time. For BPSK the theory is:

```latex
P_b = Q\!\left(\sqrt{2E_b/N_0}\,\cos\theta\right)
```

At 90°, BPSK is no better than a coin toss. QPSK suffers earlier: at 45° the points land on the decision boundaries and about a quarter of the bits are wrong.

**Correction.** Use the 8 known bits. Let C be the sum of (known symbol × correlation with cos), and S the same sum with sin. The phase is then:

```latex
\hat\theta = \mathrm{atan2}(-S,\; C)
```

- **Output:** constellation plots, a plot of BER against phase error, and `estimate_phase()`.
- **Done when:** the function returns about 60° for a test signal shifted by 60°.
- **Watch out:** role 4 is waiting for this function, so write it before the analysis plots.

### Role 6: Measurement

Measure how distance and symbol rate change the BER of the real link.

1. Choose and test the recording app, and mark the distances on the floor.
2. Organise the recording session and keep the files in order.
3. Run every recording through `decode()` and compare the result with the saved test bits.

- **Output:** a results table, a plot of BER against distance, and a plot of BER against symbol rate.
- **Done when:** all 16 planned conditions are in the table.
- **Watch out:** if no errors appear in 3,000 bits, write “BER below about 0.001”, not “BER = 0”.

## Order of work

Roles 3, 4 and 5 are the critical path: no measurement can start until the receiver decodes a real recording.

*Diagram: Everything in the acoustic link runs through the receiver (Dependencies between the six roles)*

1. **Start now, in parallel:** everyone. Role 4 begins with the simulated channel, and role 6 tests the recording app.
2. **First integration:** the transmitter, receiver and phase correction work together in simulation.
3. **First real test:** decode “Hi” from 0.5 m in a quiet room at 100 symbols/s.
4. **Measurements:** start only after step 3 works. At least two or three people should attend.
5. **Report:** everyone, once the results are in.

Roles 1 and 2 do not depend on anyone. When they finish, they help roles 3, 4 and 5.

## Measurement plan

We measure 16 conditions with 3,000 bits each: 1,000 test bits repeated three times in one recording. That is about 15 minutes of sound in total, plus setup time.

| Place | Distances | Symbol rates | Conditions |
| --- | --- | --- | --- |
| Quiet furnished room | 0.5, 1, 2, 4 m | 50, 100, 200 symbols/s | 12 |
| Corridor or empty classroom | 0.5, 1, 2, 4 m | 100 symbols/s | 4 |

The brief asks for distance and symbol rate. The second place is our own addition: it shows the effect of echo, which our simulation does not include.

### Phone settings

| Setting | Value |
| --- | --- |
| Format | WAV (not M4A) |
| Sample rate | 48,000 Hz |
| Channels | Mono |
| Audio source | Unprocessed or raw |
| Noise suppression and automatic gain | Off |

Automatic gain must be off because it raises the volume as the phone moves away, which hides the effect of distance.

### Setup

1. Put the laptop on a table and do not move it during the session.
2. Measure each distance from the laptop speaker to the phone microphone, and mark it with tape.
3. Place the phone on a stable surface at about the same height, with its microphone facing the laptop. Do not hold it.
4. Set the laptop volume to about 60–70%, write it down, and keep it fixed. Turn off sound effects such as bass boost.
5. Put the phone in airplane mode.

### For each recording

1. Start recording on the phone and wait 2 seconds.
2. Play the .wav file on the laptop.
3. Wait 2 more seconds after it ends, then stop recording.
4. Rename the file straight away.

The two devices do not need to start together, because the preamble marks where the data begins. Transfer files by USB, Google Drive or email. Do not send them as voice messages, which compress the sound.

## Final report

We write the report together at the end. To make that quick, each person adds three things to the shared folder as soon as their part is done:

1. Their plots, with labelled axes.
2. Three or four sentences on what they did and what they found.
3. A note on where they used AI tools, because the brief requires us to report it.

The team will submit one written report. The [QPSK results, figures and AI disclosure](role2_qpsk/REPORT.md) are ready to include in it.

Our set deadline is 27 December 2026.

## Repository layout

| Folder | Owner | Contents |
| --- | --- | --- |
| [`role2_qpsk/`](role2_qpsk/README.md) | Role 2 | Coherent QPSK and BPSK simulations, constellation plots, BER data and tests |
| `role3_transmitter/` | Role 3 | `settings.py` (shared settings, imported by the receiver), `transmitter.py`, and `output/`: the three test .wav files, `hi.wav` and `test_bits.txt` |
| `role4_receiver/` | Role 4 | `receiver.py` with `decode()`, tests and debug plots. The API is described in `role4_receiver/README.md` |
| `recordings/` | Role 6 | Real phone recordings, named `<place>_<distance>m_<rate>[_hi][_take<n>].wav`, e.g. `quiet_1m_100.wav` or `quiet_1m_100_take2.wav`. Add `_hi` for a recording of `hi.wav`; without `_take<n>` the take is 1 |

## Running the tests

Python 3 with `numpy`, `scipy` and `matplotlib`. From the repository root:

```
py role2_qpsk/test_qpsk.py              # check the modem, noise and energy per bit
py role2_qpsk/verify_results.py         # verify the saved BER and constellation data
py role4_receiver/test_receiver.py a    # decode Role 3's .wav files directly: expect 0 errors and "Hi"
py role4_receiver/test_receiver.py b    # simulated channel: BER against noise at 50/100/200 symbols/s
py role4_receiver/test_receiver.py c    # decode every recording in recordings/
```

On macOS or Linux, use `python3` instead of `py`.
