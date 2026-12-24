"""
Tests for Role 6 (plain script, no pytest needed).

    py test_measure.py              all tests (about 1.5 minutes)
    py test_measure.py counting     one test: counting, noise or phone

All sound here is simulated and stays in a temporary folder. Nothing is
written to recordings/ or output/, so it cannot be mixed up with real data.
To look at the simulated table and plots:  py test_measure.py noise DIR
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile

import check_phone
import measure as m
from channel import simulate_channel
from receiver import packet_length
from transmitter import waveform

S = m.S
SENT = m.expected_packets().ravel()


def save(path, x, fs=S.FS):
    wavfile.write(path, fs, np.rint(np.clip(x, -1, 1) * 32767).astype(np.int16))


def flipped(rate, positions):
    """Transmission in which exactly the bits at `positions` are wrong."""
    bits = SENT.copy()
    bits[list(positions)] ^= 1
    return waveform(bits, rate) * 0.5


def ok(name, condition):
    print(f"{'PASS' if condition else 'FAIL'}  {name}")
    return bool(condition)


def test_counting(tmp: Path) -> bool:
    """Files with a known number of errors must give exactly that number."""
    L, first = packet_length(100), S.FS
    rng = np.random.default_rng(0)
    save(tmp / "quiet_0.5m_50.wav", flipped(50, []))
    save(tmp / "quiet_1m_100_take1.wav", flipped(100, range(100)))         # replaced by take 2
    save(tmp / "quiet_1m_100_take2.wav", flipped(100, [0, 7, 1500, 2999]))
    x = flipped(100, [60, 505])                                            # 505 is in packet 10
    x[first + 10 * L: first + 11 * L] = 0                                  # packet 10 is lost
    save(tmp / "quiet_2m_100.wav", x)
    x = flipped(100, [60, 61, 62])
    x[first: first + L] = 0                                                # first packet is lost
    save(tmp / "quiet_4m_100.wav", x)
    x = flipped(200, rng.choice(3000, 150, replace=False))
    save(tmp / "quiet_4m_200.wav", np.column_stack([x, x]))                # stereo
    save(tmp / "classroom_1m_100.wav", flipped(100, [5]) * 4)              # clipped
    save(tmp / "corridor_2m_100.wav", rng.normal(0, 0.01, 60 * S.FS))      # only noise
    save(tmp / "quiet_0.5m_100_hi.wav", flipped(100, []))                  # must be ignored
    save(tmp / "quiet_3m_100.wav", flipped(100, []))                       # not a planned condition
    save(tmp / "my recording.wav", flipped(100, []))                       # bad name

    takes, table = m.run(tmp, tmp / "out", "SIMULATED: ")
    t = {(r["group"], r["distance_m"], r["rate"]): r for r in table}
    a, b, c, d, e = (t["quiet", 0.5, 50], t["quiet", 1, 100], t["quiet", 2, 100],
                     t["quiet", 4, 100], t["quiet", 4, 200])
    f, g = t["echo", 1, 100], t["echo", 2, 100]
    print()
    return all([
        ok("table has 16 rows", len(table) == 16),
        ok("no errors is reported as 'below about 0.001'",
           a["bit_errors"] == 0 and m.ber_text(a) == "below about 0.001"),
        ok("4 flipped bits give 4 errors, latest take is used",
           b["bit_errors"] == 4 and b["take"] == 2 and b["bits_compared"] == 3000),
        ok("lost packet costs only its own 50 bits",
           (c["bit_errors"], c["bits_compared"], c["packets_missed"]) == (1, 2950, 1)),
        ok("lost first packet: numbering is corrected",
           (d["bit_errors"], d["bits_compared"], d["packets_missed"]) == (3, 2950, 1)
           and "shifted by 1" in d["warnings"]),
        ok("stereo: 150 errors, BER 0.05, warning shown",
           e["bit_errors"] == 150 and e["ber"] == 0.05 and "stereo" in e["warnings"]),
        ok("clipping is reported", f["bit_errors"] == 1 and "clipped" in f["warnings"]),
        ok("a noise-only file never looks like a good result",
           g["status"] == "no packets found" or "not reliable" in g["warnings"]),
        ok("hi, unplanned and badly named files are ignored", len(takes) == 8),
        ok("95 % interval contains the BER", e["ber_low95"] < 0.05 < e["ber_high95"]),
    ])


def test_noise(tmp: Path) -> bool:
    """All 16 conditions through Role 4's fake channel. The SNR values are
    invented to exercise the plots; they are not a prediction of the real link."""
    rng = np.random.default_rng(3)
    clean = {r: waveform(SENT, r) for r in S.RATES}
    good = True
    truth = {}
    for (group, dist, rate), snr in zip(m.CONDITIONS, np.repeat([-10, -16, -19, -21, -14], [3, 3, 3, 3, 4])):
        y, info = simulate_channel(clean[rate], snr, rng=rng)
        save(tmp / f"{'quiet' if group == 'quiet' else 'corridor'}_{dist:g}m_{rate}.wav",
             y / np.abs(y).max() * 0.9)
        truth[group, dist, rate] = info.snr_db
    _, table = m.run(tmp, tmp / "out", "SIMULATED: ")
    good &= ok("all 16 conditions measured", all(r["status"] == "measured" for r in table))
    # Role 4's SNR covers 0-24 kHz, ours the 3 kHz wide receiver band: +9 dB.
    # The band filter removes a little of the signal too, so allow 1.5 dB.
    diff = [r["snr_db"] - truth[r["group"], r["distance_m"], r["rate"]] - 10 * np.log10(24000 / 3000)
            for r in table]
    good &= ok(f"measured SNR agrees with the simulated one (worst {max(map(abs, diff)):.1f} dB off)",
               max(map(abs, diff)) < 1.5)
    return good


def test_phone(tmp: Path) -> bool:
    x = check_phone.make_signal() * 0.3
    noise = np.random.default_rng(5).normal(0, 0.0005, len(x))
    save(tmp / "good.wav", x + noise)
    level = np.sqrt(np.convolve(x ** 2, np.ones(4800) / 4800, "same"))
    save(tmp / "agc.wav", 0.2 * x / np.maximum(level, 0.01) + noise)       # evens out the level
    fade = np.exp(-(np.arange(len(x)) % (3 * S.FS)) / S.FS)
    save(tmp / "suppressed.wav", x * fade + noise)
    save(tmp / "rate.wav", (x + noise)[::2], S.FS // 2)
    return all([ok("honest phone recording is accepted", check_phone.check(tmp / "good.wav")),
                ok("automatic gain is detected", not check_phone.check(tmp / "agc.wav")),
                ok("fading tone is detected", not check_phone.check(tmp / "suppressed.wav")),
                ok("wrong sample rate is detected", not check_phone.check(tmp / "rate.wav"))])


def main() -> int:
    tests = {"counting": test_counting, "noise": test_noise, "phone": test_phone}
    names = sys.argv[1:2] or list(tests)
    if names[0] not in tests:
        print(__doc__)
        return 2
    with tempfile.TemporaryDirectory() as t:
        base = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(t)
        results = []
        for test in (tests[n] for n in names):
            folder = base / test.__name__
            folder.mkdir(parents=True, exist_ok=True)
            print(f"\n=== {test.__name__} ===")
            results.append(test(folder))
    print("\nALL TESTS PASS" if all(results) else "\nSOME TESTS FAILED")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
