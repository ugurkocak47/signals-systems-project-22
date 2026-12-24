"""
Role 6 - BER of the real acoustic link.

    py measure.py                 decode everything in ../recordings/ and write
                                  the results table and the two plots to output/
    py measure.py --recordings DIR --out DIR     use other folders

Output files:
    results.csv            one row per planned condition (16 rows)
    results.md             the same table, ready to paste into the report
    all_takes.csv          every recording, including repeated takes
    ber_vs_distance.png    BER against distance
    ber_vs_rate.png        BER against symbol rate

Decoding is done by Role 4's receiver, and the packet comparison and file-name
rules come from Role 4's test script, so both roles always count the same way.

Rules used here:
  * BER = wrong bits / compared bits. Bits of missed packets were never received,
    so they are not in the BER; they are shown in their own column.
  * With zero errors in n bits we report "BER below about 3/n" (95 % confidence),
    never "BER = 0". For n = 3000 that is 0.001.
  * If a condition was recorded more than once, the highest take number counts.
"""
from __future__ import annotations

import argparse
import csv
import sys
import warnings
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.stats import beta

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "role4_receiver"))
from receiver import (PREAMBLE_LEN, S, SYMBOLS_PER_PACKET, load_wav,  # noqa: E402
                      receive, samples_per_symbol)
from test_receiver import (compare_packets, expected_packets,  # noqa: E402
                           parse_recording_name)

DISTANCES = (0.5, 1.0, 2.0, 4.0)
# The second place may be named after whichever room was used.
PLACES = {"quiet": "quiet", "corridor": "echo", "classroom": "echo", "class-room": "echo"}
PLACE_LABEL = {"quiet": "Quiet room", "echo": "Corridor / classroom"}
CONDITIONS = ([("quiet", d, r) for d in DISTANCES for r in (50, 100, 200)]
              + [("echo", d, 100) for d in DISTANCES])

FIELDS = ["place", "distance_m", "rate", "status", "file", "take", "bits_compared",
          "bit_errors", "ber", "ber_low95", "ber_high95", "packets_missed",
          "snr_db", "clock_ppm", "warnings"]


# ---------------------------------------------------------------------------
# One recording
# ---------------------------------------------------------------------------
def ber_interval(errors: int, n: int):
    """95 % limits for the BER.

    No errors: (0, 3/n), the usual "rule of three". Otherwise Clopper-Pearson.
    It assumes independent errors; real errors come in bursts, so the true
    uncertainty is somewhat larger.
    """
    if errors == 0:
        return 0.0, min(1.0, 3 / n)
    high = 1.0 if errors == n else float(beta.ppf(0.975, errors + 1, n - errors))
    return float(beta.ppf(0.025, errors, n - errors + 1)), high


def link_snr_db(r) -> float:
    """Signal-to-noise ratio in the 500-3500 Hz band, in dB.

    Signal + noise is measured during the data bits, noise in the second half
    of the silent gap after each packet. Echo still ringing in the gap counts
    as noise, so in an echoing room this number is a little too low.
    """
    data = SYMBOLS_PER_PACKET * samples_per_symbol(r.rate)
    gap = round(S.FS * S.PACKET_SILENCE)
    on, off = [], []
    for p in r.packet_starts:
        a = p + PREAMBLE_LEN
        b = a + data
        quiet = r.samples[b + gap // 2: b + gap - gap // 10]
        if len(quiet) < gap // 4:
            continue
        on.append(np.mean(r.samples[a:b] ** 2))
        off.append(np.mean(quiet ** 2))
    if not on:
        return np.nan
    noise = np.median(off)
    signal = np.median(on) - noise
    if signal <= 0:
        return np.nan
    return float(min(10 * np.log10(signal / max(noise, 1e-20)), 99.0))


def measure(path: Path, info: dict) -> dict:
    """Decode one recording of bpsk_<rate>.wav and count its errors."""
    notes = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")      # extra WAV chunks, resampling: reported below
        fs, data = wavfile.read(path)
        x = load_wav(path)
        r = receive(x, info["rate"])
    if fs != S.FS:
        notes.append(f"{fs} Hz, not {S.FS} Hz")
    if data.ndim > 1:
        notes.append("stereo")
    if len(x) and np.mean(np.abs(x) >= 0.99) > 1e-5:
        notes.append("clipped")

    ref = expected_packets()
    row = {"place": info["place"], "distance_m": info["distance_m"], "rate": info["rate"],
           "file": path.name, "take": info["take"], "bits_compared": 0, "bit_errors": "",
           "ber": "", "ber_low95": "", "ber_high95": "", "packets_missed": len(ref),
           "snr_db": "", "clock_ppm": "", "status": "no packets found"}
    if len(r.packet_index):
        # Same rule as Role 4's test C: if the first packet may be missing, use
        # the numbering offset with the fewest errors, and say so.
        offsets = range(max(1, len(ref) - int(r.packet_index.max())))
        scores = [compare_packets(r, ref, o) for o in offsets]
        best = int(np.argmin([s[0] for s in scores]))
        errors, n, missed, outside = scores[best]
        if best:
            notes.append(f"numbering shifted by {best}")
        if outside:
            notes.append(f"{outside} extra packets")
        if len(missed) > len(ref) // 2:
            notes.append("most packets missed, BER not reliable")
        if n:
            low, high = ber_interval(errors, n)
            snr = link_snr_db(r)
            row.update(status="measured", bits_compared=n, bit_errors=errors, ber=errors / n,
                       ber_low95=low, ber_high95=high, packets_missed=len(missed),
                       snr_db=round(snr, 1) if np.isfinite(snr) else "",
                       clock_ppm=round(float(r.clock_ppm), 1) if np.isfinite(r.clock_ppm) else "")
    row["warnings"] = "; ".join(notes)
    return row


# ---------------------------------------------------------------------------
# All recordings
# ---------------------------------------------------------------------------
def collect(folder: Path):
    """Return (all takes, table with one row per planned condition)."""
    takes = []
    for path in sorted(folder.glob("*")):
        if path.suffix.lower() != ".wav":
            if path.is_file():
                print(f"SKIP {path.name}: not a .wav file")
            continue
        info = parse_recording_name(path.name)
        if info is None:
            print(f"SKIP {path.name}: name should look like quiet_1m_100.wav")
            continue
        if info["hi"]:
            continue                          # the "Hi" test is Role 4's, not a condition
        group = PLACES.get(info["place"].lower())
        if (group, info["distance_m"], info["rate"]) not in CONDITIONS:
            print(f"SKIP {path.name}: not one of the 16 planned conditions")
            continue
        try:
            row = measure(path, info)
        except (ValueError, EOFError) as exc:
            print(f"SKIP {path.name}: cannot be read as WAV ({exc})")
            continue
        row["group"] = group
        takes.append(row)
        print(f"{path.name}: {describe(row)}")

    table = []
    for group, distance, rate in CONDITIONS:
        same = [t for t in takes
                if (t["group"], t["distance_m"], t["rate"]) == (group, distance, rate)]
        if same:
            table.append(max(same, key=lambda t: t["take"]))
        else:
            table.append({**dict.fromkeys(FIELDS, ""), "group": group, "distance_m": distance,
                          "rate": rate, "place": "quiet" if group == "quiet" else "corridor",
                          "status": "not recorded"})
    return takes, table


def ber_text(row) -> str:
    if row["status"] != "measured":
        return "-"
    if row["bit_errors"] == 0:
        return f"below about {row['ber_high95']:.2g}"
    return f"{row['ber']:.2g}"


def describe(row) -> str:
    if row["status"] != "measured":
        return row["status"]
    text = (f"{row['bit_errors']} errors in {row['bits_compared']} bits, BER {ber_text(row)}, "
            f"{row['packets_missed']} packets missed")
    return text + (f"  [{row['warnings']}]" if row["warnings"] else "")


def write_csv(path: Path, rows) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def write_markdown(path: Path, table, label: str) -> None:
    done = sum(r["status"] == "measured" for r in table)
    lines = [f"# {label}BER of the real acoustic link", "",
             f"{done} of {len(table)} conditions measured.", "",
             "| Place | Distance (m) | Rate (symbols/s) | Bits compared | Errors | BER "
             "| 95 % interval | Missed packets (of 60) | SNR (dB) | Notes |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in table:
        ok = r["status"] == "measured"
        interval = f"{r['ber_low95']:.2g} to {r['ber_high95']:.2g}" if ok else "-"
        notes = r["warnings"] if ok else "; ".join(filter(None, [r["status"], r["warnings"]]))
        cells = [r["place"], f"{r['distance_m']:g}", r["rate"], r["bits_compared"] if ok else "-",
                 r["bit_errors"] if ok else "-", ber_text(r), interval,
                 r["packets_missed"] if ok else "-", r["snr_db"] if r["snr_db"] != "" else "-", notes]
        lines.append("| " + " | ".join(str(c) for c in cells) + " |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Plots
# ---------------------------------------------------------------------------
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
COLORS = ("#257de0", "#f47230", "#00b894", "#f2a600")     # colour-blind safe in this order
MARKERS = ("o", "s", "D", "^")


def draw(path: Path, series, x_values, x_label: str, title: str, table, label: str) -> None:
    """One BER plot. series = [(name, rows, x key)]; the y axis is logarithmic.

    Filled marker = measured BER with its 95 % interval. Hollow marker with an
    arrow = no errors, so only an upper limit is known.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 5), dpi=200)
    any_limit = False
    for k, (name, rows, key) in enumerate(series):
        # Small sideways shift so that equal values do not hide each other.
        shift = 1.045 ** (k - (len(series) - 1) / 2)
        color, marker = COLORS[k], MARKERS[k]
        rows = sorted((r for r in rows if r["status"] == "measured"), key=lambda r: r[key])
        xs = [r[key] * shift for r in rows]
        ys = [r["ber"] if r["bit_errors"] else r["ber_high95"] for r in rows]
        for i in range(len(rows) - 1):       # dotted where one end is only a limit
            solid = rows[i]["bit_errors"] and rows[i + 1]["bit_errors"]
            ax.plot(xs[i:i + 2], ys[i:i + 2], color=color, lw=2 if solid else 1.4,
                    ls="-" if solid else ":", zorder=2)
        ax.plot([], [], color=color, lw=2, marker=marker, ms=8, label=name)
        for x, y, r in zip(xs, ys, rows):
            if r["bit_errors"]:
                ax.errorbar(x, y, yerr=[[y - r["ber_low95"]], [r["ber_high95"] - y]],
                            color=color, lw=1.2, capsize=3, zorder=3)
                ax.plot(x, y, marker, color=color, ms=8, mec="white", mew=1, zorder=4)
            else:
                any_limit = True
                ax.annotate("", (x, y * 0.62), (x, y), zorder=3,
                            arrowprops={"arrowstyle": "->", "color": color, "lw": 1.4})
                ax.plot(x, y, marker, mfc="white", mec=color, mew=1.8, ms=8, zorder=4)

    ax.axhline(0.5, color=MUTED, lw=1, ls=":")
    ax.text(0.70, 0.53, "0.5 = coin toss", transform=ax.get_yaxis_transform(),
            color=MUTED, fontsize=9, va="bottom")
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.set_xticks(x_values, [f"{v:g}" for v in x_values])
    ax.minorticks_off()
    ax.set_xlim(x_values[0] / 1.25, x_values[-1] * 1.25)
    ax.set_ylim(3e-4, 1)
    ax.set_xlabel(x_label, color=INK)
    ax.set_ylabel("Bit error rate (BER)", color=INK)
    done = sum(r["status"] == "measured" for r in table)
    if done < len(table):
        title += f" ({done} of {len(table)} conditions so far)"
    ax.set_title(label + title, loc="left", color=INK, fontsize=12)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False)
    if any_limit:
        fig.text(0.01, 0.01, "Hollow marker with arrow: no errors found, the BER is below this point.",
                 color=MUTED, fontsize=9)
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    fig.savefig(path)
    plt.close(fig)


def draw_both(out: Path, table, label: str = "", prefix: str = "") -> None:
    quiet = [r for r in table if r["group"] == "quiet"]
    by_rate = [(f"Quiet, {rate} symbols/s", [r for r in quiet if r["rate"] == rate], "distance_m")
               for rate in (50, 100, 200)]
    by_rate.append(("Corridor, 100 symbols/s",
                    [r for r in table if r["group"] == "echo"], "distance_m"))
    draw(out / f"{prefix}ber_vs_distance.png", by_rate, DISTANCES,
         "Distance from speaker to phone (m)", "BER against distance", table, label)
    by_distance = [(f"{d:g} m", [r for r in quiet if r["distance_m"] == d], "rate")
                   for d in DISTANCES]
    draw(out / f"{prefix}ber_vs_rate.png", by_distance, (50, 100, 200),
         "Symbol rate (symbols/s)", "BER against symbol rate, quiet room", table, label)


def run(recordings: Path, out: Path, label: str = ""):
    takes, table = collect(recordings)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "all_takes.csv", takes)
    write_csv(out / "results.csv", table)
    write_markdown(out / "results.md", table, label)

    draw_both(out, table, label)

    missing = [r for r in table if r["status"] != "measured"]
    print(f"\n{len(table) - len(missing)} of {len(table)} conditions measured. Results are in {out}")
    for r in missing:
        print(f"  still needed: {r['place']}_{r['distance_m']:g}m_{r['rate']}.wav ({r['status']})")
    return takes, table


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Role 6: BER table and plots from the recordings")
    ap.add_argument("--recordings", type=Path, default=ROOT / "recordings")
    ap.add_argument("--out", type=Path, default=HERE / "output")
    ap.add_argument("--label", default="", help="text put in front of the titles")
    a = ap.parse_args()
    run(a.recordings, a.out, a.label)
