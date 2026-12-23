# Role 4 – BPSK receiver

Decodes a WAV recording of the Role 3 transmitter (2 kHz BPSK, chirp preamble)
back into bits and, when the bits are text, into a UTF-8 string.

Requirements: Python 3 with numpy, scipy and matplotlib. No other packages.
All signal parameters are imported from `../role3_transmitter/settings.py`, and
the chirp template comes from Role 3's own `preamble()`. So if Role 3 changes a
setting, the receiver follows it. The `role3_transmitter/` folder must stay next
to this folder.

## Files

| File | What it does |
|---|---|
| `receiver.py` | The receiver. `decode(wav_path, rate)`, see **API** below. |
| `channel.py` | Fake acoustic channel used for testing (delay, phase, clock offset, noise). |
| `test_receiver.py` | Test A (original WAVs), test B (fake channel BER sweep), test C (real recordings). |
| `debug_plots.py` | Writes debug PNGs into `plots/`. |
| `NOTES_AI.md` | What was written with AI assistance. |

## Running

Run these from inside `role4_receiver/`:

```
py receiver.py ../role3_transmitter/output/hi.wav 100     # decode one file
py test_receiver.py a          # test A: decode the 4 transmitter WAVs + indexing check, expect 0 errors
py test_receiver.py b          # test B: BER vs noise at 50/100/200 sym/s (~15 s)
py test_receiver.py c          # test C: decode every recording in ../recordings/
py debug_plots.py              # plots for the 4 transmitter WAVs + two fake-channel examples
py debug_plots.py ../recordings/quiet_0.5m_100_take1.wav 100    # plots for one recording
```

## API (for Role 5 / Role 6)

```python
decode(wav_path, rate) -> (bits, text, packets, false_detections)
```

**Arguments**

| Name | Type | Meaning |
|---|---|---|
| `wav_path` | str or `Path` | WAV file. Mono or stereo, any common bit depth. A sample rate other than 48 kHz is resampled, with a warning. |
| `rate` | int | Symbol rate: 50, 100 or 200. It must be given; the signal does not carry it. |

**Return values** (a named tuple, so `result.packets` works too)

| Name | Type | Meaning |
|---|---|---|
| `bits` | `np.ndarray` uint8 | All decoded data bits, 50 per packet, in packet-index order. A missed packet is **not** marked here, so don't compare this bit-for-bit with the reference; use `packets`. |
| `text` | str or `None` | `bits` as UTF-8 text with trailing zero bytes removed (see *Text decoding*). `None` if the bits are not valid text. |
| `packets` | list of `Packet` | One entry per received packet, sorted by `index`. |
| `false_detections` | `np.ndarray` int | Sample positions of preamble-like peaks that were rejected because they are not on the packet grid. |

**Fields of each `Packet`**

| Field | Type | Meaning |
|---|---|---|
| `index` | int | Packet number, computed from its position (0 = first packet found). Missed packets leave gaps; later packets keep their number. |
| `start` | int | Sample position (at 48 kHz) of the packet's preamble start in the recording. |
| `phase` | float | Carrier phase estimated from the 8 known bits, in radians (−π, π]. |
| `bits` | `np.ndarray` uint8, shape (50,) | The packet's decoded data bits. |

**Example**

```python
import numpy as np
from receiver import decode
bits, text, packets, false_detections = decode("../recordings/quiet_0.5m_100_take1.wav", 100)
ref = np.tile(np.loadtxt("../role3_transmitter/output/test_bits.txt", dtype=int), 3).reshape(-1, 50)
print(len(packets), "packets,", sum(int(np.sum(p.bits != ref[p.index])) for p in packets), "bit errors")
```

Compare each packet with `ref[p.index]`, never with the next row in order: then a
missed packet costs only its own 50 bits.

For the debug data (correlation curve, per-symbol correlation values, clock
offset in ppm, ...), use `receive(load_wav(path), rate)`. It returns a
`ReceiverResult`. `estimate_phase()` is a separate function, so Role 5 can
work on it on its own; see its docstring.

## Recordings

* **WAV only.** Record in WAV, or convert first, e.g.
  `ffmpeg -i take1.m4a -ac 1 -ar 48000 take1.wav`.
* Stereo is averaged to mono. 8/16/24/32-bit integer and float WAVs are read.
* A sample rate other than 48 kHz triggers a warning and is resampled with
  `scipy.signal.resample_poly`.
* **File names** must follow `<place>_<distance>m_<rate>[_hi][_take<n>].wav`:

  | Example | Meaning |
  |---|---|
  | `quiet_0.5m_100_take1.wav` | `bpsk_100.wav` played in a quiet room, 0.5 m, take 1 |
  | `class-room_2m_200_take3.wav` | `bpsk_200.wav`, classroom, 2 m, take 3 |
  | `quiet_0.5m_100_hi_take1.wav` | `hi.wav` (always 100 sym/s), quiet room, 0.5 m, take 1 |
  | `quiet_1m_100.wav` | `bpsk_100.wav`, quiet room, 1 m, take 1 (no `_take<n>` = take 1) |

  * `place`: letters, digits or `-` (no `_`)
  * `distance`: metres, integer or decimal (`0.5m`, `2m`)
  * `rate`: 50, 100 or 200
  * `_hi` (optional): the recording is of `hi.wav`
  * `_take<n>` (optional): take number; without it the take is 1

  Test C parses these fields and prints them with each result.
  * **Without `_hi`:** compared with `bpsk_<rate>.wav`, i.e. `test_bits.txt` × 3
    as 60 packets.
  * **With `_hi`:** compared with all 50 bits of `hi.wav`, and test C reports
    whether the decoded text is `"Hi"`.

  A file whose name does not match, or whose rate is not 50/100/200, is skipped
  with a message.

## How it works (short)

1. **Read** → mono float in [-1, 1] at 48 kHz, then a zero-phase band-pass
   (500–3500 Hz) that removes hum and hiss without moving the timing.
2. **Find packets**: cross-correlate with the known chirp and take the envelope
   of the correlation. Keep every peak above 50 % of the largest peak (and 4×
   the median), and only the strongest peak within 0.1 s (chirp side lobes).
3. **Number the packets** (`index_packets`): packets are sent every
   `packet_length(rate)` samples. The peaks that fit one common grid best are
   found, a straight line `start = s0 + index·spacing` is fitted through them
   (the fitted spacing gives the clock offset in ppm), and each peak gets
   `index = round((start − s0)/spacing)`. Peaks more than 2 ms off the grid
   are false detections.
4. **Phase per packet** (`estimate_phase`): from the 8 known bits,
   `C = Σ s_k·(cos corr.)`, `S = Σ s_k·(sin corr.)`, `φ = atan2(−S, C)`.
   This is done again for every packet, because laptop and phone clocks differ slightly.
5. **Decide**: correlate each data symbol with `cos(2π·fc·n/fs + φ)`;
   a positive result is a 1, otherwise a 0.

## Text decoding and its limitation

The bits are grouped into bytes (MSB first, like `np.unpackbits`), **trailing zero
bytes are removed**, and the rest is decoded as UTF-8. If that fails or nothing is
left, `text` is `None`. The reason: every packet is padded to 50 bits with zeros,
and the format has no length field.
**Limitation:** a message that really ends in one or more `0x00` bytes loses them,
and a message whose length is not a multiple of 8 bits cannot be recovered exactly.

## Known limitations

* **Phase is estimated once per packet**, from the known bits at its start. With a
  clock offset, the phase drifts during the packet. At 50 ppm and 50 sym/s, the
  last data bit is about 36° off, which costs up to about 1.8 dB on late symbols.
  In test B this shows up as a 1.0–1.4 dB loss at 50 sym/s.
* **Packet detection limits weak signals.** The 0.1 s chirp is the same at all
  rates. Below about −21 dB SNR (per sample, full band), packets are missed and a
  few noise peaks are accepted as packets. The receiver has no CRC, so a false
  packet becomes 50 garbage bits.
* **Numbering is relative.** Indices count from the first packet found. If
  packet 0 itself is missed, every index is too small by the same amount, and
  nothing in the signal shows this. Test C then picks the offset with the fewest
  bit errors and prints that it did so. (The test bits repeat every 20 packets,
  so this is ambiguous by multiples of 20.)
* A false peak that happens to fall within 2 ms of the packet grid is accepted
  as a packet. With a 0.6–1.5 s grid, a random peak lands there about 0.3–0.5 %
  of the time.
* The detection threshold is relative to the strongest peak. If the loudness
  changes a lot within one recording (e.g. the phone is moved), packets weaker
  than 50 % of the strongest one are dropped.
* Timing is to the nearest sample, and no equalizer is used. Strong echoes in a
  room are not handled.

## Possible improvements

Not done on purpose. We revisit these only if real recordings show the problem.

* **Lower detection threshold.** At low SNR the "4× median" part of the
  threshold is what loses real packets: their peaks are often just under it (see
  `plots/channel_bpsk_100_snr-24_2_preamble.png`). Off-grid peaks are already
  rejected by the packet grid, so a lower threshold (`PEAK_MIN_OVER_MEDIAN`,
  `PEAK_THRESHOLD_RATIO`) should recover packets without many false ones.
  To revisit only if real recordings show missed packets.
* **Packet counter in the format** (Role 3). A few bits of packet number per
  packet would make the numbering absolute, even when packet 0 is missed. The
  format is kept as it is for now.
* **Phase tracking inside a packet** (Role 5). This would remove the 1–1.4 dB loss at
  50 sym/s, e.g. by decision-directed updates of the phase symbol by symbol.
* **Error detection** (CRC/parity per packet). This would show which packets
  are wrong instead of passing on garbage bits.

## Test results (at the time of writing)

Test A: all four WAVs decoded with 0 errors (BER < 1/3000 for each bpsk file,
BER < 1/50 for hi.wav), and hi.wav decodes to `"Hi"`. Indexing check: with packets
10 and 31 removed and a fake chirp added, exactly [10, 31] are reported missed,
the fake is rejected, and the other 58 packets have 0 bit errors.

Test B (random delay, random phase, ±50 ppm, white noise) reports per-sample
SNR and `Eb/N0 [dB] = SNR [dB] + 10·log10(Ns/2)`, the theory BER
`0.5·erfc(√(Eb/N0))`, and the *loss* (how many dB more an ideal receiver would
have needed for the measured BER). Bit errors, missed packets, false detections
and indexing errors are separate columns.
Results:
* BER < 1/3000 at every tested point with Eb/N0 ≥ 8.8 dB.
* The loss is 0–0.6 dB at 200 sym/s, 0.3–0.9 dB at 100 sym/s, and 1.0–1.4 dB
  at 50 sym/s.
* There were 0 indexing errors.
* The estimated clock offset is within ±1 ppm of the applied ±50 ppm whenever
  several packets are found.

Rows with only a few hundred bits compared, or a handful of errors, are
statistically rough. Run `py test_receiver.py b` for the full table.

Test C (no real recordings yet) was checked on simulated recordings in a
temporary folder, not in `recordings/`. These covered valid and invalid names,
`_hi`, a 44.1 kHz stereo file, and a recording whose first packet was missing.
