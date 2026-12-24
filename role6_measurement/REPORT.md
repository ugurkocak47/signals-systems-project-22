# Role 6 report: how well does the real sound link work?

## The answer in short

- **Best result:** in the living room, at 0.5 m and the lowest speed, all 3,000 bits arrived correctly.
- **A higher speed gave more errors** at 0.5 m and 4 m in the living room.
- **A longer distance did not always give more errors.** In the living room, 1 m and 2 m were worse than 4 m.
- **Echo is the main problem, not noise.** At 1 m and 2 m in the living room, the receiver took an echo for the start of the message.

## How it works

1. **Bits become sound.** The laptop plays a 2 kHz tone. For a 1 it plays the tone as it is, and for a 0 it flips the tone upside down. This is called BPSK.
2. **The bits travel in packets.** Each packet starts with a short rising sound (the preamble), so the receiver knows where it begins. Then come 8 bits that the receiver already knows, and 50 bits of data.
3. **The phone records the sound,** and the receiver turns the recording back into bits.
4. **We compare** the received bits with the sent bits. The share of wrong bits is the **bit error rate (BER)**.

How to read a BER: 0 is perfect, 0.01 means 1 wrong bit in 100, and 0.5 is as bad as guessing.

## What we did

We made 16 tests with 3,000 bits each (60 packets):

| Place | Distances | Speeds | Tests |
| --- | --- | --- | --- |
| Living room | 0.5, 1, 2 and 4 m | 50, 100 and 200 symbols/s | 12 |
| Hallway | 0.5, 1, 2 and 4 m | 100 symbols/s | 4 |

In BPSK one symbol carries one bit, so 100 symbols/s means 100 bits per second.

These things stayed the same in all 16 tests:

| Item | Value |
| --- | --- |
| Laptop | HP Spectre x360 14-ea0xxx, volume 30 %, audio enhancements off |
| Phone | iPhone 14 Pro Max, Voice Memos, lossless, 48 kHz mono |

## Results

| BER | 0.5 m | 1 m | 2 m | 4 m |
| --- | --- | --- | --- | --- |
| Living room, 50 symbols/s | below about 0.001 | 0.40 | 0.57 | 0.023 |
| Living room, 100 symbols/s | 0.0045 | 0.45 | 0.39 | 0.15 |
| Living room, 200 symbols/s | 0.036 | 0.37 | 0.49 | 0.25 |
| Hallway, 100 symbols/s | 0.23 | 0.061 | 0.10 | 0.23 |

- **"Below about 0.001"** means that we found no errors in 3,000 bits. We do not write 0, because a very rare error could still be missed.
- **Lost packets:** in some recordings the receiver did not find all 60 packets. Lost packets are not counted in the BER. The worst case is the hallway at 4 m, where it found only 22, so that BER is uncertain.

The full table is in [output/results.md](output/results.md).

### What distance does

![BER against distance](output/ber_vs_distance.png)

Lower is better. The errors do not grow steadily with distance. In the living room, 1 m and 2 m were close to guessing, while 4 m was better. At 100 symbols/s the hallway was better than the living room at 1 m and 2 m, and worse at 0.5 m and 4 m.

### What speed does

![BER against symbol rate](output/ber_vs_rate.png)

At 0.5 m and 4 m, a higher speed gave more errors: from no errors to 0.036 at 0.5 m, and from 0.023 to 0.25 at 4 m. At 1 m and 2 m the results are bad at every speed. The next part explains why.

## Why 1 m and 2 m in the living room were so bad

The signal was strong there, so noise is not the cause. The receiver looks for the preamble and takes the loudest match as the start of the packet. At 1 m and 2 m an echo from the room gave a louder match than the direct sound. The receiver then started at the wrong moment and read many bits wrongly.

To check this, we moved the start until the 8 known bits came out best:

| Living room | BER with the team's receiver | BER with the corrected start |
| --- | --- | --- |
| 1 m, 50 symbols/s | 0.40 | 0.022 |
| 1 m, 100 symbols/s | 0.45 | 0.025 |
| 1 m, 200 symbols/s | 0.37 | 0.49 |
| 2 m, 50 symbols/s | 0.57 | 0.0003 |
| 2 m, 100 symbols/s | 0.39 | 0.082 |
| 2 m, 200 symbols/s | 0.49 | 0.39 |

At 50 and 100 symbols/s this removed most of the errors. At 200 symbols/s it did not solve the problem. This is only an extra test. Our official results are in the first table. The extra test for all 16 recordings is in [timing_test.csv](output_timing_test/timing_test.csv).

## Compared with the simulation and theory

- **Noise.** In [Role 2's simulation](../role2_qpsk/REPORT.md), stronger signals quickly bring the errors close to zero. Our signals were stronger than any in that simulation (an Eb/N0 of roughly 30 dB or more, against at most 10 dB), but we still found errors in 15 of 16 tests. The simulation has perfect timing and no echo. Real rooms do not.
- **Speed.** At 200 symbols/s a symbol lasts only 5 ms, so an echo easily falls on the next symbol. At 50 symbols/s it lasts 20 ms, so an echo does less harm. This fits our results.
- **Distance.** In open air the sound would get about 18 dB weaker from 0.5 m to 4 m. We measured 12 to 15 dB in the living room and about 7 dB in the hallway, because walls reflect sound back to the phone.

## Limits

- **One recording counts per test,** so small differences can be chance.
- **The exact spot matters.** Moving the phone a little can change the result, because echoes add up differently at each spot.
- **The loudness was not steady.** It changed by up to about 8 dB within a recording, although the played sound was steady. The laptop or the phone probably adjusts it by itself. This may explain part of the lost packets.
- **The 0.5 m recording in the living room was made three times.** In the first the loudness jumped, and in the second something moved. We decided before the third that it would count, whatever the result.
- **We used one laptop, one phone and two rooms.** Other devices and rooms can give other results.
