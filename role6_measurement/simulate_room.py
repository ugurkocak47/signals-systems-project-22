"""
Role 6 - PREDICTION of the 16 conditions with a simulated room. NOT measurements.

    py simulate_room.py        writes output_simulated/

Every file and plot made here says SIMULATED. Use it to see what the finished
table and plots look like, and to compare the real results with a prediction.
It must not be handed in as the measured result of brief item 7.

Model
  * The room is a box. Each reflection is a mirror image of the speaker: it arrives
    later (distance / 343 m/s) and weaker (1 / distance, times the wall reflection
    factor for every bounce).
  * Quiet room: the echo time (RT60 about 0.29 s) and the noise (46 dB below the
    signal) were read from the real recording quiet_0.5m_100_take1.wav. The noise is
    then kept the same everywhere. The clock offset is that recording's 18 ppm.
  * Corridor: its size and RT60 = 1.2 s are assumptions. So is the quiet room's size.
  * In a room, moving the phone a few centimetres changes a 2 kHz tone a lot. Each
    condition is therefore simulated at 8 phone positions with 1,000 bits each.
    The BER is that of all bits together, the bars show the middle half of the positions.
  * Not included: speaker and microphone response, distortion, people, furniture.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.signal import fftconvolve

import measure as m
from receiver import S, bandpass, load_wav, packet_length, receive

C = 343.0
SNR_DB, PPM = 46.0, 18.3
POSITIONS, PACKETS = 8, 20
# size (m), RT60 (s), speaker position (m); the phone is further along x
ROOMS = {"quiet": ((6.0, 4.0, 2.7), 0.29, (0.9, 1.7, 0.9)),
         "corridor": ((20.0, 2.5, 3.0), 1.2, (3.1, 1.1, 0.9))}
LABEL = "SIMULATED, not measured: "


def impulse_response(place: str, distance: float, shift) -> np.ndarray:
    """Room response for a phone at `distance`; shift = (dx, dy) moves the whole setup."""
    size, rt60, src = ROOMS[place]
    size = np.array(size)
    src = np.array(src) + [shift[0], shift[1], 0]
    mic = src + np.array([1.0, 0.1, 0.03]) / np.sqrt(1.0109) * distance
    volume = size.prod()
    surface = 2 * (size[0] * size[1] + size[0] * size[2] + size[1] * size[2])
    beta = np.sqrt(np.exp(-0.161 * volume / (surface * rt60)))      # Eyring
    reach = C * rt60 * 0.7                              # down to about -40 dB
    axes = []
    for k in range(3):                                  # image positions along each axis
        n = np.arange(-int(reach / (2 * size[k])) - 1, int(reach / (2 * size[k])) + 2)
        pos = np.concatenate([2 * n * size[k] + src[k], 2 * n * size[k] - src[k]]) - mic[k]
        bounces = np.concatenate([np.abs(2 * n), np.abs(2 * n - 1)])
        axes.append((pos, bounces))
    (px, bx), (py, by), (pz, bz) = axes
    d = np.sqrt(px[:, None, None] ** 2 + py[None, :, None] ** 2 + pz[None, None, :] ** 2).ravel()
    b = (bx[:, None, None] + by[None, :, None] + bz[None, None, :]).ravel()
    keep = d < reach
    d, b = d[keep], b[keep]
    return np.bincount(np.round(d / C * S.FS).astype(int), weights=beta ** b / d)


def main(out=m.HERE / "output_simulated") -> list:
    rng = np.random.default_rng(22)
    ref = m.expected_packets()[:PACKETS]
    sent = {}
    for rate in S.RATES:                                # first 20 packets, on the phone's clock
        x = load_wav(m.ROOT / "role3_transmitter" / "output" / f"bpsk_{rate}.wav")
        x = x[: S.FS + PACKETS * packet_length(rate)]
        n = np.arange(int(len(x) / (1 + PPM * 1e-6)) - 1)
        sent[rate] = CubicSpline(np.arange(len(x)), x)(n * (1 + PPM * 1e-6))
    shifts = rng.uniform(-0.3, 0.3, (POSITIONS, 2))

    # Noise: SNR_DB below the data symbols at 0.5 m, in the receiver's band.
    a = round(S.FS * (S.FILE_SILENCE + S.PREAMBLE_DURATION + 0.05))
    level = np.mean([np.mean(bandpass(fftconvolve(
        sent[100][: a + S.FS], impulse_response("quiet", 0.5, s)))[a: a + S.FS // 2] ** 2)
        for s in shifts])
    unit = np.mean(bandpass(rng.normal(0, 1, 10 * S.FS)) ** 2)
    sigma = np.sqrt(level / 10 ** (SNR_DB / 10) / unit)

    def one(job):
        place, distance, rates, shift, seed = job
        h, noise, result = impulse_response(place, distance, shift), np.random.default_rng(seed), []
        for rate in rates:
            y = fftconvolve(sent[rate], h)
            r = receive(y + noise.normal(0, sigma, len(y)), rate)
            if not len(r.packet_index):
                result.append((rate, 0, 0, PACKETS, np.nan))
                continue
            offsets = range(max(1, PACKETS - int(r.packet_index.max())))
            errors, n, missed, _ = min((m.compare_packets(r, ref, o) for o in offsets),
                                       key=lambda c: c[0])
            result.append((rate, errors, n, len(missed), m.link_snr_db(r)))
        return place, distance, result

    jobs = [(place, d, rates, s, 1000 * k + round(10 * d))
            for place, rates in (("quiet", S.RATES), ("corridor", (100,)))
            for d in m.DISTANCES for k, s in enumerate(shifts)]
    with ThreadPoolExecutor(3) as pool:
        done = list(pool.map(one, jobs))

    table = []
    for group, distance, rate in m.CONDITIONS:
        place = "quiet" if group == "quiet" else "corridor"
        runs = [r for p, d, rs in done if (p, d) == (place, distance) for r in rs if r[0] == rate]
        errors, n = sum(r[1] for r in runs), sum(r[2] for r in runs)
        note = f"SIMULATED, {POSITIONS} phone positions"
        row = {"group": group, "place": place, "distance_m": distance, "rate": rate,
               "status": "measured" if n else "no packets found", "file": "(simulated)", "take": "",
               "bits_compared": n, "bit_errors": errors, "ber": "", "ber_low95": "", "ber_high95": "",
               "packets_missed": sum(r[3] for r in runs), "snr_db": "", "clock_ppm": "", "warnings": note}
        if n:
            each = [r[1] / r[2] for r in runs if r[2]]
            ber = errors / n
            low, high = np.percentile(each, [25, 75])
            row.update(ber=ber, ber_low95=min(low, ber), ber_high95=max(high, ber) if errors else 3 / n)
            snr = [r[4] for r in runs if np.isfinite(r[4])]
            row["snr_db"] = round(float(np.median(snr)), 1) if snr else ""
        table.append(row)
        print(f"{place} {distance:g} m {rate}/s: BER {m.ber_text(row)}, per position "
              + " ".join(f"{r[1] / r[2]:.3f}" if r[2] else "-" for r in runs))
    write(out, table)
    return table


def write(out, table) -> None:
    out.mkdir(exist_ok=True)
    lines = ["# SIMULATED, not measured: predicted BER of the acoustic link", "",
             "Made by `simulate_room.py`. These are not results of brief item 7.", "",
             "| Place | Distance (m) | Rate (symbols/s) | Simulated BER | Middle half of 8 phone positions "
             "| Missed packets (of 160) |", "| --- | --- | --- | --- | --- | --- |"]
    with open(out / "SIMULATED_results.csv", "w", encoding="utf-8") as f:
        f.write("simulated_not_measured,place,distance_m,rate,ber,position_q25,position_q75,packets_missed_of_160\n")
        for r in table:
            f.write(",".join(str(v) for v in ("SIMULATED", r["place"], r["distance_m"], r["rate"], r["ber"],
                                              r["ber_low95"], r["ber_high95"], r["packets_missed"])) + "\n")
            span = f"{r['ber_low95']:.2g} to {r['ber_high95']:.2g}" if r["bit_errors"] else "-"
            lines.append(f"| {r['place']} | {r['distance_m']:g} | {r['rate']} | {m.ber_text(r)} | {span} "
                         f"| {r['packets_missed']} |")
    (out / "SIMULATED_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    m.draw_both(out, table, LABEL, prefix="SIMULATED_")


if __name__ == "__main__":
    main()