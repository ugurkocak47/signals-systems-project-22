# AI use in Role 6 (measurement)

Tool: Claude Code (Anthropic, model Claude Opus 5.6), December 2026.

## What the AI did

- Read the work plan and the code of Roles 3 and 4.
- Wrote all code in this folder: `check_phone.py`, `measure.py`, `test_measure.py`, `timing_test.py`.
- Wrote `easy_session.py` (splits long recordings) and `simulate_room.py` (a prediction with a simulated room, stored apart in `output_simulated/` and marked SIMULATED).
- Wrote `README.md`, `SESSION_SHEET.md`, this file, and the draft text in `REPORT.md`.
- Ran the tests on simulated sound, and ran `measure.py` on the one real test recording available at that time (`quiet_0.5m_100_take1.wav`). Later ran it on all 16 recordings and wrote the results into `REPORT.md`.
- During the session on 24-25 December: played the test sounds on the laptop, set the volume and switched off the audio enhancement, checked every recording and said which ones had to be repeated (reasons are in `SESSION_SHEET.md`).
- Found the timing problem at 1 and 2 m, wrote `timing_test.py` to test a fix, and drafted a message to Role 4 about it.

## What the AI did not do

- It made no recordings and invented no results. Every number in `output/results.csv` comes from a file in `recordings/`.

## Choices made by the AI (worth reviewing in the group)

- With no errors, the limit is 3/n (95 % confidence).
- Lost packets are listed separately and are not counted in the BER.
- If there are several takes, the highest take number is used.
- The app test uses a 2 kHz tone at 0, -10, -20 and 0 dB and accepts steps within 3 dB.

## What the student did

- Made all recordings for the 16 conditions with an iPhone 14 Pro Max, in the living room and the hallway.
- Set up the laptop and the phone at 0.5, 1, 2 and 4 m, measured the distances and kept the room quiet.
- Repeated the 0.5 m recording when it was not good.
- Named the recordings and sent them to the laptop.
