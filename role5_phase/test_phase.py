"""Run from the repository root with python -m role5_phase.test_phase."""
from pathlib import Path
from unittest.mock import patch
import numpy as np
from role3_transmitter import settings as s
from role4_receiver import receiver
from .phase import estimate_phase

ROOT = Path(__file__).resolve().parents[1]


def main():
    angles = np.deg2rad([-179, -60, 0, 60, 90, 165])
    for rate in s.RATES:
        t = 2*np.pi*s.FC*np.arange(s.FS//rate)/s.FS
        signs = 2*np.array(s.KNOWN_BITS)-1
        pilots = signs[:, None]*np.cos(t+angles[:, None, None])
        np.testing.assert_allclose(estimate_phase(pilots), angles, atol=1e-10)
        value = np.degrees(estimate_phase(pilots[3].ravel(), s.KNOWN_BITS))
        np.testing.assert_allclose(value, 60)
        print(f'{rate} symbols/s, +60° pilot returned {value:.6f}°')

    tx = ROOT/'role3_transmitter'/'output'
    expected = np.tile([int(b) for b in (tx/'test_bits.txt').read_text().split()], s.REPEATS)
    # Only replace the function in this process during the integration test.
    with patch.object(receiver, 'estimate_phase', estimate_phase):
        for rate in s.RATES:
            result = receiver.decode(tx/f'bpsk_{rate}.wav', rate)
            np.testing.assert_array_equal(result.bits, expected)
            print(f'{rate} symbols/s, 0 errors in {expected.size} bits')
        hi = receiver.decode(ROOT/'recordings'/'quiet_0.5m_100_hi_take1.wav', 100)
        print('Recorded message:', repr(hi.text))
        assert hi.text == 'Hi'


if __name__ == '__main__':
    main()
