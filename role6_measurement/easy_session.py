"""
Role 6 - the easy way to record: 8 recordings instead of 16, no renaming by hand.

    py easy_session.py make                      write output/PLAY_quiet.wav
    py easy_session.py add quiet 1 <file>        add the phone recording made in the
                                                 quiet room at 1 m
    py easy_session.py add corridor 2 <file>     the same for the corridor, 2 m

Quiet room: play PLAY_quiet.wav once per distance (3 min). It holds bpsk_50,
bpsk_100 and bpsk_200 one after the other, unchanged. "add" finds each part in
the phone recording, cuts it out and saves it in recordings/ under the right name.
Corridor: play Role 3's bpsk_100.wav once per distance.

The phone file may be WAV or lossless M4A (M4A needs ffmpeg).
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import maximum_filter1d

import measure as m
from receiver import S, bandpass, load_wav, packet_length, preamble_correlation

TX = m.ROOT / "role3_transmitter" / "output"
RECORDINGS = m.ROOT / "recordings"
PARTS = {"quiet": (50, 100, 200), "corridor": (100,), "classroom": (100,)}
STEP = 48                 # search in 1 ms steps
DRIFT_S = 0.03            # allowed timing drift between laptop and phone clocks
MIN_FOUND = 0.5           # at least half of the chirps must be where we expect them


def part_lengths(rates):
    return [2 * round(S.FS * S.FILE_SILENCE) + 60 * packet_length(r) for r in rates]


def chirp_positions(rates) -> np.ndarray:
    """Where every packet starts in the played sound, in samples."""
    out, offset = [], 0
    for rate, length in zip(rates, part_lengths(rates)):
        out.append(offset + round(S.FS * S.FILE_SILENCE) + np.arange(60) * packet_length(rate))
        offset += length
    return np.concatenate(out)


def find_start(x: np.ndarray, rates):
    """Return (sample where the played sound starts, share of chirps found).

    A chirp gives a sharp peak in the correlation. We slide the known pattern of
    chirp times over the recording and take the position where most of them match.
    """
    env = preamble_correlation(bandpass(x))
    env = env[: len(env) // STEP * STEP].reshape(-1, STEP).max(axis=1)     # 1 ms steps
    # Compare with the surroundings, so quiet and loud recordings work alike.
    hit = env > 4 * np.median(env)
    env = maximum_filter1d(np.where(hit, env, 0), 2 * round(DRIFT_S * S.FS / STEP) + 1)
    pos = np.round(chirp_positions(rates) / STEP).astype(int)
    starts = np.arange(-round(S.FS * S.FILE_SILENCE) // STEP, len(env) - pos[-1])
    if len(starts) == 0:
        return 0, 0.0
    score = np.zeros(len(starts))
    found = np.zeros(len(starts))
    for p in pos:
        idx = starts + p
        good = (idx >= 0) & (idx < len(env))
        v = np.where(good, env[np.clip(idx, 0, len(env) - 1)], 0)
        score += v
        found += v > 0
    flat = np.flatnonzero(score >= score.max() * 0.999)     # middle of the flat top
    best = int(flat[len(flat) // 2])
    return int(starts[best]) * STEP, float(found[best] / len(pos))


def read_any(path: Path) -> np.ndarray:
    """Read WAV directly, anything else through ffmpeg."""
    if path.suffix.lower() == ".wav":
        return load_wav(path)
    with tempfile.TemporaryDirectory() as t:
        wav = Path(t) / "a.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar",
                        str(S.FS), "-c:a", "pcm_s16le", str(wav)], check=True)
        return load_wav(wav)


def next_name(folder: Path, stem: str) -> Path:
    """Never overwrite: use _take2, _take3, ... if the condition already exists."""
    taken = [i["take"] for i in (m.parse_recording_name(p.name) for p in folder.glob("*.wav"))
             if i and not i["hi"] and f"{i['place'].lower()}_{i['distance_m']:g}m_{i['rate']}" == stem]
    return folder / (f"{stem}_take{max(taken) + 1}.wav" if taken else f"{stem}.wav")


def add(place: str, distance: float, path: Path, folder: Path = RECORDINGS):
    """Cut one phone recording into its parts. Returns the files written."""
    rates = PARTS[place]
    x = read_any(path)
    need = sum(part_lengths(rates)) / S.FS
    print(f"{path.name}: {len(x) / S.FS:.0f} s long, the played sound is {need:.0f} s")
    start, share = find_start(x, rates)
    if share < MIN_FOUND:
        print(f"  NOT ADDED: only {share:.0%} of the packets were found. Wrong sound, "
              "stopped too early, or too quiet?")
        return []
    print(f"  sound starts at {start / S.FS:.1f} s, {share:.0%} of the packets found")
    out = []
    for rate, length in zip(rates, part_lengths(rates)):
        piece = x[max(0, start): max(0, start + length)]
        target = next_name(folder, f"{place}_{distance:g}m_{rate}")
        wavfile.write(target, S.FS, np.rint(np.clip(piece, -1, 1) * 32767).astype(np.int16))
        print("  saved", target.name)
        out.append(target)
        start += length
    return out


def make() -> Path:
    out = m.HERE / "output" / "PLAY_quiet.wav"
    out.parent.mkdir(exist_ok=True)
    data = np.concatenate([wavfile.read(TX / f"bpsk_{r}.wav")[1] for r in PARTS["quiet"]])
    wavfile.write(out, S.FS, data)
    print(f"Wrote {out} ({len(data) / S.FS / 60:.1f} minutes)")
    return out


def main(argv) -> int:
    if argv == ["make"]:
        make()
        return 0
    if len(argv) == 4 and argv[0] == "add" and argv[1] in PARTS \
            and argv[2] in [f"{d:g}" for d in m.DISTANCES]:
        return 0 if add(argv[1], float(argv[2]), Path(argv[3])) else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
