# Recording log: how the recordings were made

## Setup

| Item | Value |
| --- | --- |
| Date | Living room: evening of 24 December 2026. Hallway: 25 December, about 01:00 |
| Laptop | HP Spectre x360 Convertible 14-ea0xxx |
| Laptop sound | Volume 30 %, audio enhancements off |
| Phone | iPhone 14 Pro Max |
| Recording app | iPhone Voice Memos, set to Lossless (48 kHz, mono) |
| Places | Living room and hallway at home. The sizes were not measured |

## What was recorded

| Place | Distance | Sound that was played | Length |
| --- | --- | --- | --- |
| Living room | 0.5 m | all three speeds, one after the other | 3 min |
| Living room | 1 m | the same | 3 min |
| Living room | 2 m (measured 1.98 m) | the same | 3 min |
| Living room | 4 m | the same | 3 min |
| Hallway | 0.5 m | 100 symbols/s | 1 min |
| Hallway | 1 m | the same | 1 min |
| Hallway | 2 m | the same | 1 min |
| Hallway | 4 m | the same | 1 min |

The sounds are Role 3's files, unchanged. `easy_session.py` cut each living room recording into three files, one for each speed.

## Our rule for repeating a recording

We repeat a recording only for a reason we can name, for example when something moved. We never repeat one just because it has many errors: that is a result too, and picking the best try would make the data wrong.

## What went wrong

| Recording | What happened | What we did |
| --- | --- | --- |
| Living room, 0.5 m, first try (`quiet_0.5m_50`, `quiet_0.5m_100_take2`, `quiet_0.5m_200`) | The volume was 64 %. The recorded loudness jumped by about 6 dB, and 28 packets were lost. Turning off the laptop's audio enhancements did not fix it. At 30 % volume a short test was much better | Set the volume to 30 % for all other recordings, and repeated this one |
| Living room, 0.5 m, second try (`quiet_0.5m_50_take2`, `quiet_0.5m_100_take3`, `quiet_0.5m_200_take2`) | Something moved during the recording, probably the phone or a person near it | Repeated it once more. We decided before the third try that it would count, whatever the result |
| Hallway, 0.5, 1 and 2 m | The path of the sound changed a little for short moments, most at 2 m. The cause is not known | Not repeated. These recordings count |
| Hallway, 4 m | The receiver found only 22 of the 60 packets, although all of them are in the recording | Not repeated. This recording counts |

We do not know for sure why the loudness changed. The laptop speaker or the phone probably adjusts it by itself.
