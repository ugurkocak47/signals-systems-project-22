# Phone recordings

Each file is a phone recording of a test sound played by a laptop. You mostly hear short beeps: they carry the bits we sent. The results are in [role6_measurement](../role6_measurement/README.md).

## How to read a file name

`quiet_1m_100.wav` = quiet living room, phone 1 m from the laptop, 100 symbols per second.

| Part | Meaning |
| --- | --- |
| `quiet` or `corridor` | The place: living room or hallway |
| `0.5m`, `1m`, `2m`, `4m` | Distance from the laptop speaker to the phone |
| `50`, `100`, `200` | Speed: symbols (here: bits) per second |
| `take2`, `take3`, `take4` | A repeat of the same test. The highest take counts |
| `hi` | A recording of the short message "Hi" instead of the test bits |

## Which files count

The results table uses these 16 files:

| Place | 0.5 m | 1 m | 2 m | 4 m |
| --- | --- | --- | --- | --- |
| Living room, 50 | `quiet_0.5m_50_take3` | `quiet_1m_50` | `quiet_2m_50` | `quiet_4m_50` |
| Living room, 100 | `quiet_0.5m_100_take4` | `quiet_1m_100` | `quiet_2m_100` | `quiet_4m_100` |
| Living room, 200 | `quiet_0.5m_200_take3` | `quiet_1m_200` | `quiet_2m_200` | `quiet_4m_200` |
| Hallway, 100 | `corridor_0.5m_100` | `corridor_1m_100` | `corridor_2m_100` | `corridor_4m_100` |

The other files are:

- **The first two tries at 0.5 m** (6 files). In the first, the sound level jumped. In the second, something moved. We keep them to show what was repeated. Details are in the [session sheet](../role6_measurement/SESSION_SHEET.md).
- **The team's first test recordings**, made with another setup: `quiet_0.5m_100_take1` and `quiet_0.5m_100_hi_take1`.
