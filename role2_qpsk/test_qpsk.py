"""Run directly or with python -m unittest role2_qpsk.test_qpsk."""
import unittest

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal

if __package__:
    from .qpsk import S, carriers, correlate, decide, modulate, noise_std, theory, transmit
    from .run import simulate_point
else:
    from qpsk import S, carriers, correlate, decide, modulate, noise_std, theory, transmit
    from run import simulate_point


class TestModem(unittest.TestCase):
    def setUp(self):
        self.pairs = np.array([0, 0, 0, 1, 1, 0, 1, 1], dtype=np.uint8)

    def test_orthogonality_and_energy(self):
        for rate in S.RATES:
            refs = carriers(rate)
            eb = S.AMPLITUDE**2 * (S.FS // rate) / 2
            assert_allclose(refs @ refs.T, eb * np.eye(2), atol=1e-10)
            for width in (1, 2):
                symbols = modulate(self.pairs, refs[:width])
                assert_allclose(np.sum(symbols**2, axis=1), width * eb)

    def test_pair_order_and_positive_sine(self):
        # Independent checks at t=0 (only cosine) and a quarter cycle (only sine).
        x = modulate(self.pairs, carriers())
        self.assertEqual(x.shape, (4, 480))
        assert_allclose(x[:, 0], S.AMPLITUDE * np.array([-1, -1, 1, 1]))
        assert_allclose(x[:, S.FS // (4 * S.FC)], S.AMPLITUDE * np.array([-1, 1, -1, 1]))

    def test_all_four_centers(self):
        refs = carriers()
        z = correlate(modulate(self.pairs, refs), refs)
        assert_allclose(z, [[-1, -1], [-1, 1], [1, -1], [1, 1]], atol=1e-12)

    def test_noiseless_both_links_all_rates(self):
        rng = np.random.default_rng(12)
        bits = rng.integers(0, 2, 1024, dtype=np.uint8)
        for rate in S.RATES:
            for width in (1, 2):
                refs = carriers(rate).astype(np.float32)[:width]
                obs = transmit(bits, refs, 0, rng)
                assert_array_equal(decide(obs), bits)

    def test_only_one_branch_crosses_boundary(self):
        refs = carriers()
        x = modulate([1, 1, 0, 0], refs)
        x[0] -= 1.1 * refs[0]
        x[1] += 1.1 * refs[1]
        assert_array_equal(decide(correlate(x, refs)), [0, 1, 0, 1])

    def test_reject_bad_input(self):
        for bad in ([], [0, 1, 0], [2, 1], [0.1, 1], [[0, 0]]):
            with self.assertRaises(ValueError):
                modulate(bad, carriers())
        with self.assertRaises(ValueError):
            carriers(125)
        with self.assertRaises(ValueError):
            correlate(np.zeros((1, 479)), carriers())
        with self.assertRaises(ValueError):
            simulate_point(4, 101)

    def test_awgn_at_correlator_outputs(self):
        rng = np.random.default_rng(75)
        refs = carriers().astype(np.float32)
        bits = rng.integers(0, 2, size=20_000, dtype=np.uint8)
        sigma = noise_std(4, S.AMPLITUDE**2 * 480 / 2)
        z = transmit(bits, refs, sigma, rng)
        noise = z - (2.0 * bits.reshape(-1, 2) - 1.0)
        assert_allclose(noise.mean(axis=0), [0, 0], atol=0.02)
        assert_allclose(noise.var(axis=0), 1 / (2 * 10**0.4), rtol=0.05)
        self.assertLess(abs(np.corrcoef(noise.T)[0, 1]), 0.04)

    def test_known_theory_values(self):
        assert_allclose(theory([0, 4, 9.6, 10]),
                        [0.07864960, 0.01250082, 9.736176e-6, 3.872108e-6], rtol=1e-6)

    def test_reproducibility_and_partial_block(self):
        a = simulate_point(4, 10_004)
        self.assertEqual(a, simulate_point(4, 10_004))
        self.assertEqual(a['qpsk_symbols'], 5002)
        self.assertEqual(a['qpsk_errors'], a['qpsk_i_errors'] + a['qpsk_q_errors'])
        self.assertEqual(a['qpsk_ber'], a['qpsk_errors'] / 10_004)

    def test_simulation_at_4db(self):
        row = simulate_point(4, 40_000, seed=2026)
        for key in ('bpsk', 'qpsk'):
            self.assertGreater(row[key + '_p_vs_theory'], 1e-5)


if __name__ == '__main__':
    unittest.main(verbosity=2)
