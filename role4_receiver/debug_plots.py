"""
Debug plots for the Role 4 receiver. Saves PNGs in role4_receiver/plots/.

    py debug_plots.py                      plots for all four transmitter WAVs
                                           + one fake-channel example
    py debug_plots.py <file.wav> <rate>    plots for one recording

Per input it writes four figures:
    <name>_1_signal.png        the recording, plus a zoom on the first packet
    <name>_2_preamble.png      preamble correlation, detected peaks marked
    <name>_3_phase.png         estimated carrier phase of every packet
    <name>_4_symbols.png       correlation value of every symbol (sign = bit)
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                     # write files, no window needed
import matplotlib.pyplot as plt          # noqa: E402
import numpy as np                       # noqa: E402

from receiver import (N_KNOWN, PREAMBLE_LEN, SYMBOLS_PER_PACKET, S,  # noqa: E402
                      ReceiverResult, load_wav, receive, samples_per_symbol)

HERE = Path(__file__).resolve().parent
PLOTS = HERE / "plots"
OUT = HERE.parent / "role3_transmitter" / "output"

# Colours (validated reference palette, first three categorical slots).
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e4e4e4"

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 130, "font.size": 9,
    "axes.edgecolor": GRID, "axes.labelcolor": TEXT, "axes.titlecolor": TEXT,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "legend.frameon": False,
    "lines.linewidth": 1.0,
})


def _minmax_decimate(t, x, max_points=20000):
    """Shrink a long signal for plotting while keeping its peaks visible.

    A 90 s file has 4.3 M samples; drawing them all is slow and looks the same
    as drawing the min and max of each small block.
    """
    if len(x) <= max_points:
        return t, x
    block = int(np.ceil(len(x) / (max_points // 2)))
    n = len(x) // block * block
    xb = x[:n].reshape(-1, block)
    tb = t[:n].reshape(-1, block)[:, 0]
    return np.repeat(tb, 2), np.column_stack([xb.min(1), xb.max(1)]).ravel()


def plot_signal(r: ReceiverResult, name: str, path: Path):
    t = np.arange(len(r.samples)) / S.FS
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6), constrained_layout=True)

    td, xd = _minmax_decimate(t, r.samples)
    ax1.plot(td, xd, color=BLUE, linewidth=0.5)
    for p in r.packet_starts:
        ax1.axvline(p / S.FS, color=ORANGE, linewidth=0.6, alpha=0.7)
    n_pk = len(r.packet_starts)
    ax1.set(title=f"{name}: band-passed recording ({n_pk} packet{'' if n_pk == 1 else 's'}, "
                  f"orange = detected preamble start)",
            xlabel="time [s]", ylabel="amplitude")

    # Zoom on the first packet, with its parts shaded, to show the layout.
    if len(r.packet_starts):
        ns = samples_per_symbol(r.rate)
        p0 = r.packet_starts[0]
        a, b = p0 - S.FS // 50, p0 + PREAMBLE_LEN + SYMBOLS_PER_PACKET * ns + S.FS // 50
        a, b = max(a, 0), min(b, len(r.samples))
        ax2.plot(t[a:b], r.samples[a:b], color=BLUE, linewidth=0.5)
        parts = [("preamble", p0, p0 + PREAMBLE_LEN),
                 ("known bits", p0 + PREAMBLE_LEN, p0 + PREAMBLE_LEN + N_KNOWN * ns),
                 ("data bits", p0 + PREAMBLE_LEN + N_KNOWN * ns,
                  p0 + PREAMBLE_LEN + SYMBOLS_PER_PACKET * ns)]
        top = np.max(np.abs(r.samples[a:b])) * 1.15 or 1.0
        for (label, s0, s1), shade in zip(parts, ["#f2f2f2", "#e3f6f1", "#e8f1fc"]):
            ax2.axvspan(s0 / S.FS, s1 / S.FS, color=shade, zorder=0)
            ax2.text((s0 + s1) / 2 / S.FS, top, label, ha="center", va="bottom",
                     color=TEXT2)
        ax2.set_ylim(-top * 1.1, top * 1.25)
        ax2.set(title="zoom: first packet", xlabel="time [s]", ylabel="amplitude")
    fig.savefig(path)
    plt.close(fig)


def plot_preamble(r: ReceiverResult, name: str, path: Path):
    t = np.arange(len(r.corr_envelope)) / S.FS
    fig, ax = plt.subplots(figsize=(10, 3.6), constrained_layout=True)
    td, ed = _minmax_decimate(t, r.corr_envelope)
    ax.plot(td, ed, color=BLUE, linewidth=0.6, label="|correlation with chirp|")
    ax.axhline(r.threshold, color=TEXT2, linestyle="--", linewidth=1,
               label=f"threshold = {r.threshold:.3f}")
    ax.plot(r.packet_starts / S.FS, r.corr_envelope[r.packet_starts], "o",
            markersize=5, color=ORANGE, markeredgecolor="white", markeredgewidth=1,
            label=f"packets ({len(r.packet_starts)})")
    if len(r.false_starts):
        ax.plot(r.false_starts / S.FS, r.corr_envelope[r.false_starts], "x",
                markersize=8, markeredgewidth=1.5, color=TEXT,
                label=f"rejected: off the packet grid ({len(r.false_starts)})")
    ax.set(title=f"{name}: preamble cross-correlation (envelope)",
           xlabel="preamble start time [s]", ylabel="correlation (≈ received amplitude)")
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.08), ncols=4)
    fig.savefig(path)
    plt.close(fig)


def plot_phase(r: ReceiverResult, name: str, path: Path, true_phase=None):
    fig, ax = plt.subplots(figsize=(10, 3.4), constrained_layout=True)
    k = r.packet_index        # gaps in the x axis = missed packets
    ax.plot(k, np.degrees(r.phases), "-o", color=BLUE, markersize=4,
            markeredgecolor="white", markeredgewidth=0.8, label="estimated phase")
    if true_phase is not None:
        ax.axhline(np.degrees(true_phase), color=TEXT2, linestyle="--", linewidth=1,
                   label=f"phase applied by fake channel ({np.degrees(true_phase):.1f}°)")
        ax.legend(loc="upper right")
    bad = r.known_errors > 0
    if bad.any():
        ax.plot(k[bad], np.degrees(r.phases[bad]), "o", color=ORANGE, markersize=7,
                label="packet with known-bit errors")
        ax.legend(loc="upper right")
    ax.set_ylim(-180, 180)
    ax.set_yticks(range(-180, 181, 90))
    ax.set(title=f"{name}: carrier phase estimated from the {N_KNOWN} known bits, per packet",
           xlabel="packet index (from its position; gaps = missed packets)",
           ylabel="phase [degrees]")
    fig.savefig(path)
    plt.close(fig)


def plot_symbols(r: ReceiverResult, name: str, path: Path):
    z = r.symbol_corr                                      # (P, 58)
    # x position = packet index * 58 + symbol number, so missed packets leave gaps
    idx = r.packet_index[:, None] * SYMBOLS_PER_PACKET + np.arange(z.shape[1])[None, :]
    known = np.zeros(z.shape, bool)
    known[:, :N_KNOWN] = True
    data_z, data_i = z[~known], idx[~known]

    fig, (ax, axh) = plt.subplots(1, 2, figsize=(11, 4), sharey=True,
                                  gridspec_kw={"width_ratios": [4, 1]},
                                  constrained_layout=True)
    ax.plot(data_i[data_z > 0], data_z[data_z > 0], ".", color=BLUE, markersize=3,
            label="data symbol, decided 1")
    ax.plot(data_i[data_z <= 0], data_z[data_z <= 0], ".", color=ORANGE, markersize=3,
            label="data symbol, decided 0")
    ax.plot(idx[known], z[known], ".", color=AQUA, markersize=3, label="known symbol")
    ax.axhline(0, color=TEXT, linewidth=0.8)
    ax.set(title=f"{name}: correlation with the phase-shifted carrier, every symbol",
           xlabel="symbol number (packet index × 58 + symbol; gaps = missed packets)",
           ylabel="correlation (≈ ±amplitude; sign = bit)")
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.08), markerscale=3, ncols=3)

    bins = np.linspace(z.min(), z.max(), 60) if z.size else 10
    axh.hist(data_z, bins=bins, orientation="horizontal", color=BLUE, alpha=0.85)
    axh.axhline(0, color=TEXT, linewidth=0.8)
    axh.set(title="histogram (data)", xlabel="count")
    fig.savefig(path)
    plt.close(fig)


def plot_result(r: ReceiverResult, name: str, out_dir=PLOTS, true_phase=None):
    """Write the four debug figures for one receiver result."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [out_dir / f"{name}_{i}.png"
             for i in ("1_signal", "2_preamble", "3_phase", "4_symbols")]
    plot_signal(r, name, paths[0])
    plot_preamble(r, name, paths[1])
    plot_phase(r, name, paths[2], true_phase)
    plot_symbols(r, name, paths[3])
    return paths


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2:
        path, rate = Path(argv[0]), int(argv[1])
        for p in plot_result(receive(load_wav(path), rate), path.stem):
            print("wrote", p)
        return 0

    jobs = [(OUT / f"bpsk_{rate}.wav", rate) for rate in S.RATES] + [(OUT / "hi.wav", 100)]
    for path, rate in jobs:
        for p in plot_result(receive(load_wav(path), rate), path.stem):
            print("wrote", p)

    # Fake-channel examples: -15 dB shows a non-trivial phase; -24 dB shows
    # missed packets (gaps) and rejected false peaks.
    from channel import simulate_channel
    clean = load_wav(OUT / "bpsk_100.wav")
    for snr in (-15, -24):
        y, info = simulate_channel(clean, snr_db=snr, ppm=50, rng=7)
        for p in plot_result(receive(y, 100), f"channel_bpsk_100_snr{snr}",
                             true_phase=info.phase):
            print("wrote", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
