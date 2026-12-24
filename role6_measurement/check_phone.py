"""
Role 6 - test the recording app before the real session.

    py check_phone.py make              write output/app_test.wav (play this on the laptop)
    py check_phone.py <recording.wav>   check the phone's recording of it

app_test.wav is a 2 kHz tone (our carrier) at four levels, 3 s each:

    0 dB  ->  -10 dB  ->  -20 dB  ->  0 dB

An honest recorder shows the same steps. Automatic gain makes the quiet parts
too loud, and noise suppression makes a steady tone fade away, so both show up
as wrong numbers here.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "role4_receiver"))
from receiver import PREAMBLE_LEN, S, bandpass, load_wav, preamble_correlation  # noqa: E402
from transmitter import preamble  # noqa: E402

STEPS_DB = (0, -10, -20, 0)
STEP_S = 3.0
STEP_TOL_DB = 3.0      # allowed error of each level step
FADE_TOL_DB = 2.0      # allowed level change inside one step
MIN_SNR_DB = 10.0      # the quietest step must stand this far above the noise


def make_signal() -> np.ndarray:
    t = np.arange(round(S.FS * STEP_S)) / S.FS
    tone = S.AMPLITUDE * np.cos(2 * np.pi * S.FC * t)
    gap = np.zeros(S.FS)
    return np.concatenate([gap, preamble(), np.zeros(S.FS // 2)]
                          + [tone * 10 ** (db / 20) for db in STEPS_DB] + [gap])


def tone_db(x: np.ndarray) -> float:
    """Level of the 2 kHz component of x, in dB."""
    n = np.arange(len(x))
    c = np.mean(x * np.exp(-2j * np.pi * S.FC * n / S.FS)) * 2
    return float(20 * np.log10(abs(c) + 1e-12))


def check(path) -> bool:
    """Print a report. Returns True if the app is good enough for the session."""
    problems = []
    fs, data = wavfile.read(path)
    channels = 1 if data.ndim == 1 else data.shape[1]
    raw = load_wav(path)
    peak = float(np.max(np.abs(raw))) if len(raw) else 0.0
    print(f"{Path(path).name}: {fs} Hz, {channels} channel(s), {data.dtype}, "
          f"{len(raw) / S.FS:.1f} s, peak {peak:.2f} of full scale")
    if fs != S.FS:
        problems.append(f"sample rate is {fs} Hz, set the app to {S.FS} Hz")
    if channels != 1:
        problems.append("recording is stereo, set the app to mono")
    if peak >= 0.99:
        problems.append("recording is clipped (too loud): lower the laptop volume")

    needed = round(S.FS * (S.PREAMBLE_DURATION + 0.5 + STEP_S * len(STEPS_DB)))
    if len(raw) < needed:
        print("  PROBLEM: recording is shorter than app_test.wav")
        return False
    x = bandpass(raw)
    # The chirp must be early enough for the whole test to fit after it.
    start = int(np.argmax(preamble_correlation(x)[: len(x) - needed + 1]))
    first = start + PREAMBLE_LEN + S.FS // 2
    n = round(S.FS * STEP_S)

    noise = tone_db_noise(x, start)
    levels = []
    for k, want in enumerate(STEPS_DB):
        seg = x[first + k * n: first + (k + 1) * n]
        early = tone_db(seg[round(0.2 * S.FS): round(0.7 * S.FS)])
        late = tone_db(seg[-round(0.7 * S.FS): -round(0.2 * S.FS)])
        levels.append((early + late) / 2)
        got = levels[k] - levels[0]
        print(f"  step {k + 1}: sent {want:+4d} dB, recorded {got:+6.1f} dB, "
              f"change inside the step {late - early:+5.1f} dB")
        if abs(got - want) > STEP_TOL_DB:
            problems.append(f"step {k + 1} should be {want} dB but is {got:.1f} dB: "
                            "automatic gain or sound enhancement may be on")
        if abs(late - early) > FADE_TOL_DB:
            problems.append(f"level changes by {late - early:.1f} dB inside step {k + 1}: "
                            "noise suppression or automatic gain may be on")
    if min(levels) - noise < MIN_SNR_DB:
        problems.append("the quietest step is close to the noise: move closer and repeat")

    for p in problems:
        print("  PROBLEM:", p)
    print("  RESULT:", "do not use these settings yet" if problems else "OK, use this app and these settings")
    return not problems


def tone_db_noise(x: np.ndarray, start: int) -> float:
    """In-band noise level just before the chirp, on the same scale as tone_db."""
    seg = x[max(0, start - S.FS // 2): max(0, start - S.FS // 20)]
    if len(seg) < S.FS // 20:
        return -np.inf
    return float(20 * np.log10(np.sqrt(2) * np.sqrt(np.mean(seg ** 2)) + 1e-12))


def main(argv) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    if argv[0] == "make":
        out = HERE / "output" / "app_test.wav"
        out.parent.mkdir(exist_ok=True)
        wavfile.write(out, S.FS, np.rint(make_signal() * 32767).astype(np.int16))
        print("Wrote", out)
        return 0
    return 0 if check(argv[0]) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
