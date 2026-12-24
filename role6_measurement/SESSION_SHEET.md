# Recording session sheet (Role 6)

Print this or keep it open. Plan about 1.5 hours with two or three people; the sound itself is about 16 minutes.

## Fill in once

| Item | Value |
| --- | --- |
| Date | 24 December 2026, evening (corridor: 25 December, about 01:00) |
| Laptop model | HP Spectre x360 Convertible 14-ea0xxx |
| Phone model | iPhone 14 Pro Max |
| Recording app and version | iPhone Voice Memos, Lossless (ALAC, 48 kHz, mono); iOS version not noted |
| Laptop volume (60–70 %) | 30 %, audio enhancements off (64 % made the level jump, see the end) |
| Quiet room (which, size) | Living room at home, size not measured |
| Corridor or classroom (which, size) | Hallway at home, size not measured |

## 1. Before the session: test the app

Uğur's recordings already decode with 0 errors, so ask him which phone, app and settings he used. The easiest choice is to use the same ones.

App settings: **WAV, 48,000 Hz, mono, unprocessed/raw source, noise suppression off, automatic gain off.**

1. Play `role6_measurement/output/app_test.wav` on the laptop and record it at 0.5 m.
2. Copy the recording to the laptop and run `py role6_measurement/check_phone.py <file>`.
3. Continue only when it says **OK**. If it reports a problem, change that setting and repeat.

## 2. Set up

- [ ] Laptop on a table. It does not move again.
- [ ] Bass boost and other sound effects off. System sounds and notifications off.
- [ ] Volume set and written above. It does not change again, also not in the second place.
- [ ] Tape at 0.5, 1, 2 and 4 m, measured from the laptop speaker to the phone microphone.
- [ ] Phone on a stable surface, same height as the laptop, microphone facing the laptop.
- [ ] Phone in airplane mode.

## 3a. Record, the easy way: 8 recordings, no renaming

| Done | Place | Phone at | Play | Length |
| --- | --- | --- | --- | --- |
| [x] | Quiet room | 0.5 m | `role6_measurement/output/PLAY_quiet.wav` | 3 min |
| [x] | Quiet room | 1 m | the same | 3 min |
| [x] | Quiet room | 2 m (measured 1.98 m) | the same | 3 min |
| [x] | Quiet room | 4 m | the same | 3 min |
| [x] | Corridor | 0.5 m | `role3_transmitter/output/bpsk_100.wav` | 1 min |
| [x] | Corridor | 1 m | the same | 1 min |
| [x] | Corridor | 2 m | the same | 1 min |
| [x] | Corridor | 4 m | the same | 1 min |

Press record, wait 2 s, play, wait 2 s after the end, stop. Record in this order and write down which file is which. `PLAY_quiet.wav` is Role 3's three sounds one after the other, unchanged. Then, for each file:

```
py role6_measurement/easy_session.py add quiet 1 "phone file.m4a"
```

It cuts the recording into the three rates and saves them in `recordings/` with the right names.

## 3b. Record, one file per condition (instead of 3a)

For every row: start recording, wait 2 s, play the file, wait 2 s after it ends, stop, **rename straight away**. Nobody talks or moves.

Play the files from `role3_transmitter/output/`.

### Quiet furnished room

| Done | Distance | Play | Length | Save as |
| --- | --- | --- | --- | --- |
| [ ] | 0.5 m | `bpsk_50.wav` | 1 min 30 s | `quiet_0.5m_50.wav` |
| [ ] | 0.5 m | `bpsk_100.wav` | 55 s | `quiet_0.5m_100_take2.wav` (see note) |
| [ ] | 0.5 m | `bpsk_200.wav` | 37 s | `quiet_0.5m_200.wav` |
| [ ] | 1 m | `bpsk_50.wav` | 1 min 30 s | `quiet_1m_50.wav` |
| [ ] | 1 m | `bpsk_100.wav` | 55 s | `quiet_1m_100.wav` |
| [ ] | 1 m | `bpsk_200.wav` | 37 s | `quiet_1m_200.wav` |
| [ ] | 2 m | `bpsk_50.wav` | 1 min 30 s | `quiet_2m_50.wav` |
| [ ] | 2 m | `bpsk_100.wav` | 55 s | `quiet_2m_100.wav` |
| [ ] | 2 m | `bpsk_200.wav` | 37 s | `quiet_2m_200.wav` |
| [ ] | 4 m | `bpsk_50.wav` | 1 min 30 s | `quiet_4m_50.wav` |
| [ ] | 4 m | `bpsk_100.wav` | 55 s | `quiet_4m_100.wav` |
| [ ] | 4 m | `bpsk_200.wav` | 37 s | `quiet_4m_200.wav` |

**Note:** `quiet_0.5m_100_take1.wav` already exists. Record it again as take 2 unless take 1 was made with the same laptop, phone, volume and room. Otherwise that one point is not comparable with the others.

### Corridor or empty classroom

| Done | Distance | Play | Length | Save as |
| --- | --- | --- | --- | --- |
| [ ] | 0.5 m | `bpsk_100.wav` | 55 s | `corridor_0.5m_100.wav` |
| [ ] | 1 m | `bpsk_100.wav` | 55 s | `corridor_1m_100.wav` |
| [ ] | 2 m | `bpsk_100.wav` | 55 s | `corridor_2m_100.wav` |
| [ ] | 4 m | `bpsk_100.wav` | 55 s | `corridor_4m_100.wav` |

In a classroom, write `classroom` instead of `corridor`.

## 4. Before anyone leaves

1. Copy the files into `recordings/` by USB, Google Drive or email. Never as voice messages.
2. Run `py role6_measurement/measure.py`. It lists any condition still missing and warns about clipping, stereo or a wrong sample rate.
3. Repeat a recording only for a reason you can name (someone talked, wrong file, clipped), and save it as the next take. **Do not repeat one just because its BER is high:** that is a result, and choosing the best take would make the data wrong.

## Things that went wrong

| File | What happened |
| --- | --- |
| `quiet_0.5m_50.wav`, `quiet_0.5m_100_take2.wav`, `quiet_0.5m_200.wav` (24 Dec, laptop volume 64 %) | The level jumps by about 6 dB every 10 s or so although the played sound is steady, so 28 packets were lost. Laptop sound enhancement was on. A 1-minute test with it off (21:14, same place and volume, not counted) still jumped by 6 dB, so that was not the main cause. Automatic level control in the laptop speaker or in the iPhone is suspected, not proven. A second 1-minute test at 30 % volume (21:18, enhancement off, not counted): 60 of 60 packets found, 26 errors in 3,000 bits, level still drifts by about 4 dB. All real recordings are therefore made at 30 %, and these three are repeated as the next take. |
| `quiet_0.5m_50_take2.wav`, `quiet_0.5m_100_take3.wav`, `quiet_0.5m_200_take2.wav` (24 Dec, 30 %) | The path from laptop to phone changed several times during the recording (chirp responses of neighbouring packets differ), so something moved: probably the phone or a person near it. Repeat once with the phone lying still and nobody moving. That repeat counts whatever its result is. |
| `corridor_0.5m_100.wav`, `corridor_1m_100.wav`, `corridor_2m_100.wav` (25 Dec, 30 %) | The sound path changed a little for short moments (chirp responses of some neighbouring packets differ), most in the 2 m recording. The cause is not known. Not repeated; they count. |
| `corridor_4m_100.wav` (25 Dec, 30 %) | The receiver found only 22 of 60 packets, although all packets are in the recording. Not repeated; it counts. |
