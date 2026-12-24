"""Audit the full, saved 100 sym/s results without regenerating the waveforms."""
from pathlib import Path

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal
from scipy.special import ndtr
from scipy.stats import binomtest, fisher_exact

if __package__:
    from .run import PLAN, LEVELS, N_PLOT, S
else:
    from run import PLAN, LEVELS, N_PLOT, S


def verify(out):
    rows = np.genfromtxt(out / 'ber.csv', names=True, delimiter=',', ndmin=1)
    data = np.genfromtxt(out / 'iq_samples.csv', names=True, delimiter=',', ndmin=1)
    assert_array_equal(rows['ebn0_db'], list(PLAN))
    assert_array_equal(rows['bits_per_scheme'], list(PLAN.values()))
    assert_array_equal(rows['rate_sym_s'], 100)
    assert_array_equal(rows['seed'], S.SEED)
    assert_array_equal(rows['bpsk_symbols'], rows['bits_per_scheme'])
    assert_array_equal(rows['qpsk_symbols'] * 2, rows['bits_per_scheme'])
    assert_array_equal(rows['qpsk_i_errors'] + rows['qpsk_q_errors'], rows['qpsk_errors'])
    assert_allclose(rows['eb'], S.AMPLITUDE**2 * S.FS / 200)
    gamma = 10 ** (rows['ebn0_db'] / 10)
    assert_allclose(rows['sample_sigma']**2, rows['eb'] / (2 * gamma))
    # Compute Q(sqrt(2 gamma)) via the Normal CDF, independently of erfc in qpsk.py.
    assert_allclose(rows['theory_ber'], ndtr(-np.sqrt(2 * gamma)), rtol=1e-12)
    print(f"Full sweep: {len(rows)} levels, {int(sum(rows['bits_per_scheme'])):,} bits per scheme")
    print('Two-sided p-values for the saved run')
    print('  dB    BPSK vs theory   QPSK vs theory   BPSK vs QPSK')
    p_values = []
    for r in rows:
        n = int(r['bits_per_scheme'])
        tab = []
        for key in ('bpsk', 'qpsk'):
            e = int(r[key + '_errors'])
            tab.append([e, n - e])
            test = binomtest(e, n, r['theory_ber'])
            interval = test.proportion_ci(confidence_level=0.95, method='exact')
            assert_allclose(r[key + '_ber'], e / n)
            assert_allclose([r[key + '_low95'], r[key + '_high95']], interval)
            assert_allclose(r[key + '_p_vs_theory'], test.pvalue, atol=1e-9)
            p_values.append(test.pvalue)
        # In symmetric coherent AWGN the probability of error does not depend
        # on bit polarity. With separate noise streams the error counts are independent.
        p_values.append(fisher_exact(tab, alternative='two-sided')[1])
        print(f"{r['ebn0_db']:4g}" + ''.join(f'{p:17.6g}' for p in p_values[-3:]))
    cutoff = 0.05 / len(p_values)
    print(f'Bonferroni family threshold: 0.05 / {len(p_values)} = {cutoff:.6g}')
    if min(p_values) < cutoff:
        raise AssertionError('A discrepancy warrants investigation. Inspect the table above.')
    print('No discrepancy detected at the family threshold. This is a consistency check.')
    assert_array_equal(np.unique(data['ebn0_db']), sorted(LEVELS))
    for db in LEVELS:
        a = data[data['ebn0_db'] == db]
        assert_array_equal(a['symbol'], np.arange(N_PLOT))
        bits = np.column_stack([a['bit_i'], a['bit_q']])
        assert_array_equal(np.unique(bits, axis=0), [[0, 0], [0, 1], [1, 0], [1, 1]])
        z = np.column_stack([a['i'], a['q']])
        noise = z - (2 * bits - 1)
        assert_allclose(noise.mean(axis=0), [0, 0], atol=0.05)
        assert_allclose(noise.var(axis=0), 0.5 / 10**(db / 10), rtol=0.10)
        if abs(np.corrcoef(noise.T)[0, 1]) > 0.08:
            raise AssertionError('Check I/Q noise correlation')
        print(f'{db:2} dB scatter: {np.count_nonzero((z > 0) != bits)} / {bits.size} bit errors')
    print('PASS: counts, energy, theory, intervals, statistical comparisons and scatter data')


if __name__ == '__main__':
    verify(Path(__file__).resolve().parent / 'output')
