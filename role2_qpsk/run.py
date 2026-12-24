"""Generate the Role 2 Monte Carlo results, raw I/Q points and plots."""
import argparse
import csv
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

if __package__:
    from .qpsk import S, carriers, decide, noise_std, theory, transmit
else:
    from qpsk import S, carriers, decide, noise_std, theory, transmit

HERE = Path(__file__).resolve().parent
BLOCK_BITS = 10_000
# Fixed before observing errors. At high Eb/N0, allow roughly 100 expected errors.
PLAN = {**{d: 1_000_000 for d in range(9)}, 9: 3_000_000, 9.6: 10_000_000, 10: 26_000_000}
LEVELS = (10, 4, 0)  # low, medium, high noise
N_PLOT = 4000


def simulate_point(db, nbits, rate=100, seed=S.SEED):
    """Run a paired experiment with common data and independent noise streams."""
    if nbits <= 0 or nbits % 2:
        raise ValueError("The bit count must be positive and even")
    # Derive streams by SNR, independent of loop order, and separate the modems.
    streams = np.random.SeedSequence([seed, rate, round(10 * db)]).spawn(3)
    data, b_noise, q_noise = map(np.random.default_rng, streams)
    refs = carriers(rate)
    eb = float(refs[0] @ refs[0])        # QPSK symbol energy is 2*Eb
    sigma = noise_std(db, eb)            # same per-sample noise in both links
    # Single precision keeps the waveform blocks small. Counts are integers.
    refs = refs.astype(np.float32)
    b_errors = i_errors = q_errors = 0
    for start in range(0, nbits, BLOCK_BITS):
        k = min(BLOCK_BITS, nbits - start)
        bits = data.integers(0, 2, k, dtype=np.uint8)
        b = transmit(bits, refs[:1], sigma, b_noise)
        b_errors += int(np.count_nonzero(decide(b) != bits))
        iq = transmit(bits, refs, sigma, q_noise)
        bad = (decide(iq) != bits).reshape(-1, 2)
        i_errors += int(bad[:, 0].sum())
        q_errors += int(bad[:, 1].sum())

    row = dict(ebn0_db=db, bits_per_scheme=nbits, bpsk_symbols=nbits,
               qpsk_symbols=nbits // 2, rate_sym_s=rate, seed=seed,
               eb=eb, sample_sigma=sigma, theory_ber=float(theory(db)),
               qpsk_i_errors=i_errors, qpsk_q_errors=q_errors)
    for label, errors in [('bpsk', b_errors), ('qpsk', i_errors + q_errors)]:
        # Exact, two-sided Clopper-Pearson limits also handle zero counts.
        test = binomtest(errors, nbits, row['theory_ber'])
        limits = test.proportion_ci(confidence_level=0.95, method='exact')
        row[label + '_errors'] = errors
        row[label + '_ber'] = errors / nbits
        row[label + '_low95'] = limits.low
        row[label + '_high95'] = limits.high
        row[label + '_p_vs_theory'] = test.pvalue
    return row


def write_iq(path, rate, seed):
    """Use separate data for the scatter plots. Keep the same transmitted
    labels and underlying noise draws, varying only noise scaling across panels.
    """
    refs = carriers(rate)
    eb = float(refs[0] @ refs[0])
    streams = np.random.SeedSequence([seed, rate, 2_022]).spawn(2)
    bits = np.random.default_rng(streams[0]).integers(0, 2, 2 * N_PLOT, dtype=np.uint8)
    with path.open('w', newline='', encoding='utf-8') as fp:
        out = csv.writer(fp, lineterminator='\n')
        out.writerow(['ebn0_db', 'symbol', 'bit_i', 'bit_q', 'i', 'q'])
        for db in LEVELS:
            iq = transmit(bits, refs, noise_std(db, eb), np.random.default_rng(streams[1]))
            for j, ((bi, bq), (i, q)) in enumerate(zip(bits.reshape(-1, 2), iq)):
                out.writerow([db, j, bi, bq, i, q])


def sweep(out, rate, seed, quick=False):
    out.mkdir(parents=True, exist_ok=True)
    # Keep the last complete sweep if a long run is interrupted.
    write_iq(out / 'iq_samples.csv.tmp', rate, seed)
    print(f"Rate {rate} sym/s, seed {seed}. Eb/N0 [dB] | bits each | BPSK | QPSK | theory")
    with (out / 'ber.csv.tmp').open('w', newline='', encoding='utf-8') as fp:
        for index, (db, count) in enumerate(PLAN.items()):
            n = BLOCK_BITS if quick else count
            row = simulate_point(db, n, rate, seed)
            if index == 0:
                table = csv.DictWriter(fp, fieldnames=list(row), lineterminator='\n')
                table.writeheader()
            table.writerow(row)
            fp.flush()
            print(f"{db:4g}  {n:10,d}  {row['bpsk_ber']:.6g}  "
                  f"{row['qpsk_ber']:.6g}  {row['theory_ber']:.6g}", flush=True)

    for name in ('iq_samples.csv', 'ber.csv'):
        (out / (name + '.tmp')).replace(out / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rate', type=int, choices=S.RATES, default=100)
    parser.add_argument('--seed', type=int, default=S.SEED)
    parser.add_argument('--out', type=Path, help='Override the output directory')
    parser.add_argument('--quick', action='store_true', help='10,000 bits/point for a smoke test')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--plots-only', action='store_true', help='Reuse the saved CSV files')
    mode.add_argument('--data-only', action='store_true', help='Skip plotting')
    args = parser.parse_args()
    name = 'quick' if args.quick else 'output'
    if args.rate != 100 or args.seed != S.SEED:
        name += f'_{args.rate}_{args.seed}'
    out = args.out or HERE / name
    if not args.plots_only:
        sweep(out, args.rate, args.seed, args.quick)
    if not args.data_only:
        if __package__:
            from .plots import make_plots
        else:
            from plots import make_plots
        make_plots(out, LEVELS)
    print("Saved to", out)


if __name__ == '__main__':
    main()
