# Role 6 – Text for the final report

All numbers come from `output/results.md`, except the timing test, which comes from `output_timing_test/timing_test.csv`.

## What was done

We measured the BER of the real link in 16 conditions: four distances (0.5, 1, 2 and 4 m) at three symbol rates (50, 100 and 200 symbols/s) in a quiet living room, and the same distances at 100 symbols/s in a hallway. Each recording holds 3,000 bits: 1,000 known test bits sent three times. The laptop (HP Spectre x360 14-ea0xxx, volume 30 %, audio enhancements off) and the phone (iPhone 14 Pro Max, Voice Memos, lossless, 48 kHz mono) were the same for all 16 recordings. Every recording was decoded with our receiver and compared with the sent bits packet by packet.

## What was found

| BER | 0.5 m | 1 m | 2 m | 4 m |
| --- | --- | --- | --- | --- |
| Living room, 50/s | below about 0.001 | 0.40 | 0.57 | 0.023 |
| Living room, 100/s | 0.0045 | 0.45 | 0.39 | 0.15 |
| Living room, 200/s | 0.036 | 0.37 | 0.49 | 0.25 |
| Hallway, 100/s | 0.23 | 0.061 | 0.10 | 0.23 (only 22 of 60 packets found) |

![BER against distance](output/ber_vs_distance.png)

![BER against symbol rate](output/ber_vs_rate.png)

- **Symbol rate:** where the receiver found the right timing (0.5 m and 4 m in the living room), a higher rate gave more errors: from no errors in 3,000 bits to 0.036 at 0.5 m, and from 0.023 to 0.25 at 4 m.
- **Distance:** the BER did not rise steadily with distance. In the living room it was worst at 1 m and 2 m, close to guessing (0.5).
- **Place:** at 100 symbols/s the hallway was worse than the living room at 0.5 m and 4 m, and better at 1 m and 2 m.
- **Lost packets:** 0 to 38 of 60 packets were missed (see `output/results.md`). Lost packets are not counted in the BER.

**Why 1 m and 2 m are so bad.** The signal was strong there (SNR 19 to 26 dB), so noise is not the cause. An echo of the preamble was stronger than the direct sound. The receiver takes the strongest peak as the packet start, so it read the symbols at the wrong moment. As a test, we shifted the start until the 8 known bits of each packet came out right. The BER then fell from 0.40 to 0.022 (1 m, 50/s), from 0.45 to 0.025 (1 m, 100/s), from 0.57 to 0.0003 (2 m, 50/s) and from 0.39 to 0.082 (2 m, 100/s). At 200 symbols/s this did not solve the problem. These are test results with a changed timing, not results of our receiver.

An earlier recording by the team, with another setup, had 0 errors in 3,000 bits at 0.5 m and 100 symbols/s, with an SNR of about 36 dB.

## Comparison with the simulation

Role 2 simulated BPSK and QPSK with noise only (`role2_qpsk/output/ber_comparison.png`). There the BER follows the theory closely and falls from about 0.08 at an Eb/N0 of 0 dB to about 0.000004 at 10 dB.

Our recordings had much more signal than that: an SNR of 19 to 27 dB in the receiver's band, which is an Eb/N0 of roughly 30 dB or more if the noise is spread evenly over the band. With noise only, we would expect no errors in 3,000 bits. We found none in only 1 of the 16 conditions; in the other 15 the BER was between 0.0045 and 0.57. So noise does not explain the gap between the simulation and the real link. The simulation has perfect timing and no echo, and those are the two things that went wrong in the real rooms.

The two graphs have different horizontal axes (Eb/N0 there, distance and symbol rate here), so they cannot be compared point by point.

## Comparison with theory

- **Distance.** In open air the sound level drops about 6 dB each time the distance doubles, so 18 dB from 0.5 to 4 m. We measured 12 to 15 dB in the living room and about 7 dB in the hallway. In a room less is lost, because reflections add sound.
- **Noise.** With only noise, an SNR of about 20 dB or more would give almost no errors. The errors we found therefore point to echo.
- **Symbol rate.** At 200 symbols/s a symbol lasts only 5 ms, in which sound travels about 1.7 m, so many reflections land on later symbols. At 50 symbols/s it lasts 20 ms (about 6.9 m). This fits the higher BER at higher rates. The simulation has no echo, so it does not show this.

## Limits

- 3,000 bits cannot show a BER below about 0.001.
- Each condition counts one recording, so differences between two conditions may partly be chance. Errors also come in bursts.
- The exact position of the phone matters, because reflections can cancel or strengthen a 2 kHz tone at one spot.
- Within one recording the level changed by up to about 8 dB, although the played sound was steady. The laptop speaker or the phone probably adjusts the level by itself; we could not find out which. This may explain part of the lost packets, because the receiver ignores packets much weaker than the strongest one.
- The living room recording at 0.5 m was made three times: in the first (64 % volume) the level jumped, and in the second something moved. We decided before the third that it would count, whatever the result. The hallway recordings were made once; there the sound path changed a little during some of them.
- One laptop, one phone and two rooms: the numbers do not describe acoustic links in general.

## Five-minute explanation for the group

1. What we changed (distance, rate, place) and what we kept fixed (laptop, phone, volume).
2. How an error is counted: decode, line up by packet number, compare with the saved test bits.
3. Why "0 errors" is not "BER = 0".
4. The two plots: a higher rate gives more errors, but a longer distance does not always.
5. Why 1 m was worse than 4 m: the receiver mistook an echo for the start of the packet.
