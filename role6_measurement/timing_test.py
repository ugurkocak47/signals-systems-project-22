"""Test of a timing fix for the receiver. NOT the official results.

Problem: in some recordings an echo of the preamble is stronger than the direct
sound. receiver.py takes the strongest correlation peak as the packet start, so
it reads every symbol too late or too early.

Idea: shift all packet starts of a file by one common amount and keep the shift
where the 8 known bits come out best (fewest known-bit errors, then the largest
average agreement). The shift never looks at the data bits, so a real receiver
could do the same. The data bits are only used afterwards, to count errors.

receiver.py is not changed. The official table is output/results.csv.

Run:  python timing_test.py        writes output_timing_test/timing_test.csv
"""
import csv
import warnings

import numpy as np

import measure as m
from receiver import (N_KNOWN, PREAMBLE_LEN, S, SYMBOLS_PER_PACKET, load_wav,
                      receive, samples_per_symbol)

MAX_SHIFT = 2400        # samples (50 ms)
STEP = 24               # samples (0.5 ms, one carrier cycle at 2 kHz)
OUT = m.ROOT / "role6_measurement" / "output_timing_test"


def latest_takes():
    """{(place, distance, rate): path} with the highest take number, as in results.csv."""
    with open(m.ROOT / "role6_measurement" / "output" / "results.csv", encoding="utf-8") as f:
        return [(r["place"], float(r["distance_m"]), int(r["rate"]), r["file"])
                for r in csv.DictReader(f) if r["file"]]


def test_file(path, rate, ref):
    """Return (packets, BER as received, chosen shift in ms, BER after the shift)."""
    r = receive(load_wav(path), rate)
    ns = samples_per_symbol(rate)
    known = 2 * np.asarray(S.KNOWN_BITS, float) - 1
    w = 2 * np.pi * S.FC / S.FS
    total = np.concatenate([[0], np.cumsum(r.samples * np.exp(-1j * w * np.arange(len(r.samples))))])
    span = PREAMBLE_LEN + SYMBOLS_PER_PACKET * ns + MAX_SHIFT
    ok = (r.packet_starts > MAX_SHIFT) & (r.packet_starts + span < len(r.samples))
    starts, index = r.packet_starts[ok], r.packet_index[ok]

    def symbols(shift):
        a = starts[:, None] + shift + PREAMBLE_LEN + np.arange(SYMBOLS_PER_PACKET) * ns
        z = total[a + ns] - total[a]
        phase = np.angle((z[:, :N_KNOWN] * known).sum(axis=1))
        return (z * np.exp(-1j * phase)[:, None]).real

    def ber(z):
        bits = z[:, N_KNOWN:] > 0
        # if the first packets were missed, the numbering is off by a constant
        return min(np.mean(bits != ref[index + o]) for o in range(max(1, 60 - int(index.max()))))

    def score(shift):
        k = symbols(shift)[:, :N_KNOWN]
        return np.mean((k > 0) != (known > 0)), -np.mean(k * known) / np.sqrt(np.mean(k ** 2))

    best = min(range(-MAX_SHIFT, MAX_SHIFT + 1, STEP), key=score)
    return len(starts), ber(symbols(0)), best / S.FS * 1000, ber(symbols(best))


def main():
    warnings.simplefilter("ignore")
    ref = m.expected_packets()
    OUT.mkdir(exist_ok=True)
    rows = []
    for place, dist, rate, name in latest_takes():
        n, before, shift, after = test_file(m.ROOT / "recordings" / name, rate, ref)
        rows.append([place, dist, rate, name, n, round(before, 4), shift, round(after, 4)])
        print(f"{place:9s}{dist:4g} m {rate:4d}/s  packets {n:2d}  BER {before:.3f} -> {after:.4f}"
              f"  (shift {shift:+.1f} ms)", flush=True)
    with open(OUT / "timing_test.csv", "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow(["place", "distance_m", "rate", "file", "packets_used",
                      "ber_as_received", "shift_ms", "ber_after_shift"])
        out.writerows(rows)


if __name__ == "__main__":
    main()
