"""Role 1: Coherent BPSK simulation over AWGN vs. theoretical BER.

Run from the repository root (on macOS/Linux replace `py` with `python3`):
    py role1_bpsk/bpsk.py                 # 3.4M bits total, 0..10 dB
    py role1_bpsk/bpsk.py --role2-plan    # heavier 38M-bit 0..10 dB run
    py role1_bpsk/bpsk.py --quick         # 10,000 bits/point smoke test
    py role1_bpsk/bpsk.py --plots-only    # redraw PNG from saved CSV
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.special import erfc, ndtr
from scipy.stats import binomtest

# Import shared settings from role3_transmitter without creating __pycache__ there.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_old_dont_write = sys.dont_write_bytecode
sys.dont_write_bytecode = True
try:
    from role3_transmitter import settings as S  # noqa: E402
finally:
    sys.dont_write_bytecode = _old_dont_write

HERE = Path(__file__).resolve().parent
BLOCK_BITS = 10_000

# Default plan: fast (~20-60 s locally) yet gives ~1M bits at 9 and 10 dB.
DEFAULT_PLAN = {
    0: 100_000, 1: 100_000, 2: 100_000, 3: 100_000,
    4: 100_000, 5: 100_000, 6: 100_000, 7: 200_000,
    8: 500_000, 9: 1_000_000, 10: 1_000_000,
}

# Optional heavier plan matching Role 2's sample counts across integer 0..10 dB.
ROLE2_PLAN = {**{d: 1_000_000 for d in range(9)}, 9: 3_000_000, 10: 26_000_000}

# Role 2 color palette for report visual consistency.
INK, GRAY, GRID, BLUE = "#142C42", "#435D71", "#DEE7EC", "#1865B6"
STYLE = {
    "font.family": "DejaVu Sans", "font.size": 10.5, "text.color": INK,
    "axes.labelcolor": INK, "axes.titlecolor": INK, "axes.edgecolor": GRID,
    "xtick.color": GRAY, "ytick.color": GRAY, "axes.axisbelow": True,
    "grid.color": GRID, "grid.linewidth": 0.65, "legend.frameon": False,
    "xtick.major.size": 0, "ytick.major.size": 0, "savefig.dpi": 220,
}


def q_func(x):
    """Gaussian Q-function: Q(x) = 0.5 * erfc(x / sqrt(2))."""
    return 0.5 * erfc(np.asarray(x, dtype=np.float64) / np.sqrt(2.0))


def theory_ber(ebn0_db):
    """Theoretical coherent BPSK BER: Q(sqrt(2 * Eb/N0))."""
    gamma = 10.0 ** (np.asarray(ebn0_db, dtype=np.float64) / 10.0)
    return q_func(np.sqrt(2.0 * gamma))


def carrier_template(rate: int = 100) -> tuple[np.ndarray, float]:
    """Return (A*cos template in float32, exact Eb in float64)."""
    if rate not in S.RATES or S.FS % rate or S.FC % rate:
        raise ValueError(f"rate must be one of {S.RATES} with whole samples/cycles")
    ns = S.FS // int(rate)
    t = np.arange(ns, dtype=np.float64) / S.FS
    carrier_f64 = S.AMPLITUDE * np.cos(2.0 * np.pi * S.FC * t)
    eb = float(carrier_f64 @ carrier_f64)  # A^2 * Ns / 2
    return carrier_f64.astype(np.float32), eb


def channel(signal, noise, delay: int = 0, rng=None) -> np.ndarray:
    """Shared Role 1 channel contract: return delayed, AWGN-corrupted samples.

    Args:
        signal: Clean 1-D sound samples.
        noise:  Noise standard deviation per sample (sigma).
        delay:  Optional non-negative sample delay prepended as zeros.
        rng:    Optional numpy Generator for reproducibility.
    """
    x = np.asarray(signal, dtype=np.float32)
    if delay < 0:
        raise ValueError("delay must be non-negative")
    if delay > 0:
        x = np.concatenate((np.zeros(delay, dtype=np.float32), x))
    if rng is None:
        rng = np.random.default_rng()
    w = rng.standard_normal(x.shape, dtype=np.float32)
    w *= np.float32(noise)
    w += x
    return w


def simulate_point(ebn0_db: float, nbits: int, rate: int = 100, seed: int = S.SEED) -> dict:
    """Simulate coherent BPSK over AWGN in 10,000-bit blocks."""
    if nbits <= 0:
        raise ValueError("nbits must be positive")
    carrier, eb = carrier_template(rate)
    ns = len(carrier)
    gamma = 10.0 ** (ebn0_db / 10.0)
    sigma = float(np.sqrt(eb / (2.0 * gamma)))

    # Order-independent RNG streams matching Role 2's SeedSequence scheme.
    streams = np.random.SeedSequence([seed, rate, round(10 * ebn0_db)]).spawn(2)
    bit_rng, noise_rng = map(np.random.default_rng, streams)

    errors = 0
    for start in range(0, nbits, BLOCK_BITS):
        k = min(BLOCK_BITS, nbits - start)
        bits = bit_rng.integers(0, 2, k, dtype=np.uint8)
        signs = np.float32(2.0) * bits.astype(np.float32) - np.float32(1.0)
        tx = (signs[:, None] * carrier[None, :]).ravel()
        rx = channel(tx, sigma, delay=0, rng=noise_rng)
        corr = rx.reshape(k, ns) @ carrier
        errors += int(np.count_nonzero((corr > 0) != bits))

    pb = float(theory_ber(ebn0_db))
    bt = binomtest(errors, nbits, pb)
    ci = bt.proportion_ci(confidence_level=0.95, method="exact")
    return {
        "ebn0_db": ebn0_db,
        "bits": nbits,
        "rate_sym_s": rate,
        "seed": seed,
        "eb": eb,
        "sample_sigma": sigma,
        "errors": errors,
        "ber": errors / nbits,
        "low95": ci.low,
        "high95": ci.high,
        "theory_ber": pb,
        "p_vs_theory": bt.pvalue,
    }


def verify_rows(rows: list[dict]) -> None:
    """Cross-check theory via normal CDF and print Bonferroni consistency check."""
    dbs = np.array([r["ebn0_db"] for r in rows], dtype=np.float64)
    gamma = 10.0 ** (dbs / 10.0)
    np.testing.assert_allclose(
        [r["theory_ber"] for r in rows], ndtr(-np.sqrt(2.0 * gamma)), rtol=1e-12
    )
    in_ci = sum(r["low95"] <= r["theory_ber"] <= r["high95"] for r in rows)
    min_p = min(r["p_vs_theory"] for r in rows)
    cutoff = 0.05 / len(rows)
    print(f"\nVerification: theory inside 95% CI in {in_ci}/{len(rows)} points; "
          f"min p = {min_p:.4f} (Bonferroni cutoff = {cutoff:.4f})")


def make_plot(rows: list[dict], out_png: Path, rate: int) -> None:
    """Save logarithmic BER curve plus BER/theory residual panel."""
    db = np.array([r["ebn0_db"] for r in rows], dtype=np.float64)
    p = np.array([r["theory_ber"] for r in rows], dtype=np.float64)
    y = np.array([r["ber"] for r in rows], dtype=np.float64)
    lo = np.array([r["low95"] for r in rows], dtype=np.float64)
    hi = np.array([r["high95"] for r in rows], dtype=np.float64)
    ok = y > 0

    with plt.rc_context(STYLE):
        fig, (ax, res) = plt.subplots(
            2, 1, figsize=(9.4, 6.6), sharex=True, gridspec_kw={"height_ratios": [3.0, 1.0]}
        )
        fig.subplots_adjust(left=0.12, right=0.97, top=0.90, bottom=0.12, hspace=0.12)

        ax.set_title("BPSK Bit Error Rate: Simulation vs. Theory (AWGN)",
                     loc="left", pad=12, fontsize=14.5, fontweight="bold")
        smooth = np.linspace(db.min(), db.max(), 401)
        ax.semilogy(smooth, theory_ber(smooth), color=INK, lw=1.8,
                    label=r"Theory: $Q(\sqrt{2E_b/N_0})$")
        ax.plot(db[ok], y[ok], color=BLUE, marker="o", ms=8.5, mew=1.8, mfc="none",
                ls="none", label=f"Simulation ({rate} sym/s, A = {S.AMPLITUDE})")
        if (~ok).any():
            ax.plot(db[~ok], hi[~ok], "v", color=BLUE, mfc="none", ms=7.5,
                    label="Zero errors: upper 95% limit")

        if 4 in db:
            idx4 = int(np.where(db == 4)[0][0])
            ax.annotate(
                f"4 dB: sim = {y[idx4]:.4f}\ntheory = {p[idx4]:.4f}",
                xy=(4.0, y[idx4]), xytext=(4.6, 0.042),
                fontsize=9, color=INK,
                arrowprops=dict(arrowstyle="->", color=GRAY, lw=1.0),
            )

        ax.set(ylabel="Bit Error Rate (BER)", ylim=(1e-6, 0.16), xlim=(db.min() - 0.3, db.max() + 0.3))
        ax.minorticks_off()

        res.axhline(1.0, color=INK, lw=1.05)
        res.errorbar(
            db[ok], y[ok] / p[ok],
            yerr=np.array([y[ok] - lo[ok], hi[ok] - y[ok]]) / p[ok],
            color=BLUE, marker="o", ms=7, mew=1.6, mfc="none", ls="none",
            elinewidth=1.15, capsize=3.0,
        )
        res.set(xlabel=r"$E_b/N_0$ (dB)", ylabel="BER / theory", xticks=db,
                xticklabels=[f"{d:g}" for d in db])
        res.text(0.02, 0.90, "Pointwise 95% Clopper–Pearson intervals",
                 va="top", transform=res.transAxes, fontsize=9, color=GRAY)
        res.margins(y=0.16)

        for a in (ax, res):
            a.grid()
            a.tick_params(pad=6)

        ax.legend(loc="lower left", borderaxespad=1.2, labelspacing=0.7)
        fig.savefig(out_png, facecolor="white")
        plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rate", type=int, choices=S.RATES, default=100)
    ap.add_argument("--seed", type=int, default=S.SEED)
    ap.add_argument("--out", type=Path, default=HERE / "output")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--quick", action="store_true", help="10,000 bits per point")
    mode.add_argument("--role2-plan", action="store_true", help="Match Role 2's 0..10 dB counts")
    mode.add_argument("--plots-only", action="store_true", help="Redraw plot from saved CSV")
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    csv_path = args.out / "role1_bpsk_ber.csv"
    png_path = args.out / "role1_bpsk_ber.png"

    if args.plots_only:
        with csv_path.open(encoding="utf-8") as f:
            rows = [{k: (int(v) if k in ("bits", "rate_sym_s", "seed", "errors") else float(v))
                     for k, v in r.items()} for r in csv.DictReader(f)]
    else:
        if args.quick:
            plan = {d: BLOCK_BITS for d in range(11)}
        elif args.role2_plan:
            plan = ROLE2_PLAN
        else:
            plan = DEFAULT_PLAN

        print(f"Rate {args.rate} sym/s, A={S.AMPLITUDE}, seed={args.seed}")
        print(f"{'dB':>4} | {'bits':>10} | {'errors':>6} | {'sim BER':>10} | {'theory':>10} | {'p-value':>7}")
        print("-" * 62)
        rows = []
        for db, nbits in plan.items():
            row = simulate_point(db, nbits, rate=args.rate, seed=args.seed)
            rows.append(row)
            print(f"{db:4g} | {nbits:10,d} | {row['errors']:6d} | "
                  f"{row['ber']:10.6f} | {row['theory_ber']:10.6f} | {row['p_vs_theory']:7.4f}",
                  flush=True)

        with csv_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)

    verify_rows(rows)
    make_plot(rows, png_path, args.rate)
    print(f"Saved {csv_path} and {png_path}")


if __name__ == "__main__":
    main()
